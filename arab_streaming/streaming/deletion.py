"""Master-authorized expiry of slave business rows. Never emit a Delete event."""

import frappe
from frappe.utils import add_days, now_datetime

from arab_streaming.protocol.codec import digest, snapshot
from arab_streaming.streaming import conditions
from arab_streaming.streaming.adapters import condition_fields, is_business_doctype
from arab_streaming.streaming.client import remote_call
from arab_streaming.streaming.configuration import get_site_role, require_role
from arab_streaming.streaming.connections import wire_identity
from arab_streaming.streaming.policy import config_for, matches_scope, stored_rules

TEMPLATE = "Streaming Deletion Template"
PAGE = 100


def check_target(dt, local):
	declared_local = dt in frappe.get_hooks("arab_streaming_local_doctypes")
	if not (local and declared_local) and not is_business_doctype(dt):
		frappe.throw("Select an installed business DocType")
	meta = frappe.get_meta(dt)
	if meta.issingle or meta.istable or meta.is_virtual or dt == "User":
		frappe.throw("This DocType cannot be expired")
	if local and frappe.db.exists("Streaming Rule", {"doctype_name": dt}):
		frappe.throw("Use a linked deletion template for a DocType with a Streaming Rule")


def validate_link(rule):
	require_role("Master")
	check_target(rule.doctype_name, local=False)
	if rule.direction not in ("Slave to Master", "Both"):
		frappe.throw("Slave deletion requires synchronization to the master")
	if frappe.db.get_value(TEMPLATE, rule.deletion_template, "local_only"):
		frappe.throw("Local-only templates operate independently of Streaming Rules")


def local_filters(dt, expression):
	meta = frappe.get_meta(dt)
	fields = {
		f.fieldname for f in meta.fields if f.fieldtype not in ("Password", "Table", "Table MultiSelect")
	}
	return conditions.parse(expression, fields | {"name", "docstatus", "creation", "modified"})


def blocked(dt):
	if frappe.db.exists("Streaming Initial Sync Run", {"retention_hold": 1}):
		return True
	for table, finished in (
		("Dispatch Event", ["Applied", "Ignored", "Skipped", "Completed with Skips"]),
		("Capture Event", ["Success", "Ignored", "Skipped"]),
		("Streaming Copy Run", ["Complete", "Stopped"]),
	):
		if frappe.db.exists(table, {"reference_doctype": dt, "status": ["not in", finished]}):
			return True
	return False


def plans_for(peer):
	"""Read live policy. A saved slave publication alone never authorizes expiry."""
	require_role("Master")
	if not frappe.conf.get("arab_streaming_enabled"):
		return []
	plans = []
	rules = stored_rules()
	for name in frappe.get_all(TEMPLATE, filters={"enabled": 1}, pluck="name"):
		t = frappe.get_doc(TEMPLATE, name)
		if t.delete_after_days < 1:
			continue
		base = dict(template=name, days=t.delete_after_days)
		if t.local_only:
			if t.all_branches or peer.restaurant_branch in {b.branch for b in t.branches}:
				check_target(t.local_doctype, local=True)
				plans.append(dict(base, dt=t.local_doctype, conditions=t.conditions or ""))
			continue
		for r in rules:
			if not r.enabled or r.deletion_template != name or r.direction not in ("Both", "Slave to Master"):
				continue
			if not r.all_branches and peer.restaurant_branch not in r.branches:
				continue
			if not blocked(r.doctype_name):
				plans.append(dict(base, dt=r.doctype_name, rule=r.name, revision=r.revision))
	return plans


def confirmed(state, dt, versions):
	"""Only acknowledge the paired source snapshot with a surviving master row."""
	if (
		not isinstance(versions, dict)
		or not 1 <= len(versions) <= PAGE
		or not all(isinstance(v, str) and len(v) == 64 for v in versions.values())
	):
		frappe.throw("Invalid deletion batch")
	rows = frappe.get_all(
		"Streaming Record State",
		filters={"peer_state": state.name, "reference_doctype": dt, "remote_name": ["in", list(versions)]},
		fields=["remote_name", "local_name", "remote_digest"],
	)
	matched = {r.remote_name: r.local_name for r in rows if versions.get(r.remote_name) == r.remote_digest}
	if not matched:
		return []
	present = set(frappe.get_all(dt, filters={"name": ["in", list(matched.values())]}, pluck="name"))
	return [name for name, target in matched.items() if target in present]


def slave_peer():
	if get_site_role() != "Slave" or not frappe.conf.get("arab_streaming_enabled"):
		return
	names = frappe.get_all("Master Instance", filters={"enabled": 1}, pluck="name")
	if len(names) == 1:
		peer = frappe.get_doc("Master Instance", names[0])
		if peer.connection_status == "Connected" and peer.syncing_status == "Complete":
			return peer


def request(peer, **kwargs):
	result = remote_call(peer, "arab_streaming.api.policies.deletion", **wire_identity(peer), **kwargs)
	if result.get("branch") != peer.restaurant_branch:
		frappe.throw("Deletion policy does not match this branch")
	return result


def update_template_copies(plans):
	"""Store the last published templates for Desk. Cleanup still checks the master."""
	require_role("Slave")
	copies = {}
	for plan in plans:
		is_local = not plan.get("rule")
		copies[plan["template"]] = dict(
			template_name=plan["template"],
			enabled=1,
			delete_after_days=plan["days"],
			local_only=int(is_local),
			local_doctype=plan["dt"] if is_local else None,
			conditions=(plan.get("conditions") or None) if is_local else None,
		)

	# Serialize snapshot replacement with any other refresh on this site.
	frappe.db.get_value("Streaming Site State", "local", "name", for_update=True)
	fields = [
		"name",
		"template_name",
		"enabled",
		"delete_after_days",
		"local_only",
		"local_doctype",
		"conditions",
	]
	existing = {
		row.name: row for row in frappe.db.get_values(TEMPLATE, {}, fields, as_dict=True, for_update=True)
	}
	for name, values in copies.items():
		if name not in existing:
			doc = frappe.new_doc(TEMPLATE, **values)
			doc.set_user_and_timestamp()
			doc.name = name
			doc.db_insert()
		elif any(existing[name].get(key) != value for key, value in values.items()):
			frappe.db.set_value(TEMPLATE, name, values)
	for name in existing.keys() - copies.keys():
		frappe.db.delete("Streaming Rule Branch", {"parent": name, "parenttype": TEMPLATE})
		frappe.db.delete(TEMPLATE, {"name": name})
		frappe.clear_document_cache(TEMPLATE, name)


def schedule():
	peer = slave_peer()
	if peer:
		plans = request(peer)["plans"]
		update_template_copies(plans)
		for plan in plans:
			frappe.enqueue(
				run,
				queue="long",
				plan=plan,
				master=peer.name,
				branch=peer.restaurant_branch,
				job_id="streaming-expiry-" + digest(plan),
				deduplicate=True,
			)


def run(plan, master, branch, after=""):
	"""Bound each job and resume by primary key even when some rows must stay."""
	for _ in range(10):
		peer = slave_peer()
		if not peer or peer.name != master or peer.restaurant_branch != branch:
			return
		last = expire_page(peer, plan, after)
		frappe.db.commit()
		if not last:
			return
		after = last
	frappe.enqueue(run, queue="long", plan=plan, master=master, branch=branch, after=after)


def expire_page(peer, plan, after):
	require_role("Slave")
	dt = plan["dt"]
	local = not plan.get("rule")
	check_target(dt, local)
	if plan["days"] < 1 or blocked(dt):
		return
	cutoff = add_days(now_datetime(), -plan["days"])
	if local:
		parsed = local_filters(dt, plan["conditions"])
	else:
		rule = config_for(peer, dt)
		if not rule or rule.name != plan["rule"] or rule.revision != plan["revision"]:
			return
		parsed = conditions.parse(rule.conditions, condition_fields(dt))
	filters = [["modified", "<", cutoff], ["name", ">", after], *conditions.filters(parsed)]
	names = frappe.get_all(dt, filters=filters, pluck="name", order_by="name asc", limit_page_length=PAGE)
	if not names:
		return
	versions = {} if local else {name: digest(snapshot(frappe.get_doc(dt, name))) for name in names}
	reply = request(peer, plan=plan, versions=versions)
	if not reply.get("active"):
		return
	# Start a fresh transaction after the network round trip, then lock and
	# revalidate the parent and children before removing any rows.
	frappe.db.commit()
	current = slave_peer()
	if not current or current.name != peer.name or current.restaurant_branch != peer.restaurant_branch:
		return
	if blocked(dt):
		return
	approved = set(names if local else reply["confirmed"])
	remove = []
	for name in names:
		if name not in approved:
			continue
		doc = frappe.get_doc(dt, name, for_update=True)
		if doc.modified >= cutoff or not conditions.matches(parsed, doc):
			continue
		if not local:
			if digest(snapshot(doc)) != versions[name]:
				continue
			if not matches_scope(doc, rule, peer.restaurant_branch, peer=peer):
				continue
		remove.append(name)
	if remove:
		delete_rows(dt, remove)
	return names[-1] if len(names) == PAGE else None


def delete_rows(dt, names):
	# Frappe lifecycle deletion would cancel transactions or stream a Delete
	# to the master. Expire only the local document and its owned child rows.
	require_role("Slave")
	for child in {f.options for f in frappe.get_meta(dt).get_table_fields()}:
		frappe.db.delete(child, {"parenttype": dt, "parent": ["in", names]})
	frappe.db.delete(dt, {"name": ["in", names]})
	for name in names:
		frappe.clear_document_cache(dt, name)

"""App-managed, rule-scoped roles. Business execution still uses normal permissions."""

import re

import frappe

from arab_streaming.streaming.adapters import SAFE_TYPES

# Price List's native controller fills missing default lists in these singletons.
# Grant only these documented side effects when Price List itself is configured.
CONTROLLER_WRITES = {"Price List": {"Buying Settings", "Selling Settings"}}


def controller_writes(roots):
	return set().union(*(CONTROLLER_WRITES.get(dt, set()) for dt in roots))


def permission_types(rules):
	roots = {r["doctype_name"] for r in rules if r.get("enabled")}
	result = roots | controller_writes(roots)
	# Dynamic Link reverse ownership does not appear as an ordinary Link field.
	if roots - {"User"}:
		result.update({"Contact", "Address"})
	pending = [(dt, 0) for dt in result]
	visited = set()
	while pending:
		dt, depth = pending.pop()
		if dt in visited or depth > 4:
			continue
		visited.add(dt)
		meta = frappe.get_meta(dt)
		for field in meta.fields:
			if field.fieldtype in ("Table", "Table MultiSelect"):
				pending.append((field.options, depth))
			elif field.fieldtype == "Link" and field.options in SAFE_TYPES:
				result.add(field.options)
				pending.append((field.options, depth + 1))
	return roots, result


def managed_user(user):
	return bool(
		re.fullmatch(
			r"(?:streaming-key-[a-f0-9]{20}@arab-erp|rms-streaming-[a-f0-9]{32}@rms)\.invalid", user or ""
		)
	)


def receiving_rules(rules):
	from arab_streaming.streaming.policy import direction_allowed

	return [r for r in rules if not r.get("direction") or direction_allowed(r["direction"], incoming=True)]


def provision(user, rules):
	if user in ("Administrator", "Guest") or not frappe.db.get_value("User", user, "enabled"):
		frappe.throw("Choose an enabled non-Administrator integration user")
	from frappe.permissions import setup_custom_perms

	_, types = permission_types(rules)
	# Outbound rules need read access. Grant writes only on the receiving side
	# and its linked records, including the native controller side effects.
	roots, writable = permission_types(receiving_rules(rules))
	controller_types = controller_writes(roots)
	import hashlib

	role = "Arab Streaming " + hashlib.sha256(user.encode()).hexdigest()[:12]
	if not frappe.db.exists("Role", role):
		frappe.get_doc(dict(doctype="Role", role_name=role, desk_access=0)).insert(ignore_permissions=True)
	existing = frappe.get_all(
		"Custom DocPerm", filters={"role": role}, fields=["name", "parent", "permlevel"]
	)
	wanted = {}
	for dt in types:
		meta = frappe.get_meta(dt)
		levels = {0} | {int(f.permlevel or 0) for f in meta.fields if f.fieldtype != "Password"}
		for level in levels:
			can_receive = dt in writable
			wanted[(dt, level)] = dict(
				read=1,
				create=int(can_receive and level == 0),
				# User roles are level 1; retain them on create without granting level-0 edits.
				write=int(
					can_receive
					and (
						dt in roots
						or dt in controller_types
						or dt in ("Contact", "Address")
						or (dt == "User" and level > 0)
					)
				),
				delete=int(can_receive and level == 0 and (dt in roots or dt in ("Contact", "Address"))),
				submit=int(can_receive and level == 0 and bool(meta.is_submittable)),
				cancel=int(can_receive and level == 0 and bool(meta.is_submittable)),
				amend=int(can_receive and level == 0 and bool(meta.is_submittable)),
			)
	for row in existing:
		if (row.parent, row.permlevel) not in wanted:
			frappe.db.delete("Custom DocPerm", {"name": row.name})
	for (dt, level), values in wanted.items():
		setup_custom_perms(dt)
		name = frappe.db.get_value("Custom DocPerm", dict(parent=dt, role=role, permlevel=level, if_owner=0))
		if name:
			frappe.db.set_value("Custom DocPerm", name, values)
		else:
			frappe.get_doc(
				dict(
					doctype="Custom DocPerm",
					parent=dt,
					parenttype="DocType",
					parentfield="permissions",
					role=role,
					permlevel=level,
					**values,
				)
			).insert(ignore_permissions=True)
		frappe.clear_cache(doctype=dt)
	if managed_user(user):
		doc = frappe.get_doc("User", user)
		if {r.role for r in doc.roles} != {role} or doc.role_profile_name:
			doc.role_profile_name = None
			doc.set("roles", [{"role": role}])
			doc.save(ignore_permissions=True)
	elif not frappe.db.exists("Has Role", {"parent": user, "role": role}):
		doc = frappe.get_doc("User", user)
		doc.append("roles", {"role": role})
		doc.save(ignore_permissions=True)
	frappe.clear_cache(user=user)
	# Other workers can repopulate metadata from the old committed permissions
	# while this transaction is still provisioning. Invalidate once more only
	# after the grants and role membership have become visible to every worker.
	from functools import partial

	frappe.db.after_commit.add(partial(invalidate_provisioned_permissions, user, sorted(types)))
	return sorted(types)


def invalidate_provisioned_permissions(user, doctypes):
	for doctype in doctypes:
		frappe.clear_cache(doctype=doctype)
	frappe.clear_cache(user=user)


def execution_users():
	users = set(frappe.get_all("Streaming Peer State", pluck="execution_user"))
	if frappe.conf.get("arab_streaming_site_role") == "Master":
		users.update(
			frappe.get_all(
				"Instance Key", filters={"enabled": 1, "user": "Administrator"}, pluck="execution_user"
			)
		)
	return users


def refresh_site():
	from arab_streaming.streaming.policy import stored_rules

	rules = [dict(r) for r in stored_rules() if r.enabled]
	for user in execution_users():
		if user:
			provision(user, rules)

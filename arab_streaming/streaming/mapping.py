"""Explicit identity mappings and canonical conflict checkpoints."""

import copy

import frappe

from arab_streaming.protocol.codec import digest, snapshot
from arab_streaming.streaming.guards import system_write


def state_for(peer):
	if not peer.get("name"):
		return None
	name = frappe.db.get_value(
		"Streaming Peer State", {"instance_type": peer.doctype, "instance_name": peer.name}
	)
	return frappe.get_doc("Streaming Peer State", name) if name else None


def mapped_name(peer, doctype, name):
	if not peer.get("name"):
		return name
	return (
		frappe.db.get_value(
			"Streaming Value Mapping",
			{
				"instance_type": peer.doctype,
				"instance_name": peer.name,
				"reference_doctype": doctype,
				"remote_name": name,
			},
			"local_name",
		)
		or name
	)


def local_document(peer, document, config=None):
	result = copy.deepcopy(document)
	from arab_streaming.streaming.adapters import TAX_RENDERING_TYPES

	if result.get("doctype") in TAX_RENDERING_TYPES:
		# Accept already-frozen older events without writing their local HTML.
		result.pop("other_charges_calculation", None)

	def walk(doc):
		meta = frappe.get_meta(doc["doctype"])
		for f in meta.fields:
			value = doc.get(f.fieldname)
			if f.fieldtype in ("Table", "Table MultiSelect"):
				for child in value or []:
					walk(child)
			elif value and f.fieldtype in ("Link", "Dynamic Link"):
				kind = f.options if f.fieldtype == "Link" else doc.get(f.options)
				doc[f.fieldname] = mapped_name(peer, kind, value)

	walk(result)
	result["name"] = mapped_name(peer, document["doctype"], document["name"])
	if result.get("doctype") == "POS Closing Entry" and frappe.db.exists("POS Closing Entry", result["name"]):
		current = frappe.get_doc("POS Closing Entry", result["name"])
		references = {row.pos_invoice: snapshot(row) for row in current.pos_transactions}
		for row in result.get("pos_transactions") or []:
			before = references.get(row.get("pos_invoice"))
			if before and closing_reference_values(before) == closing_reference_values(row):
				row["name"] = before["name"]
	meta = frappe.get_meta(document["doctype"])
	if result["name"] != document["name"] and (meta.autoname or "").startswith("field:"):
		result[meta.autoname.split(":", 1)[1]] = result["name"]
	for row in (config or {}).get("field_mappings") or []:
		source, target = row["source_field"], row["target_field"]
		if source in result:
			result[target] = result.pop(source)
	return result


def record(peer, doctype, remote_name):
	state = state_for(peer)
	if not state:
		return None
	name = frappe.db.get_value(
		"Streaming Record State",
		{"peer_state": state.name, "reference_doctype": doctype, "remote_name": remote_name},
	)
	return frappe.get_doc("Streaming Record State", name) if name else None


def check_base(peer, document, target, base_digest, *, changed_only=False):
	if not base_digest or not target:
		return
	tracked = record(peer, document["doctype"], document["name"])
	current_snapshot = snapshot(target)
	current = digest(current_snapshot)
	from arab_streaming.streaming.adapters import TAX_RENDERING_TYPES

	legacy_local = None
	if target.doctype in TAX_RENDERING_TYPES:
		legacy_local = digest(
			dict(current_snapshot, other_charges_calculation=target.get("other_charges_calculation"))
		)
	if current == base_digest:
		return
	if same_native_user_contact(document, snapshot(target)):
		return
	if tracked:
		# Field updates can preserve local edits but must still follow source history.
		if changed_only and tracked.remote_digest == base_digest:
			return
		if tracked.remote_digest == digest(document) and tracked.local_digest == current:
			return
		if tracked.remote_digest != base_digest or tracked.local_digest not in (current, legacy_local):
			frappe.throw(
				"Synchronization conflict: the source base or local record changed. Review the Capture Event before retrying."
			)
	elif current != base_digest:
		frappe.throw("Target changed outside its source history; reconcile the conflict before retrying")


def remember(peer, source, target, event=None):
	state = state_for(peer)
	if not state:
		return
	with system_write():
		tracked = record(peer, source["doctype"], source["name"])
		if not tracked:
			tracked = frappe.get_doc(
				dict(
					doctype="Streaming Record State",
					peer_state=state.name,
					reference_doctype=source["doctype"],
					remote_name=source["name"],
					local_name=target.name,
				)
			)
		tracked.remote_digest = digest(source)
		# Controllers/database defaults can normalize empty values during save.
		# Check the persisted state that the next event will actually read.
		tracked.local_digest = digest(snapshot(frappe.get_doc(target.doctype, target.name)))
		tracked.last_event = event
		tracked.save(ignore_permissions=True)


def same_native_user_contact(source, target):
	"""Native User jobs can allocate new phone/email row IDs for identical values."""
	if (
		source.get("doctype") != "Contact"
		or not source.get("user")
		or source.get("user") != target.get("user")
	):
		return False

	def normalized(document):
		value = copy.deepcopy(document)
		for field in ("phone_nos", "email_ids"):
			for row in value.get(field) or []:
				row.pop("name", None)
		return value

	return digest(normalized(source)) == digest(normalized(target))


def closing_reference_values(row):
	# These native reference rows have no independent business identity. Invoice
	# links, amounts, dates, order and every other value remain compared exactly.
	return {key: value for key, value in row.items() if key != "name"}

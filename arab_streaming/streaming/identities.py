"""Generated service identities are site-local, even under a shared User rule."""

import frappe

SKIP_REASON = "Local streaming service identity or its Contact"


def service_user(name):
	return isinstance(name, str) and name.strip().lower().endswith(("@arab-erp.invalid", "@rms.invalid"))


def local_record(doc):
	if doc.get("doctype") == "User":
		return service_user(doc.get("name")) or service_user(doc.get("email"))
	if doc.get("doctype") == "Contact":
		return any(service_user(doc.get(field)) for field in ("user", "email_id")) or any(
			service_user(row.get("email_id")) for row in doc.get("email_ids") or []
		)
	return False


def local_target(doctype, name):
	if doctype == "User":
		return service_user(name)
	if doctype == "Contact" and name and frappe.db.exists("Contact", name):
		return local_record(frappe.get_doc("Contact", name))
	return False


def local_capture(capture):
	if capture.reference_doctype not in ("User", "Contact"):
		return False
	data = frappe.parse_json(capture.data)
	return (
		local_record(data.get("document") or {})
		or local_target(capture.reference_doctype, capture.reference_name)
		or any(local_target(capture.reference_doctype, data.get(k)) for k in ("old_name", "new_name"))
	)


def retire_local_captures():
	"""Preserve receipts and immutable payloads. Never replay a legacy service account."""
	from arab_streaming.streaming.guards import system_write

	filters = {
		"reference_doctype": ["in", ["User", "Contact"]],
		"status": ["in", ["Pending", "Failed"]],
		"ignore": 0,
	}
	retired = 0
	with system_write():
		for name in frappe.get_all("Capture Event", filters=filters, pluck="name"):
			capture = frappe.get_doc("Capture Event", name, for_update=True)
			if capture.status not in ("Pending", "Failed") or capture.ignore or not local_capture(capture):
				continue
			capture.status = "Skipped"
			capture.exception = SKIP_REASON
			capture.next_attempt_at = None
			capture.save(ignore_permissions=True)
			retired += 1
	return retired


def disable_imported_identity(name):
	"""Quarantine an old imported service User only after proving it is not used locally."""
	from arab_streaming.streaming.guards import require_administrator
	from arab_streaming.streaming.permissions import managed_user

	require_administrator()
	if not managed_user(name) or not frappe.db.exists(
		"Streaming Record State", {"reference_doctype": "User", "remote_name": name, "local_name": name}
	):
		frappe.throw("Expected an imported streaming identity")
	doc = frappe.get_doc("User", name, for_update=True)
	if (
		doc.last_login
		or doc.last_active
		or name == frappe.conf.get("arab_streaming_execution_user")
		or any(
			frappe.db.exists(dt, {field: name})
			for dt, field in (
				("Instance Key", "user"),
				("Instance Key", "execution_user"),
				("Streaming Peer State", "execution_user"),
				("Master Instance", "execution_user"),
			)
		)
	):
		frappe.throw("This identity is in use locally. Review its assignments.")
	doc.enabled = 0
	doc.role_profile_name = None
	doc.set("roles", [])
	doc.save(ignore_permissions=True)
	return {"disabled": not doc.enabled, "roles": len(doc.roles)}

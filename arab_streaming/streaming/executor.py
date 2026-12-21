import frappe

from arab_streaming.protocol.codec import digest, snapshot
from arab_streaming.streaming.adapters import (
	SAFE_TYPES,
	linked_records,
	missing_dependency,
	validate_document,
)
from arab_streaming.streaming.connections import peer_state
from arab_streaming.streaming.context import replay
from arab_streaming.streaming.guards import system_write
from arab_streaming.streaming.identities import SKIP_REASON, local_capture, local_record, local_target


def defer_initial_links(peer, source_document, document, meta, deferred):
	"""Stage consumer-approved optional links/tables, retaining the complete source."""
	fields = []
	for handler in frappe.get_hooks("arab_streaming_defer_initial_links"):
		for fieldname in frappe.get_attr(handler)(peer, source_document) or []:
			field = meta.get_field(fieldname)
			if not field or field.fieldtype not in ("Link", "Table", "Table MultiSelect") or field.reqd:
				frappe.throw("Only optional Link or Table fields can be deferred during bootstrap")
			if document.get(fieldname):
				deferred[(source_document["doctype"], source_document["name"])] = source_document
				document[fieldname] = None if field.fieldtype == "Link" else []
				fields.append(fieldname)
	return fields


def apply_document(
	peer,
	document,
	policy="Update",
	base_digest=None,
	ignore_links=False,
	skip_links=True,
	depth=0,
	seen=None,
	export_name=None,
	captured_config=None,
	deferred=None,
	preserve_related_owners=None,
	changed_fields=None,
):
	import copy

	from arab_streaming.streaming.mapping import check_base, local_document, remember

	if local_record(document):
		return "Skipped", SKIP_REASON
	if document.get("doctype") in ("User", "Contact"):
		from arab_streaming.streaming.mapping import mapped_name

		if local_target(document["doctype"], mapped_name(peer, document["doctype"], document["name"])):
			return "Skipped", SKIP_REASON
	source_document = copy.deepcopy(document)
	outermost = deferred is None
	deferred = {} if deferred is None else deferred
	from arab_streaming.streaming.policy import config_for

	config = config_for(peer, document["doctype"], incoming=True) if peer.get("restaurant_branch") else None

	def after_apply(target):
		for handler in frappe.get_hooks("arab_streaming_after_apply"):
			frappe.get_attr(handler)(peer, source_document, target, config)

	# A preserve-existing copy needs no attachment/password/dependency transfers.
	if policy == "Skip":
		from arab_streaming.streaming.mapping import mapped_name

		doctype = document["doctype"]
		local_name = mapped_name(peer, doctype, document["name"])
		if frappe.get_meta(doctype).issingle or frappe.db.exists(doctype, local_name):
			frappe.get_doc(doctype, local_name).check_permission("read")
			return "Skipped", "Existing target preserved by Skip policy"
	from arab_streaming.streaming.protected import apply as apply_passwords
	from arab_streaming.streaming.protected import import_values

	password_values = import_values(peer, document, export_name)
	from arab_streaming.streaming.files import attach, import_files

	# Retain the full source for checkpoints and link resolution. Only transfer
	# attachments and dependencies belonging to fields that will be written.
	dependency_document = source_document
	import_files(peer, document, export_name, fields=changed_fields)
	document = local_document(peer, document, config)
	doctype, name = document.get("doctype"), document.get("name")
	desired_status = int(document.get("docstatus", 0))
	meta = frappe.get_meta(doctype)
	if desired_status and not meta.is_submittable:
		frappe.throw("Only submittable business documents can carry submitted/cancelled state")
	exists = bool(meta.issingle) or frappe.db.exists(doctype, name)
	target = frappe.get_doc(doctype, name) if exists else None
	if target:
		target.check_permission("read")
	write_fields = None
	if changed_fields is not None:
		from arab_streaming.streaming.policy import authorize_document

		if not target:
			frappe.throw("The update target disappeared. Retry the Capture Event.")
		mappings = {
			row["source_field"]: row["target_field"] for row in (config or {}).get("field_mappings") or []
		}
		write_fields = {mappings.get(key, key) for key in changed_fields}
		current = snapshot(target)
		authorize_document(peer, current, incoming=True, config=config)
		current.update({k: v for k, v in document.items() if k in write_fields})
		document = current
		desired_status = document["docstatus"]
		authorize_document(peer, document, incoming=True, config=config)
	validate_document(document)
	if not exists:
		# Installed consumers may stage optional cyclic links during authenticated
		# first-run bootstrap. Restore them in this same transaction after creation.
		deferred_fields = defer_initial_links(peer, source_document, document, meta, deferred)
		if deferred_fields:
			dependency_document = copy.deepcopy(source_document)
			for fieldname in deferred_fields:
				dependency_document[fieldname] = None
	if target and preserve_related_owners is not None and doctype in ("Contact", "Address"):
		document["links"] += [
			snapshot(row)
			for row in target.links
			if (row.link_doctype, row.link_name) not in preserve_related_owners
		]
	if exists and policy == "Skip" and not meta.issingle:
		return "Skipped", "Existing target preserved by Skip policy"
	if exists and policy == "Throw Error" and not meta.issingle:
		frappe.throw("The target already exists and the captured policy is Throw Error")
	# A matching subset alone cannot prove the receiver saw the preceding event.
	if changed_fields is not None:
		check_base(peer, source_document, target, base_digest, changed_only=True)
	if target:
		if not password_values and digest(snapshot(target)) == digest(document):
			after_apply(target)
			remember(peer, source_document, target)
			return "Success", None
		target.check_permission("write")
	if changed_fields is None:
		check_base(peer, source_document, target, base_digest)
	if target and target.docstatus == 1 and desired_status == 2:
		target.flags.streaming_target_docstatus = desired_status
		if meta.has_field("status"):
			target.status = document.get("status")
		target.cancel()
		after_apply(target)
		remember(peer, source_document, target)
		return "Success", None
	if not ignore_links:
		from arab_streaming.streaming.mapping import mapped_name

		seen = set() if seen is None else seen
		if depth > 10 or len(seen) > 200:
			frappe.throw("Dependency traversal limit reached")
		seen.add((source_document["doctype"], source_document["name"]))
		for linked_type, linked_name, path in linked_records(dependency_document, fields=changed_fields):
			identity = (linked_type, linked_name)
			# A back-reference to this very graph is not another pending event.
			if identity in seen:
				continue
			from arab_streaming.streaming.mapping import mapped_name

			local_identity = (linked_type, mapped_name(peer, linked_type, linked_name))
			pending_filters = {
				"instance_type": peer.get("doctype"),
				"instance_name": peer.get("name"),
				"reference_doctype": linked_type,
				"reference_name": linked_name,
				"status": ["in", ["Failed", "Pending"]],
				"ignore": 0,
			}
			sequence = getattr(frappe.local, "streaming_current_sequence", None)
			if sequence is not None:
				pending_filters["event_sequence"] = ["<", sequence]
			if peer.get("name") and frappe.db.exists(
				"Capture Event",
				pending_filters,
			):
				frappe.throw(
					"Dependency has an unapplied Capture Event: "
					+ linked_type
					+ " "
					+ linked_name
					+ ". Resolve that event first."
				)
			if skip_links and frappe.db.exists(*local_identity):
				continue
			if linked_type not in SAFE_TYPES or (
				not peer.get("name") and linked_type in ("Company", "Warehouse", "Account", "Cost Center")
			):
				if not frappe.db.exists(*local_identity):
					missing_dependency(linked_type, linked_name, path)
				continue
			from arab_streaming.streaming.client import remote_call
			from arab_streaming.streaming.connections import wire_identity

			try:
				result = remote_call(
					peer,
					"arab_streaming.api.bootstrap.dependency",
					**wire_identity(peer),
					doctype=linked_type,
					name=linked_name,
					**({"export": export_name} if export_name else {}),
					root_doctype=source_document["doctype"],
					root_name=source_document["name"],
					root_event=getattr(frappe.local, "streaming_current_event", None),
				)
			except Exception as exc:
				from arab_streaming.streaming.client import RemoteError

				if isinstance(exc, RemoteError):
					raise RemoteError(f"Cannot fetch dependency {linked_type} {linked_name}: {exc}") from None
				raise
			if (result["document"].get("doctype"), result["document"].get("name")) != identity:
				frappe.throw("Dependency response does not match the requested catalog identity")
			apply_document(
				peer,
				result["document"],
				"Skip" if skip_links else "Update",
				depth=depth + 1,
				seen=seen,
				skip_links=skip_links,
				export_name=export_name,
				deferred=deferred,
			)
		# New Customer -> primary Contact/Address -> Customer is a valid cycle.
		# Insert the linked record without only its missing ancestor links, then
		# restore them after the root exists. Normal validation runs on both saves.
		if doctype in ("Contact", "Address"):
			kept = []
			for row in document.get("links") or []:
				key = (row.get("link_doctype"), row.get("link_name"))
				if not frappe.db.exists(*key) and any(
					key == (dt, mapped_name(peer, dt, remote)) for dt, remote in seen
				):
					deferred[(source_document["doctype"], source_document["name"])] = source_document
				else:
					kept.append(row)
			if len(kept) != len(document.get("links") or []):
				document["links"] = kept
	from arab_streaming.streaming.financial_metadata import apply as apply_financial_metadata
	from arab_streaming.streaming.financial_metadata import stage as stage_financial_metadata

	derived_metadata = stage_financial_metadata(target, document)
	doc = target or frappe.get_doc(dict(document, docstatus=0))
	values = {key: item for key, item in document.items() if key not in ("doctype", "name", "docstatus")}
	if target:
		if write_fields is not None:
			values = {key: item for key, item in values.items() if key in write_fields}
		if doctype == "User" and "roles" in values:
			from arab_streaming.protocol.codec import is_local_streaming_role

			# Receiver execution permissions are local even when User profiles sync.
			values["roles"] = list(values["roles"] or []) + [
				row.as_dict() for row in target.roles if is_local_streaming_role(row.role)
			]
		if target.docstatus == 2:
			if desired_status != 2:
				frappe.throw("A cancelled target cannot be silently reopened")
			return "Skipped", "Target is already cancelled"
		if target.docstatus == 1 and desired_status == 0:
			frappe.throw("A submitted target cannot be silently reverted to draft")
		doc.update(values)
	from arab_streaming.streaming.naming import allow_series

	allow_series(doc)
	apply_passwords(doc, password_values)
	if meta.has_field("set_posting_time"):
		doc.set_posting_time = 1
	doc.flags.streaming_target_docstatus = desired_status
	if doctype == "User":
		doc.flags.no_welcome_mail = True
	if doctype == "Item":
		doc.flags.dont_update_variants = True
	if target:
		for child in doc.get_all_children():
			if not frappe.db.exists(child.doctype, child.name):
				child.set("__islocal", True)
		doc.save()
	else:
		doc.insert(set_name=name, set_child_names=False)
	apply_financial_metadata(doc, derived_metadata)
	if desired_status in (1, 2) and doc.docstatus == 0:
		doc.submit()
	if desired_status == 2 and doc.docstatus == 1:
		doc.cancel()
	after_apply(doc)
	attach(document, fields=write_fields)
	remember(peer, source_document, doc)
	if outermost:
		for deferred_document in list(deferred.values()):
			apply_document(
				peer,
				deferred_document,
				"Update",
				export_name=export_name,
				deferred={},
				seen=set(),
				skip_links=True,
			)
	return "Success", None


def apply_capture(capture, peer):
	previous_event = getattr(frappe.local, "streaming_current_event", None)
	previous_sequence = getattr(frappe.local, "streaming_current_sequence", None)
	try:
		return _apply_capture(capture, peer)
	finally:
		frappe.local.streaming_current_event = previous_event
		frappe.local.streaming_current_sequence = previous_sequence


def _apply_capture(capture, peer):
	if local_capture(capture):
		return "Skipped", SKIP_REASON
	data = frappe.parse_json(capture.data)
	config = frappe.parse_json(capture.doctype_config)
	state = peer_state(peer.doctype, peer.name)
	from arab_streaming.streaming.policy import authorize_document

	if isinstance(data.get("document"), dict):
		authorize_document(peer, data["document"], incoming=True)
	frappe.local.streaming_current_event = capture.remote_dispatch_event
	frappe.local.streaming_current_sequence = capture.event_sequence
	with replay(state.pairing_id, state.execution_user):
		if data.get("user_password_version"):
			from arab_streaming.streaming.mapping import mapped_name
			from arab_streaming.streaming.user_passwords import apply as apply_password

			if (
				capture.event_type != "Update"
				or capture.reference_doctype != "User"
				or data["document"].get("doctype") != "User"
				or data["document"].get("name") != capture.reference_name
			):
				frappe.throw("Invalid password event identity")
			from arab_streaming.streaming.user_passwords import administrator_event

			admin = administrator_event(capture.reference_name, data)
			if not admin:
				validate_document(data["document"])
			if not frappe.db.exists("User", mapped_name(peer, "User", capture.reference_name)):
				if admin:
					frappe.throw("The native Administrator account must already exist")
				apply_document(peer, data["document"])
			apply_password(peer, capture, data)
			return "Success", "Password version applied"
		if capture.event_type in ("Create", "Update", "Cancel"):
			if (
				data.get("document", {}).get("doctype") != capture.reference_doctype
				or data["document"].get("name") != capture.reference_name
			):
				frappe.throw("Capture reference does not match its document")
			if (
				capture.event_type == "Update"
				and not frappe.db.exists(capture.reference_doctype, capture.reference_name)
				and not config.get("rule_id")
			):
				frappe.throw("Update target is missing; its earlier Create must be applied first")
			if capture.event_type == "Cancel" and data["document"].get("docstatus") != 2:
				frappe.throw("Cancel must carry the cancelled source state")
			metadata = frappe.parse_json(capture.metadata or "{}")
			policy = config.get("on_duplicated_insert") or "Update"
			if metadata.get("copy_run") and metadata.get("preserve_existing") == 1:
				policy = "Skip"  # A copy may only tighten the published overwrite policy.
			from arab_streaming.streaming import related
			from arab_streaming.streaming.mapping import mapped_name

			has_related = bool(data.get("related_roots"))
			if has_related:
				related.validate(peer, data)
			local_name = mapped_name(peer, capture.reference_doctype, capture.reference_name)
			if (
				metadata.get("copy_run")
				and policy == "Skip"
				and frappe.get_meta(capture.reference_doctype).issingle
			):
				return "Skipped", "Existing target preserved by Skip policy"
			exists = frappe.db.exists(capture.reference_doctype, local_name)
			if data.get("related_only") and exists:
				change = data.get("related_change") or {}
				if change.get("operation") in ("Delete", "Update"):
					# Customer/Supplier on_trash clears primary links with db_set
					# before deleting its contacts. Reflect those real link clears
					# first, or normal Contact deletion would be blocked on target.
					from arab_streaming.streaming.mapping import check_base, local_document, record, remember

					root = local_document(peer, data["document"])
					target = frappe.get_doc(capture.reference_doctype, local_name)
					cleared = [
						field.fieldname
						for field in target.meta.fields
						if field.fieldtype == "Link"
						and field.options in related.ASSOCIATED_TYPES
						and target.get(field.fieldname)
						and not root.get(field.fieldname)
					]
					if cleared:
						tracked = record(peer, capture.reference_doctype, capture.reference_name)
						if not tracked:
							frappe.throw(
								"Primary-link cleanup needs its earlier owner synchronization checkpoint"
							)
						target.check_permission("write")
						check_base(peer, data["document"], target, tracked.remote_digest)
						if any(target.meta.get_field(field).reqd for field in cleared):
							frappe.throw(
								"A mandatory primary link cannot be cleared during linked-record cleanup"
							)
						# Mirror ERPNext on_trash's db_set exactly. A full Customer
						# save here could auto-create a replacement primary Contact.
						target.db_set({field: None for field in cleared})
						remember(peer, data["document"], target)
				return related.apply(peer, data, policy)
			changed_fields = None
			if (
				capture.event_type == "Update"
				and config.get("update_changed_fields_only") == 1
				and (exists or frappe.get_meta(capture.reference_doctype).issingle)
				and not metadata.get("copy_run")
				and not data.get("related_only")
			):
				changes = data.get("changes")
				if not isinstance(changes, dict) or any(
					key not in data["document"] or data["document"][key] != value
					for key, value in changes.items()
				):
					frappe.throw("Changed-field updates require a valid list of source changes")
				changed_fields = set(changes)
			result = apply_document(
				peer,
				data["document"],
				policy,
				base_digest=config.get("expected_remote_base") or data.get("base_digest")
				if capture.event_type in ("Update", "Cancel")
				else None,
				captured_config=config,
				changed_fields=changed_fields,
			)
			if has_related and not (exists and policy == "Skip"):
				related.apply(peer, data, policy)
			return result
		if capture.event_type == "Delete":
			from arab_streaming.streaming.mapping import check_base, mapped_name

			local_name = mapped_name(peer, capture.reference_doctype, capture.reference_name)
			if local_target(capture.reference_doctype, local_name):
				return "Skipped", SKIP_REASON
			if not frappe.db.exists(capture.reference_doctype, local_name):
				return "Skipped", "Delete target is already absent"
			target = frappe.get_doc(capture.reference_doctype, local_name)
			check_base(
				peer, data["document"], target, config.get("expected_remote_base") or data.get("base_digest")
			)
			frappe.delete_doc(capture.reference_doctype, local_name)
			return "Success", None
		if capture.event_type == "Rename":
			old, new = data.get("old_name"), data.get("new_name")
			if not old or new != capture.reference_name:
				frappe.throw("Invalid rename identity")
			from arab_streaming.streaming.mapping import mapped_name, remember

			old, new = (
				mapped_name(peer, capture.reference_doctype, old),
				mapped_name(peer, capture.reference_doctype, new),
			)
			if any(local_target(capture.reference_doctype, n) for n in (old, new)):
				return "Skipped", SKIP_REASON
			if old == new or (
				not frappe.db.exists(capture.reference_doctype, old)
				and frappe.db.exists(capture.reference_doctype, new)
			):
				return "Skipped", "Rename is already reflected on the target"
			frappe.rename_doc(capture.reference_doctype, old, new, merge=bool(data.get("merge")))
			remember(peer, data["document"], frappe.get_doc(capture.reference_doctype, new))
			return "Success", None
		frappe.throw("This adapter does not support the requested lifecycle operation")


def execute_captures(only_peer=None, bootstrap=False, maximum_sequence=None, guard=None):
	parent_type = "Slave Instance" if frappe.conf.arab_streaming_site_role == "Master" else "Master Instance"
	for name in frappe.get_all(parent_type, filters={"enabled": 1}, pluck="name"):
		if only_peer and name != only_peer:
			continue
		peer = frappe.get_doc(parent_type, name)
		if (
			parent_type == "Master Instance"
			and peer.syncing_status in ("In Progress", "Failed")
			and not bootstrap
		):
			continue
		advanced = False
		for _ in range(25):
			state = peer_state(parent_type, name)
			try:
				frappe.db.sql(
					"SELECT name FROM `tabStreaming Peer State` WHERE name=%s FOR UPDATE NOWAIT",
					(state.name,),
				)
			except frappe.QueryTimeoutError:
				frappe.db.rollback()
				break
			pending_filters = {
				"instance_type": parent_type,
				"instance_name": name,
				"status": ["in", ["Pending", "Failed"]],
			}
			if maximum_sequence is not None:
				pending_filters["event_sequence"] = ["<=", maximum_sequence]
			pending_filters["ignore"] = 0
			# Read the current head under lock before checking its retry deadline.
			selected = frappe.db.get_value(
				"Capture Event",
				pending_filters,
				["name", "next_attempt_at"],
				order_by="event_sequence asc",
				as_dict=True,
				for_update=True,
			)
			if not selected or (
				selected.next_attempt_at and selected.next_attempt_at > frappe.utils.now_datetime()
			):
				frappe.db.commit()
				break
			capture = frappe.get_doc("Capture Event", selected.name, for_update=True)
			if guard:
				guard()
			frappe.db.savepoint("streaming_apply")
			try:
				status, reason = apply_capture(capture, peer)
				with system_write():
					capture.status = status
					capture.exception = reason
					capture.next_attempt_at = None
					capture.save(ignore_permissions=True)
			except Exception as exc:
				frappe.db.rollback(save_point="streaming_apply")
				frappe.db.set_value(
					"Capture Event",
					capture.name,
					{
						"status": "Failed",
						"exception": (str(exc) or type(exc).__name__)[:4000],
						"retries": (capture.retries or 0) + 1,
						"next_attempt_at": frappe.utils.add_to_date(
							frappe.utils.now_datetime(),
							seconds=min(300, 2 ** min((capture.retries or 0) + 1, 8)),
						),
					},
				)
				frappe.db.commit()
				break

			frappe.db.commit()
			advanced = True

		if advanced:
			from arab_streaming.streaming.delivery import notify_sender

			notify_sender(peer)

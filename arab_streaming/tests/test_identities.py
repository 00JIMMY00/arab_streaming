import json
import unittest
from unittest.mock import Mock, patch

import frappe

from arab_streaming.streaming import executor, identities, permissions
from arab_streaming.streaming.export_policy import selected_names
from arab_streaming.streaming.exports import export_page

MASTER = "streaming-key-" + "a" * 20 + "@arab-erp.invalid"
SLAVE = "rms-streaming-" + "b" * 32 + "@rms.invalid"


class TestServiceIdentities(unittest.TestCase):
	def test_only_generated_logins_are_role_managed(self):
		for name in (MASTER, SLAVE):
			self.assertTrue(permissions.managed_user(name))
			self.assertTrue(identities.local_record({"doctype": "User", "name": name}))
			for fields in [
				dict(user=name),
				dict(email_id=name),
				dict(email_ids=[dict(email_id=name.upper())]),
			]:
				self.assertTrue(identities.local_record(dict(doctype="Contact", **fields)))
		self.assertFalse(permissions.managed_user("person@example.com"))
		self.assertFalse(
			identities.local_record(
				dict(doctype="Contact", name="Streaming Integration", user="person@example.com")
			)
		)
		self.assertFalse(identities.local_record(dict(doctype="Item", name=MASTER)))

	def test_old_payloads_skip_before_dependency_lookup_or_import(self):
		for document in [
			dict(doctype="User", name=MASTER),
			dict(doctype="Contact", name="service", user=MASTER),
		]:
			capture = frappe._dict(
				reference_doctype=document["doctype"],
				reference_name=document["name"],
				data=json.dumps({"document": document}),
			)
			with patch("frappe.get_doc") as get_doc:
				self.assertEqual(executor.apply_document({}, document)[0], "Skipped")
				self.assertEqual(executor.apply_capture(capture, {})[0], "Skipped")
				get_doc.assert_not_called()

	def test_service_user_is_never_an_outbound_event(self):
		from arab_streaming.streaming import outbox

		with (
			patch.object(outbox, "SAFE_TYPES", {"User", "Contact"}),
			patch.object(frappe, "flags", frappe._dict()),
			patch.object(
				frappe, "conf", frappe._dict(arab_streaming_enabled=1, arab_streaming_site_role="Master")
			),
		):
			self.assertFalse(outbox.active(frappe._dict(doctype="User", name=MASTER)))
			self.assertFalse(outbox.active(frappe._dict(doctype="Contact", user=MASTER)))
			self.assertTrue(outbox.active(frappe._dict(doctype="User", name="person@example.com")))

	def test_old_export_retains_position_without_transmitting_contact(self):
		row = frappe._dict(position=4, data=json.dumps(dict(doctype="Contact", user=MASTER)))
		with (
			patch(
				"arab_streaming.streaming.exports.authorized_export",
				return_value=frappe._dict(configuration='[{"row_key":"r"}]'),
			),
			patch("frappe.get_all", return_value=[row]),
		):
			self.assertEqual(
				export_page(None, "export", "r", 4), {"items": [{"position": 4, "local_identity": True}]}
			)

	def test_selection_omits_infrastructure_but_returns_business_contacts(self):
		def contact(user):
			doc = frappe._dict(doctype="Contact", user=user)
			doc.check_permission = Mock()
			return doc

		with (
			patch("arab_streaming.streaming.export_policy.scoped_config", return_value={"scope": "Shared"}),
			patch("arab_streaming.streaming.exports.selection", return_value=[]),
			patch("frappe.get_meta", return_value=frappe._dict(issingle=0)),
			patch("frappe.get_list", return_value=["service", "business"]),
			patch("frappe.get_doc", side_effect=[contact(MASTER), contact("person@example.com")]),
			patch("arab_streaming.streaming.export_policy.condition_fields", return_value={"name"}),
		):
			self.assertEqual(
				list(selected_names(frappe._dict(restaurant_branch="B"), {"doctype_name": "Contact"})),
				["business"],
			)

	def test_generated_user_cannot_be_disabled_if_it_is_local(self):
		with (
			patch.object(frappe, "session", frappe._dict(user="Administrator")),
			patch.object(frappe, "db", Mock()),
			patch("frappe.get_doc", return_value=frappe._dict()),
			patch("frappe.throw", side_effect=frappe.ValidationError),
		):
			with self.assertRaises(frappe.ValidationError):
				identities.disable_imported_identity(MASTER)

	def test_permissions_follow_receiving_direction(self):
		rules = [dict(direction=d) for d in ("Master to Slave", "Slave to Master", "Both")]
		for role, expected in [("Master", [rules[1], rules[2]]), ("Slave", [rules[0], rules[2]])]:
			with patch.object(frappe, "conf", frappe._dict(arab_streaming_site_role=role)):
				self.assertEqual(permissions.receiving_rules(rules), expected)

	def test_disabled_rule_cannot_fall_back_to_legacy_selection(self):
		from arab_streaming.streaming.export_policy import scoped_config

		with (
			patch("arab_streaming.streaming.export_policy.config_for", return_value=None),
			patch(
				"arab_streaming.streaming.policy.stored_rules",
				return_value=[frappe._dict(doctype_name="User", enabled=0)],
			),
			patch("frappe.throw", side_effect=frappe.PermissionError),
		):
			with self.assertRaises(frappe.PermissionError):
				scoped_config(None, {"doctype_name": "User"})

	def test_old_connection_rows_cannot_grant_sync(self):
		from arab_streaming.streaming.policy import effective_rules

		peer = frappe._dict(restaurant_branch="B", syncing_doctypes=[{"name": "old", "doctype_name": "Item"}])
		with patch("arab_streaming.streaming.policy.stored_rules", return_value=[]):
			self.assertEqual(effective_rules(peer), [])
			with self.assertRaises(frappe.PermissionError):
				from arab_streaming.streaming.export_policy import scoped_config

				scoped_config(peer, {"doctype_name": "Item"})

	def test_execution_requires_published_branch_and_direction(self):
		from arab_streaming.streaming.policy import effective_rules

		rules = [
			frappe._dict(doctype_name=name, enabled=enabled, branches=[branch], direction=direction)
			for name, enabled, branch, direction in [
				("Store", 1, "B", "Master to Slave"),
				("User", 0, "B", "Both"),
				("Company", 1, "OTHER", "Both"),
				("POS Invoice", 1, "B", "Slave to Master"),
			]
		]
		peer = frappe._dict(restaurant_branch="B")
		with (
			patch.object(frappe, "conf", frappe._dict(arab_streaming_site_role="Master")),
			patch("arab_streaming.streaming.policy.stored_rules", return_value=rules),
		):
			self.assertEqual([r.doctype_name for r in effective_rules(peer)], ["Store"])
			self.assertEqual([r.doctype_name for r in effective_rules(peer, incoming=True)], ["POS Invoice"])

	def test_site_account_cannot_log_in_to_desk(self):
		from arab_streaming.streaming.identities import prevent_interactive_login

		with self.assertRaises(frappe.AuthenticationError):
			prevent_interactive_login(frappe._dict(user="streaming-site-" + "1" * 32 + "@arab-erp.invalid"))
		prevent_interactive_login(frappe._dict(user="Administrator"))

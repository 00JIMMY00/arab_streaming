import unittest
from unittest.mock import Mock, patch

import frappe

from arab_streaming.streaming.ownership import assert_local_branch_writer, can_operate_branch, validate_action


class TestBranchWriter(unittest.TestCase):
	def check(self, role, branch, paired, blocked):
		with (
			patch.object(
				frappe, "conf", frappe._dict(arab_streaming_site_role=role, arab_streaming_enabled=0)
			),
			patch.object(frappe, "db", Mock()) as db,
			patch("frappe.throw", side_effect=frappe.PermissionError),
		):
			db.exists.return_value = paired
			self.assertIs(can_operate_branch(branch), not blocked)
			if blocked:
				with self.assertRaises(frappe.PermissionError):
					assert_local_branch_writer(branch)
			else:
				assert_local_branch_writer(branch)
			return db

	def test_paired_master_is_blocked_even_when_transport_is_paused(self):
		db = self.check("Master", "B1", True, True)
		self.assertEqual(
			db.exists.call_args.args,
			("Slave Instance", {"restaurant_branch": "B1", "connection_status": "Connected"}),
		)

	def test_unpaired_master_branches_remain_local(self):
		self.check("Master", "B2", False, False)
		self.check("Master", None, False, False)

	def test_slave_can_operate_only_its_existing_pair(self):
		self.check("Slave", "B1", True, False)
		self.check("Slave", "B2", False, True)
		self.check("Slave", None, False, True)

	def test_unconfigured_installation_is_unchanged(self):
		db = self.check(None, "B1", False, False)
		db.exists.assert_not_called()

	def test_excluded_branch_query_never_emits_a_dialog(self):
		with (
			patch.object(frappe, "conf", frappe._dict(arab_streaming_site_role="Slave")),
			patch.object(frappe, "db", Mock()) as db,
			patch("frappe.throw") as throw,
		):
			db.exists.return_value = False
			self.assertFalse(can_operate_branch("other"))
			throw.assert_not_called()

	def test_user_ownership_keeps_builtin_profiles_editable_locally(self):
		rule = {"doctype_name": "User", "scope": "Shared", "lock_documents": 1}
		peer = frappe._dict(
			connection_status="Connected", receiving_doctypes_data="{}", incoming_rules=[rule]
		)
		with (
			patch.object(
				frappe, "conf", frappe._dict(arab_streaming_site_role="Slave", arab_streaming_enabled=1)
			),
			patch("arab_streaming.streaming.ownership.SAFE_TYPES", {"User"}),
			patch("arab_streaming.streaming.ownership.replay_source", return_value=None),
			patch("arab_streaming.streaming.ownership.policy_snapshot", return_value=([peer], 1)),
			patch("frappe.get_meta"),
			patch("frappe.throw", side_effect=frappe.ValidationError),
		):
			for name in ("Administrator", "Guest"):
				user = Mock(doctype="User")
				user.name = name
				validate_action(user)
			user = Mock(doctype="User", is_new=Mock(return_value=False), docstatus=0)
			user.name = "cashier@example.com"
			with self.assertRaises(frappe.ValidationError):
				validate_action(user)

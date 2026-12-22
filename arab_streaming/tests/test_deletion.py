import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, now_datetime

from arab_streaming.streaming import deletion as expiry


class TestDeletion(unittest.TestCase):
	def test_master_never_schedules_or_deletes(self):
		with (
			patch.object(frappe, "conf", frappe._dict(arab_streaming_site_role="Master")),
			patch.object(frappe, "enqueue") as enqueue,
			patch.object(frappe.db, "delete") as delete,
		):
			expiry.schedule()
			with self.assertRaises(frappe.ValidationError):
				expiry.delete_rows("POS Invoice", ["A"])
			enqueue.assert_not_called()
			delete.assert_not_called()

	def test_pending_failed_and_unconfirmed_block_the_type(self):
		for table, status in (
			("Capture Event", "Failed"),
			("Capture Event", "Pending"),
			("Dispatch Event", "Delivery Failed"),
			("Dispatch Event", "Delivered"),
			("Dispatch Event", "Pending"),
			("Streaming Copy Run", "Waiting"),
		):

			def exists(dt, filters):
				return (
					dt == table
					and filters["reference_doctype"] == "POS Invoice"
					and status not in filters["status"][1]
				)

			with patch.object(frappe.db, "exists", side_effect=exists):
				self.assertTrue(expiry.blocked("POS Invoice"))

	def test_current_paired_snapshot_and_surviving_target_required(self):
		rows = [
			frappe._dict(remote_name=name, local_name="local-" + name, remote_digest="a" * 64)
			for name in ("ok", "changed", "gone")
		]
		with patch.object(frappe, "get_all", side_effect=[rows, ["local-ok", "local-changed"]]) as query:
			self.assertEqual(
				expiry.confirmed(
					frappe._dict(name="peer"),
					"POS Invoice",
					{"ok": "a" * 64, "changed": "b" * 64, "gone": "a" * 64, "unknown": "a" * 64},
				),
				["ok"],
			)
			self.assertEqual(query.call_args_list[0].kwargs["filters"]["peer_state"], "peer")

	def test_selected_branches_and_enabled_rules_only(self):
		template = frappe._dict(name="weekly", delete_after_days=7, local_only=0)
		rule = frappe._dict(
			name="rule",
			revision=3,
			enabled=1,
			doctype_name="POS Invoice",
			direction="Slave to Master",
			branches=["A"],
			deletion_template="weekly",
		)
		a, b = (frappe._dict(restaurant_branch=x) for x in ("A", "B"))
		with (
			patch.object(
				frappe, "conf", frappe._dict(arab_streaming_site_role="Master", arab_streaming_enabled=1)
			),
			patch.object(expiry, "stored_rules", return_value=[rule]),
			patch.object(expiry, "blocked", return_value=False),
			patch.object(frappe, "get_all", return_value=["weekly"]),
			patch.object(frappe, "get_doc", return_value=template),
			patch.object(expiry, "check_target"),
		):
			self.assertEqual(expiry.plans_for(a)[0]["rule"], "rule")
			self.assertFalse(expiry.plans_for(b))
			rule.enabled = 0
			self.assertFalse(expiry.plans_for(a))
			template.update(local_only=1, local_doctype="Job", branches=[frappe._dict(branch="B")])
			self.assertFalse(expiry.plans_for(a))
			self.assertEqual(expiry.plans_for(b)[0]["dt"], "Job")

	def test_locked_recheck_of_age_branch_confirmation_and_content(self):
		peer = frappe._dict(name="M", restaurant_branch="A")
		plan = dict(dt="POS Invoice", days=7, rule="r", revision=1)
		names = ["ok", "recent", "changed", "other", "unconfirmed"]
		now = now_datetime()

		def load(dt, name, for_update=False):
			return frappe._dict(
				name=name,
				modified=add_days(now, 0 if name == "recent" else -9),
				changed=for_update and name == "changed",
			)

		with (
			patch.object(expiry, "require_role"),
			patch.object(expiry, "now_datetime", return_value=now),
			patch.object(expiry, "check_target"),
			patch.object(expiry, "slave_peer", return_value=peer),
			patch.object(expiry, "blocked", return_value=False),
			patch.object(expiry, "config_for", return_value=frappe._dict(name="r", revision=1)),
			patch.object(expiry, "condition_fields", return_value=set()),
			patch.object(frappe, "get_all", return_value=names),
			patch.object(frappe, "get_doc", side_effect=load),
			patch.object(frappe.db, "commit"),
			patch.object(expiry, "snapshot", side_effect=lambda d: [d.name, d.changed]),
			patch.object(
				expiry, "request", return_value={"active": True, "confirmed": names[:-1]}
			) as request,
			patch.object(expiry, "matches_scope", side_effect=lambda d, *a, **kw: d.name != "other"),
			patch.object(expiry, "delete_rows") as delete,
		):
			expiry.expire_page(peer, plan, "")
			delete.assert_called_once_with("POS Invoice", ["ok"])
			request.return_value = {"active": False}
			expiry.expire_page(peer, plan, "")
			delete.assert_called_once()

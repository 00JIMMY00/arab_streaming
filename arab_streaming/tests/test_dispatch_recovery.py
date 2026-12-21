from datetime import timedelta
from unittest import TestCase
from unittest.mock import Mock, call, patch

import frappe

from arab_streaming import tasks
from arab_streaming.api import actions
from arab_streaming.streaming import transport


class DispatchRecovery(TestCase):
	@patch("frappe.utils.scheduler.is_scheduler_inactive", return_value=False)
	@patch("arab_streaming.tasks.frappe")
	def test_future_creation_recovers_once(self, site, inactive):
		now = frappe.utils.now_datetime()
		site.utils.now_datetime.return_value = now
		site.utils.get_datetime.side_effect = lambda value: value
		job = site.get_doc.return_value
		job.creation = now + timedelta(hours=4)
		job.last_execution = None
		job.stopped = False
		tasks.repair_wakeup_schedule()
		job.last_execution = now
		tasks.repair_wakeup_schedule()
		job.last_execution = now + timedelta(hours=1)
		job.stopped = True
		tasks.repair_wakeup_schedule()
		job.stopped = False
		inactive.return_value = True
		tasks.repair_wakeup_schedule()
		job.enqueue.assert_called_once_with(force=True)

	@patch("arab_streaming.api.actions.frappe")
	def test_manual_push_checks_role_and_connection(self, site):
		site.throw.side_effect = frappe.ValidationError
		site.conf = {"arab_streaming_enabled": 1, "arab_streaming_site_role": "Master"}
		with self.assertRaises(frappe.ValidationError):
			actions.push_pending_events()
		site.only_for.assert_called_once_with("System Manager")
		site.conf["arab_streaming_site_role"] = "Slave"
		with patch.object(tasks, "connected_masters", return_value=[]):
			with self.assertRaises(frappe.ValidationError):
				actions.push_pending_events()
		site.enqueue.assert_not_called()
		with patch.object(tasks, "connected_masters", return_value=["master"]):
			self.assertTrue(actions.push_pending_events()["queued"])
		self.assertTrue(site.enqueue.call_args.kwargs["deduplicate"])

	def test_reconnect_and_manual_retry(self):
		peer = Mock()
		batch = [{"event_id": "d7", "event_sequence": "7"}]
		rejection = [{"event_id": "d7", "error": "Rejected"}]
		with (
			patch.object(transport, "pending_for", side_effect=[batch, batch]) as pending,
			patch.object(
				transport,
				"remote_call",
				side_effect=[ConnectionError(), {"receipts": [], "errors": rejection}],
			),
			patch.object(transport, "wire_identity", return_value={}),
			patch.object(transport, "source_head", return_value="7"),
			patch.object(transport, "acknowledge_for") as acknowledge,
			patch.object(transport, "record_errors") as errors,
			patch.object(transport, "frappe"),
		):
			with self.assertRaises(ConnectionError):
				transport.push_pending(peer)
			acknowledge.assert_not_called()
			transport.push_pending(peer, force=True)
			acknowledge.assert_not_called()
			errors.assert_called_once_with(peer, rejection)
			self.assertEqual(pending.call_args_list, [call(peer, force=False), call(peer, force=True)])

	def test_receive_stops_at_first_rejection(self):
		from arab_streaming.api import events

		with (
			patch.object(events, "addressed", return_value=(Mock(), Mock())),
			patch.object(events, "frappe"),
			patch.object(events, "ingest", side_effect=[[{"event_id": "1"}], ValueError("bad")]) as ingest,
		):
			result = events.receive("p", "v", "pair", "site", "1", [{"event_id": str(i)} for i in (1, 2, 3)])
		self.assertEqual(ingest.call_count, 2)
		self.assertEqual(result["receipts"], [{"event_id": "1"}])
		self.assertEqual(result["errors"], [{"event_id": "2", "error": "bad"}])

	def test_currency_must_match_the_same_tax_account(self):
		from arab_streaming.streaming.financial_metadata import stage

		tax = frappe._dict(name="tax", account_head="GST", account_currency=None)
		target = frappe._dict(doctype="POS Invoice", docstatus=1, taxes=[tax])
		with patch("erpnext.accounts.utils.get_account_currency", return_value="EGP"):
			for account, currency, expected in (
				("GST", "EGP", None),
				("GST", "USD", "USD"),
				("VAT", "EGP", "EGP"),
			):
				row = dict(name="tax", account_head=account, account_currency=currency)
				stage(target, dict(docstatus=1, taxes=[row]))
				self.assertEqual(row["account_currency"], expected)

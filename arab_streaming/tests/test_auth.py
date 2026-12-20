from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from arab_streaming.auth import authenticate_credentials, authenticate_request, require_wire_auth
from arab_streaming.streaming.identities import site_executor


class TestStreamingAuth(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("streaming_auth")
		self.user = frappe.get_doc(
			dict(
				doctype="User",
				email="stream-auth-" + frappe.generate_hash(length=8) + "@example.invalid",
				first_name="Streaming auth",
				enabled=1,
				send_welcome_email=0,
			)
		).insert()
		self.key = frappe.get_doc(dict(doctype="Instance Key", user=self.user.name)).insert()
		self.secret = self.key.get_password("api_secret")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.local.arab_streaming_key = None
		frappe.db.rollback(save_point="streaming_auth")

	def test_credentials_disabled_key_and_disabled_user(self):
		self.assertEqual(authenticate_credentials(self.key.api_key, self.secret).user, site_executor())
		for key, secret in (("bad", self.secret), (self.key.api_key, "x" * 15), (self.key.api_key, None)):
			with self.assertRaises(frappe.AuthenticationError):
				authenticate_credentials(key, secret)
		frappe.db.set_value("Instance Key", self.key.name, "enabled", 0)
		with self.assertRaises(frappe.AuthenticationError):
			authenticate_credentials(self.key.api_key, self.secret)
		frappe.db.set_value("Instance Key", self.key.name, "enabled", 1)
		frappe.db.set_value("User", self.user.name, "enabled", 0)
		with self.assertRaises(frappe.AuthenticationError):
			authenticate_credentials(self.key.api_key, self.secret)

	def test_regular_session_cannot_call_wire_api(self):
		frappe.local.arab_streaming_key = None
		with self.assertRaises(frappe.AuthenticationError):
			require_wire_auth()

	def test_create_edit_authenticate_and_revoke_never_provision_a_user(self):
		def counts():
			return {
				dt: frappe.db.count(dt) for dt in ("User", "Contact", "Role", "Has Role", "Custom DocPerm")
			}

		before = counts()
		actor = site_executor()
		self.assertNotIn(actor, (self.user.name, "Administrator", "Guest"))
		self.assertNotIn("System Manager", frappe.get_roles(actor))
		for fields in ({}, {"user": "Administrator"}, {"user": self.user.name}):
			key = frappe.get_doc(dict(doctype="Instance Key", enabled=1, **fields)).insert()
			self.assertFalse(key.execution_user)
			secret = key.get_password("api_secret")
			self.assertEqual(authenticate_credentials(key.api_key, secret).user, actor)
			frappe.local.arab_streaming_key = key.name
			frappe.local.arab_streaming_peer = None
			wire = require_wire_auth()
			self.assertEqual(wire.user, actor)
			self.assertEqual(wire.api_key, key.api_key)
			key.enabled = 0
			key.save()
			with self.assertRaises(frappe.AuthenticationError):
				authenticate_credentials(key.api_key, secret)
			key.enabled = 1
			key.save()
			self.assertEqual(counts(), before)

	def test_disabled_site_identity_fails_closed_without_recreation(self):
		frappe.db.set_value("User", site_executor(), "enabled", 0)
		before = frappe.db.count("User")
		key = frappe.get_doc(dict(doctype="Instance Key")).insert()
		with self.assertRaises(frappe.AuthenticationError):
			authenticate_credentials(key.api_key, key.get_password("api_secret"))
		key.enabled = 0
		key.save()
		self.assertEqual(frappe.db.count("User"), before)

	def test_guest_owner_stays_rejected(self):
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(dict(doctype="Instance Key", user="Guest", enabled=1)).insert()

	def test_normal_owner_cannot_select_a_different_execution_identity(self):
		self.key.execution_user = "Administrator"
		self.key.save()
		self.assertFalse(self.key.execution_user)

	def test_instance_credentials_cannot_authenticate_generic_document_api(self):
		header = f"ArabStreaming {self.key.api_key}:{self.secret}"
		with patch(
			"frappe.get_request_header",
			side_effect=lambda name, default=None: header if name == "Authorization" else default,
		):
			with patch.object(frappe.local, "request", frappe._dict(path="/api/resource/User"), create=True):
				with self.assertRaises(frappe.AuthenticationError):
					authenticate_request()

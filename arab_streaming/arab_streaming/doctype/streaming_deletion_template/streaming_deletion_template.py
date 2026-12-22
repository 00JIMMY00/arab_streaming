import frappe
from frappe.model.document import Document

from arab_streaming.streaming.configuration import require_role
from arab_streaming.streaming.deletion import check_target, local_filters


class StreamingDeletionTemplate(Document):
	def validate(self):
		require_role("Master")
		if self.delete_after_days < 1:
			frappe.throw("Delete After must be at least one day")
		if self.local_only:
			if frappe.db.exists("Streaming Rule", {"deletion_template": self.name}):
				frappe.throw("Unlink this template before switching it to local deletion")
			check_target(self.local_doctype, local=True)
			local_filters(self.local_doctype, self.conditions)
			if not self.all_branches and not self.branches:
				frappe.throw("Select branches or enable All Branches")

	def on_trash(self):
		require_role("Master")

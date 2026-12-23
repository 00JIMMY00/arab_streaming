import unittest

from arab_streaming import hooks


class TestAttachFreshness(unittest.TestCase):
	def test_file_events_do_not_resave_the_attached_document(self):
		# Re-saving the parent bumps `modified` under an open form, so the
		# upload's own save fails with TimestampMismatchError.
		self.assertNotIn("File", hooks.doc_events)

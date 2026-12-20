import frappe

from arab_streaming.streaming.adapters import condition_fields
from arab_streaming.streaming.conditions import matches, parse
from arab_streaming.streaming.identities import local_record
from arab_streaming.streaming.policy import config_for, matches_scope


def scoped_config(peer, row):
	config = config_for(peer, row["doctype_name"])
	if not config or (row.get("rule_id") and row["rule_id"] != config.name):
		frappe.throw(
			"Initial copy requires an enabled rule for this branch and direction", frappe.PermissionError
		)
	return config


def selected_names(peer, row):
	from arab_streaming.streaming.exports import selection

	config = scoped_config(peer, row)
	if frappe.get_meta(row["doctype_name"]).issingle:
		doc = frappe.get_single(row["doctype_name"])
		doc.check_permission("read")
		if matches_scope(doc, config, peer.restaurant_branch) and all(
			matches(parse(source.get("conditions"), condition_fields(doc.doctype)), doc)
			for source in (config, row)
		):
			yield doc.doctype
		return
	names = frappe.get_list(
		row["doctype_name"], filters=selection(row), pluck="name", order_by="name", limit_page_length=10001
	)
	for name in names:
		doc = frappe.get_doc(row["doctype_name"], name)
		doc.check_permission("read")
		if (
			not local_record(doc)
			and matches_scope(doc, config, peer.restaurant_branch)
			and matches(parse(config.get("conditions"), condition_fields(doc.doctype)), doc)
		):
			yield name

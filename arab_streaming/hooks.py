app_name = "arab_streaming"
app_title = "Arab-ERP Streaming"
app_publisher = "Arab-ERP company"
app_description = "Durable, selected ERPNext data synchronization between master and branch sites"
app_email = "jimmygamaljimmy@gmail.com"
app_license = "mit"
required_apps = ["erpnext"]

doctype_list_js = {"Customer": "public/js/customer_list.js"}

after_install = "arab_streaming.install.after_install"
after_migrate = "arab_streaming.install.after_migrate"

auth_hooks = ["arab_streaming.auth.authenticate_request"]

# Hooks are inert unless this site's role AND arab_streaming_enabled are set.
doc_events = {
	"*": {
		"before_validate": "arab_streaming.streaming.outbox.fence",
		"before_rename": "arab_streaming.streaming.outbox.fence",
		"after_insert": "arab_streaming.streaming.outbox.capture_save",
		"on_update": "arab_streaming.streaming.outbox.capture_save",
		"on_submit": "arab_streaming.streaming.outbox.capture_save",
		"before_update_after_submit": "arab_streaming.streaming.outbox.begin_save",
		"on_update_after_submit": "arab_streaming.streaming.outbox.capture_save",
		"before_cancel": "arab_streaming.streaming.outbox.begin_save",
		"on_cancel": "arab_streaming.streaming.outbox.capture_save",
		"on_trash": ["arab_streaming.streaming.outbox.fence", "arab_streaming.streaming.outbox.capture"],
		"after_rename": "arab_streaming.streaming.outbox.capture",
	}
}
scheduler_events = {
	"cron": {"* * * * *": ["arab_streaming.tasks.wakeup"]},
	"daily": ["arab_streaming.streaming.retention.cleanup", "arab_streaming.streaming.deletion.schedule"],
}

extend_bootinfo = "arab_streaming.boot.extend_bootinfo"

doc_events["Master Instance"] = {
	"onload": ["arab_streaming.streaming.targets.load_view", "arab_streaming.onboarding.load_branch_sync"]
}
doctype_js = {"Master Instance": "public/js/branch_sync.js"}
setup_wizard_requires = "assets/arab_streaming/js/setup_wizard.js"
setup_wizard_success = "arab_streaming.onboarding.master_setup_success"
override_whitelisted_methods = {
	"frappe.desk.page.setup_wizard.setup_wizard.setup_complete": "arab_streaming.onboarding.complete_master",
}
arab_streaming_after_initial_sync = ["arab_streaming.onboarding.finish_slave"]
arab_streaming_defer_initial_links = ["arab_streaming.onboarding.defer_initial_links"]
override_doctype_class = {
	"Company": "arab_streaming.setup_company.StreamingSetupCompany",
	"Account": "arab_streaming.setup_company.StreamingSetupAccount",
	"Cost Center": "arab_streaming.setup_company.StreamingSetupCostCenter",
}
doc_events["Slave Instance"] = {"onload": "arab_streaming.streaming.targets.load_view"}

doc_events["File"] = {"on_update": "arab_streaming.streaming.files.changed"}

doc_events["*"]["before_naming"] = "arab_streaming.streaming.naming.before_naming"
doc_events["*"]["before_validate"] = [
	"arab_streaming.streaming.naming.allow_series",
	"arab_streaming.streaming.outbox.fence",
	"arab_streaming.streaming.outbox.begin_save",
]
doc_events["Branch"] = {
	"before_rename": "arab_streaming.streaming.naming.branch_identity",
	"on_trash": "arab_streaming.streaming.naming.branch_identity",
}

# The native User controller has stored its new password before this hook runs.
doc_events["User"] = {"on_update": "arab_streaming.streaming.user_passwords.capture"}

doc_events["*"]["autoname"] = "arab_streaming.streaming.naming.fixed_series_autoname"
before_job = ["arab_streaming.streaming.user_contacts.before_job"]
after_job = ["arab_streaming.streaming.user_contacts.after_job"]
doc_events["*"]["before_change"] = "arab_streaming.streaming.outbox.before_dbset"
doc_events["*"]["on_change"] = "arab_streaming.streaming.outbox.after_dbset"

on_login = "arab_streaming.streaming.identities.prevent_interactive_login"

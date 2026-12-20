import frappe


def wakeup():
	if not frappe.conf.get("arab_streaming_enabled"):
		return
	try:
		for item in frappe.get_all(
			"Streaming Initial Sync Run",
			filters={"status": "In Progress"},
			fields=["name", "master_instance", "lease_token"],
			limit_page_length=10,
		):
			frappe.enqueue(
				"arab_streaming.streaming.initial_sync.run_initial",
				name=item.master_instance,
				run_name=item.name,
				token=item.lease_token,
				timeout=900,
				job_id="streaming-initial-" + item.name + "-" + item.lease_token,
				deduplicate=True,
			)
		frappe.enqueue(
			"arab_streaming.tasks.run",
			queue="default",
			timeout=180,
			job_id="arab-streaming-events",
			deduplicate=True,
		)
	except Exception:
		frappe.log_error(title="Streaming wakeup failed")


def run():
	if not frappe.conf.get("arab_streaming_enabled") or frappe.conf.get("arab_streaming_site_role") not in (
		"Master",
		"Slave",
	):
		return
	from arab_streaming.streaming.delivery import run_peer
	from arab_streaming.streaming.user_passwords import scan

	repair_wakeup_schedule()
	scan()
	frappe.db.commit()

	dt = "Slave Instance" if frappe.conf.arab_streaming_site_role == "Master" else "Master Instance"
	for name in frappe.get_all(dt, filters={"enabled": 1, "connection_status": "Connected"}, pluck="name"):
		run_peer(dt, name)


def execute_only(only_peer=None):
	if not frappe.conf.get("arab_streaming_enabled"):
		return
	from arab_streaming.streaming.executor import execute_captures

	execute_captures(only_peer=only_peer)


def fetch_only(name):
	if not frappe.conf.get("arab_streaming_enabled"):
		return
	from arab_streaming.streaming.transport import exchange

	exchange(frappe.get_doc("Master Instance", name))


def repair_wakeup_schedule():
	"""A timezone change can leave Frappe's first cron tick hours in the future."""
	from frappe.utils.scheduler import is_scheduler_inactive

	name = frappe.db.get_value("Scheduled Job Type", {"method": "arab_streaming.tasks.wakeup"})
	if not name:
		return
	job = frappe.get_doc("Scheduled Job Type", name)
	baseline = frappe.utils.get_datetime(job.last_execution or job.creation)
	if job.stopped or baseline <= frappe.utils.now_datetime():
		return
	if not is_scheduler_inactive(verbose=False):
		# A real run resets last_execution in site time and respects Frappe's queue lock.
		try:
			job.enqueue(force=True)
		except Exception:
			frappe.log_error(title="Streaming scheduler recovery failed")


def push_pending_events():
	if not frappe.conf.get("arab_streaming_enabled") or frappe.conf.get("arab_streaming_site_role") != "Slave":
		return
	from arab_streaming.streaming.delivery import run_peer

	for name in connected_masters():
		run_peer("Master Instance", name, force_push=True)
	frappe.publish_realtime("list_update", {"doctype": "Dispatch Event"}, doctype="Dispatch Event")


def connected_masters():
	return frappe.get_all(
		"Master Instance", filters={"enabled": 1, "connection_status": "Connected"}, pluck="name"
	)

frappe.listview_settings["Streaming Deletion Template"] = {
	onload(list) {
		if (frappe.boot.arab_streaming_role !== "Slave") return;

		list.$frappe_list.hide();
		list.page.clear_primary_action();
		const panel = $('<section class="frappe-list p-4">').appendTo(list.page.main);
		const summary = $('<p>').text(__("Read-only policies from the master. Deletion applies to this slave only."));
		const content = $('<div aria-live="polite">');
		panel.append(summary, content);

		async function load() {
			content.text(__("Loading deletion policies…"));
			try {
				const { message: plans } = await frappe.call({
					method: "arab_streaming.api.policies.slave_deletion_plans",
					silent: true,
				});
				if (!plans.length) {
					content.text(__("The master currently authorizes no deletion policies for this slave."));
					return;
				}

				const table = $('<table class="table table-bordered">');
				const header = $("<tr>");
				for (const column of [__("DocType"), __("Template"), __("Keep Days"), __("Status")]) {
					header.append($('<th scope="col">').text(column));
				}
				table.append($("<thead>").append(header));

				const body = $("<tbody>");
				for (const plan of plans) {
					const row = $("<tr>");
					const status = plan.blocked ? __("Paused by local sync activity") : __("Authorized");
					for (const value of [plan.doctype, plan.template, String(plan.days), status]) {
						row.append($("<td>").text(value));
					}
					body.append(row);
				}
				content.empty().append(table.append(body));
			} catch {
				content.text(__("Could not load policies. Check the Master Instance connection and refresh."));
			}
		}

		list.page.set_primary_action(__("Refresh Policies"), load, "refresh");
		load();
	},
};

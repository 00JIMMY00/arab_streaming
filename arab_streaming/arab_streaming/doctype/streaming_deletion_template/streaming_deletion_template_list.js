frappe.listview_settings["Streaming Deletion Template"] = {
	onload(list) {
		if (frappe.boot.arab_streaming_role !== "Slave") return;

		list.can_create = false;
		list.page.clear_primary_action();
		list.page.add_inner_button(__("Refresh from Master"), async () => {
			await frappe.call({
				method: "arab_streaming.api.policies.refresh_slave_deletion_templates",
				freeze: true,
			});
			await list.refresh();
		});
	},
};

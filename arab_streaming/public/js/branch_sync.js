frappe.ui.form.on("Master Instance", {
	refresh(frm) {
		const store = frm.doc.__onload?.streaming_sync_store;
		if (!store || !frm.doc.enabled || frm.doc.connection_status !== "Connected"
			|| !["Not Started", "Failed"].includes(frm.doc.syncing_status)) return;

		const failed = frm.doc.syncing_status === "Failed";
		const label = failed ? __("Resume Branch Sync") : __("Sync Branch");
		const message = failed
			? __("Continue the saved copy for {0} and enable ongoing synchronization?", [frappe.utils.escape_html(store)])
			: __("Copy reference and customer data for {0} and enable ongoing synchronization? Shared rules can include other Stores.", [frappe.utils.escape_html(store)]);
		frm.remove_custom_button(__("Continue"), __("Previous Master Copy"));
		frm.remove_custom_button(__("Copy Existing Records"));
		// Frappe appends headlines. Replace the default automatic-sync instructions.
		frm.dashboard.clear_headline();
		frm.dashboard.set_headline(failed
			? __("Use Resume Branch Sync to continue the interrupted copy.")
			: __("Connected. Review Streaming Rules on the master, then choose Sync Branch to start synchronization."));
		frm.add_custom_button(label, () => {
			if (frm.is_dirty()) return frappe.msgprint(__("Save changes before starting synchronization."));
			frappe.confirm(message, () => frappe.call({
				method: "arab_streaming.onboarding.sync_branch",
				args: { name: frm.doc.name },
				freeze: true,
				callback: () => frm.reload_doc(),
			}));
		});
		frm.change_custom_button_type(label, null, "primary");
	},
});

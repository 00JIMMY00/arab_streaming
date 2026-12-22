frappe.ui.form.on("Streaming Deletion Template", {
	refresh(frm) {
		if (frappe.boot.arab_streaming_role !== "Master") {
			frm.disable_save();
			frm.set_intro(__("Manage deletion templates on the master."));
		}
	},
});

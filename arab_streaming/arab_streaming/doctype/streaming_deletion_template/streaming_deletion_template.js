frappe.ui.form.on("Streaming Deletion Template", {
	refresh(frm) {
		if (frappe.boot.arab_streaming_role !== "Master") {
			frm.disable_save();
			frm.set_intro(__("Deletion runs only on Slave Instances. Manage templates on the master."));
			return;
		}
		frm.set_intro(__("Deletion runs only on Slave Instances. Master records are kept."));
	},
});

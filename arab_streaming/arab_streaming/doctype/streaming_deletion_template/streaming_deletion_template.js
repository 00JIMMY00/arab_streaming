frappe.ui.form.on("Streaming Deletion Template", {
	refresh(frm) {
		if (frappe.boot.arab_streaming_role !== "Master") {
			frm.disable_save();
			frm.set_read_only();
			frm.set_df_property("branches", "hidden", 1);
			frm.set_df_property("all_branches", "hidden", 1);
			frm.set_intro(__("Read-only copy from the master. Deletion applies only to this slave."));
			return;
		}
		frm.set_intro(__("Deletion runs only on Slave Instances. Master records are kept."));
	},
});

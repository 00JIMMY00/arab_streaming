frappe.listview_settings['Dispatch Event'] = {
	add_fields: ['status', 'event_type'],
	onload(listview) {
		if (frappe.boot.arab_streaming_role !== 'Slave' || !frappe.user.has_role('System Manager')) return;
		listview.page.add_inner_button(__('Push Pending Events'), async () => {
			const { message } = await frappe.call({
				method: 'arab_streaming.api.actions.push_pending_events',
				type: 'POST',
				freeze: true
			});
			frappe.show_alert({
				message: message.queued ? __('Pending events queued for delivery') : __('Push already queued or running'),
				indicator: 'blue'
			});
			listview.refresh();
		});
	},
	get_indicator(doc) {
		const colors = {Pending: 'orange', Delivered: 'blue', Applied: 'green', Failed: 'red',
			'Delivery Failed': 'red', Ignored: 'gray', Skipped: 'gray', 'Completed with Skips': 'gray',
			'Partially Delivered': 'blue', 'Partially Applied': 'orange', 'Partially Ignored': 'orange',
			Synced: 'blue', 'Partially Synced': 'blue'};
		const label = doc.status === 'Synced' ? 'Delivered' : doc.status === 'Partially Synced' ? 'Partially Delivered' : doc.status;
		return [__(label), colors[doc.status] || 'gray', `status,=,${doc.status}`];
	}
};

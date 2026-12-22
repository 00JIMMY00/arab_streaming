frappe.ui.form.on('Master Instance', {
	refresh(frm) {
		const target = frm.doc.__onload?.connection_target || frappe.boot.arab_streaming_connection_target;
		frm.toggle_display('restaurant_branch', !target);
		frm.toggle_display('connection_target', Boolean(target));
		if (target && frm.fields_dict.connection_target) {
			const esc = frappe.utils.escape_html;
			const title = esc(target.name || __('Choose {0} when linking this connection.', [__(target.label)]));
			const value = target.name && target.local ? `<a href="/app/${frappe.router.slug(target.doctype)}/${encodeURIComponent(target.name)}">${title}</a>` : title;
			frm.fields_dict.connection_target.$wrapper.html(`<label class="control-label">${esc(__(target.label))}</label><p>${value}</p>`);
		}
		frm.add_custom_button(__('Sync Rules'), () => frappe.set_route('List', 'Streaming Rule'));
        if (!frm.is_new()) frappe.call({method: 'arab_streaming.api.rules.connection_summary', args: {doctype: frm.doctype, name: frm.doc.name}, callback(r) {
            const data = r.message;
            if (!data || !frm.fields_dict.streaming_rules_summary) return;
            const esc = frappe.utils.escape_html;
            frm.fields_dict.streaming_rules_summary.$wrapper.html(`<p><a href='/app/streaming-rule'>${__('Open Streaming Rules')}</a> — ${__(target ? 'Configure DocType and Direction on the master.' : 'Configure DocType, Direction and Branch on the master.')}</p><table class='table table-bordered'><tr><th>DocType</th><th>Direction</th><th>Scope</th><th>Status</th></tr>${data.rules.map(x => `<tr><td><a href='/app/streaming-rule/${encodeURIComponent(x.name)}'>${esc(x.doctype_name)}</a></td><td>${esc(x.direction)}</td><td>${esc(x.scope)}</td><td>${x.enabled ? 'Enabled' : 'Disabled'}</td></tr>`).join('')}</table><p>${__('Outstanding deliveries')}: ${data.outstanding}; ${__('Pending applications')}: ${data.pending}. ${esc(data.error || '')}</p>`);
        }});
		for (const table of ['syncing_doctypes', 'initial_sync_doctypes']) {
			if (frm.fields_dict[table]) frm.set_query('doctype_name', table, () => ({query: "arab_streaming.api.rules.doctype_query"}));
		}
		if (frm.__streaming_refresh_timer) clearTimeout(frm.__streaming_refresh_timer);
		if (frm.is_new()) return;
        frm.add_custom_button(__('Reconcile Stock'), () => frappe.call({method:'arab_streaming.api.actions.reconcile_stock', args:{doctype:frm.doctype,name:frm.doc.name}, freeze:true, callback:r=>frappe.msgprint(JSON.stringify(r.message))}), __('Events'));
		const action = (method, args = {}) => {
			if (frm.is_dirty()) return frappe.msgprint(__('Save your changes before running this action.'));
			return frappe.call({
			method: `arab_streaming.api.actions.${method}`, args: {name: frm.doc.name, ...args},
			freeze: true, callback(r) {
				if (method === 'ping') {
					const {master_time_zone, slave_time_zone} = r.message || {};
					if (master_time_zone && slave_time_zone && master_time_zone !== slave_time_zone) {
						frappe.msgprint(__('The master uses {0} and this site uses {1}. Review the site time zones before changing how existing timestamps are interpreted.', [master_time_zone, slave_time_zone]));
					} else {
						frappe.show_alert({message: __('Ping successful'), indicator: 'green'});
					}
				}
				if (r.message?.queued) {
					frappe.show_alert(__('Queued.'));
					if (['copy_existing_records', 'continue_sync'].includes(method)) {
						frm.layout.select_tab('connection_tab');
					}
				}
				frm.reload_doc();
			}
			});
		};
		const running = frm.doc.syncing_status === 'In Progress';
		for (const field of ['domain', 'access_key', 'secret', 'site_domain', 'initial_sync_doctypes', 'syncing_doctypes']) {
			frm.set_df_property(field, 'read_only', running ? 1 : 0);
		}
		if (running) frm.__streaming_refresh_timer = setTimeout(() => {
			const route = frappe.get_route();
			if (route[1] === 'Master Instance' && route[2] === frm.doc.name && !frm.is_dirty()) frm.reload_doc();
		}, 5000);
		if (frm.doc.enabled && frm.doc.syncing_status !== 'In Progress') {
			frm.add_custom_button(__('Link'), () => {
				if (frm.is_dirty()) return frappe.msgprint(__('Save your changes before Link.'));
				if (frm.doc.slave_name) return action('link', {branch: frm.doc.restaurant_branch});
				frappe.call({method: 'arab_streaming.api.actions.connection_targets', args: {name: frm.doc.name},
					callback(r) {
						const data = r.message;
						if (!data?.targets?.length) return frappe.msgprint(__('No available connection targets were found.'));
						frappe.prompt([{fieldname: 'target', label: __(data.label), fieldtype: 'Select',
							options: data.targets.map(row => ({value: row.name, label: row.label || row.name})), reqd: 1}],
							values => action('link_target', values), __('Link to master'), __('Link'));
					}
				});
			}, __('Connection'));
			if (frm.doc.slave_name) frm.add_custom_button(__('Ping'), () => action('ping'), __('Connection'));
		}
		if (frm.doc.connection_status === 'Connected') {
			if (frm.doc.enabled && frm.doc.syncing_status === 'Complete') {
				frm.add_custom_button(__('Slave Deletion Policies'), async () => {
					const {message: plans} = await frappe.call({
						method: 'arab_streaming.api.policies.slave_deletion_plans',
						args: {name: frm.doc.name},
						freeze: true,
					});
					const escape = frappe.utils.escape_html;
					const rows = plans.map(plan => `<tr><td>${escape(plan.doctype)}</td>
						<td>${escape(plan.template)}</td><td>${escape(String(plan.days))}</td>
						<td>${plan.blocked ? __('Paused by local sync activity') : __('Authorized')}</td></tr>`);
					frappe.msgprint({
						title: __('Slave Deletion Policies'),
						message: `<p>${__('Deletion applies only to records on this slave.')}</p>` +
							(rows.length ? `<table class="table table-bordered"><thead><tr>
								<th>${__('DocType')}</th><th>${__('Template')}</th><th>${__('Keep Days')}</th>
								<th>${__('Status')}</th></tr></thead><tbody>${rows.join('')}</tbody></table>`
								: `<p>${__('The master currently authorizes no deletion policies for this slave.')}</p>`),
					});
				}, __('Connection'));
			}
			if (running) {
				frm.add_custom_button(__('Stop Copy'), () => frappe.confirm(
					__('Stop this copy? Records already copied will remain.'),
					() => action('fail_sync')), __('Copy Actions'));
			} else if (frm.doc.enabled) {
				if (frm.doc.syncing_status === 'Failed') {
					frm.add_custom_button(__('Resume Copy'), () => action('continue_sync'), __('Copy Actions'));
				}
				frm.add_custom_button(__('Copy Existing Records'), () => {
					if (frm.is_dirty()) return frappe.msgprint(__('Save your changes before running this action.'));
					const selected = frm.get_selected().initial_sync_doctypes;
					const rows = selected || (frm.doc.initial_sync_doctypes || []).map(row => row.name);
					if (!rows.length) {
						frm.layout.select_tab('initial_copy_tab');
						return frappe.msgprint(__('Add and save DocTypes in Copy Existing Records first.'));
					}
					const message = selected
						? __('Pull records from the master for the {0} checked rows?', [rows.length])
						: __('Pull records from the master for all {0} rows in the saved copy table?', [rows.length]);
					frappe.confirm(message, () => action('copy_existing_records', {row_names: rows}));
				});
			}
			frm.add_custom_button(__('Fetch Remote Events'), () => action('fetch'), __('Events'));
			frm.add_custom_button(__('Execute Pending Events'), () => action('execute'), __('Events'));
			frm.add_custom_button(__('Disconnect'), () => action('disconnect'), __('Connection'));
		}
		frm.add_custom_button(__(frm.doc.enabled ? 'Disable' : 'Enable'), () => action('set_enabled', {
			doctype: 'Master Instance', enabled: frm.doc.enabled ? 0 : 1
		}), __('Connection'));
		frm.dashboard.set_headline(frm.doc.connection_status === 'Connected'
			? __('To pull existing records from the master, use the copy table on this form. Watch progress on the Connection tab.')
			: __('Save the connection details, then use Connection → Link.'));
	}
});

from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    # business settings (real fields on the company)
    fs_crew_cashtag = fields.Char(related='company_id.fs_crew_cashtag', readonly=False)
    fs_crew_venmo = fields.Char(related='company_id.fs_crew_venmo', readonly=False)
    fs_crew_zelle = fields.Char(related='company_id.fs_crew_zelle', readonly=False)
    fs_crew_review_url = fields.Char(related='company_id.fs_crew_review_url', readonly=False)
    fs_crew_text_on_my_way = fields.Text(related='company_id.fs_crew_text_on_my_way', readonly=False)
    fs_crew_text_eta = fields.Text(related='company_id.fs_crew_text_eta', readonly=False)
    fs_crew_text_confirm = fields.Text(related='company_id.fs_crew_text_confirm', readonly=False)
    fs_crew_text_review = fields.Text(related='company_id.fs_crew_text_review', readonly=False)
    fs_crew_plan_heading = fields.Char(related='company_id.fs_crew_plan_heading', readonly=False)
    fs_crew_payments_heading = fields.Char(related='company_id.fs_crew_payments_heading', readonly=False)
    fs_crew_customer_types = fields.Text(related='company_id.fs_crew_customer_types', readonly=False)
    fs_crew_use_odoo_logo = fields.Boolean(related='company_id.fs_crew_use_odoo_logo', readonly=False)
    fs_crew_industry = fields.Selection(related='company_id.fs_crew_industry', readonly=False)
    fs_crew_discount_presets = fields.Char(related='company_id.fs_crew_discount_presets', readonly=False)
    fs_crew_reminders_on = fields.Boolean(related='company_id.fs_crew_reminders_on', readonly=False)
    fs_crew_followup_months = fields.Integer(related='company_id.fs_crew_followup_months', readonly=False)
    fs_crew_warranty_notice_days = fields.Integer(related='company_id.fs_crew_warranty_notice_days', readonly=False)
    fs_crew_reminder_user_id = fields.Many2one(related='company_id.fs_crew_reminder_user_id', readonly=False)

    # updater (read only, filled from the updater's status)
    fs_crew_state = fields.Char(compute='_compute_fs_crew')
    fs_crew_running = fields.Char(compute='_compute_fs_crew')
    fs_crew_latest = fields.Char(compute='_compute_fs_crew')
    fs_crew_notes = fields.Text(compute='_compute_fs_crew')
    fs_crew_last_checked = fields.Char(compute='_compute_fs_crew')
    fs_crew_check_error = fields.Char(compute='_compute_fs_crew')
    fs_crew_writable_problem = fields.Char(compute='_compute_fs_crew')
    fs_crew_fix_line = fields.Char(compute='_compute_fs_crew')
    fs_crew_restart_line = fields.Char(compute='_compute_fs_crew')
    fs_crew_backup = fields.Char(compute='_compute_fs_crew')
    fs_crew_restart_mode = fields.Char(compute='_compute_fs_crew')
    fs_crew_restart_note = fields.Char(compute='_compute_fs_crew')
    fs_crew_modules = fields.Char(compute='_compute_fs_crew')
    fs_crew_not_installed = fields.Char(compute='_compute_fs_crew')
    fs_crew_can_rollback = fields.Boolean(compute='_compute_fs_crew')
    fs_crew_self_update = fields.Boolean(compute='_compute_fs_crew')
    fs_crew_github_token = fields.Char(
        string='GitHub access key', help='Only needed while the FS Crew repository is private. Read-only key.',
        config_parameter='fs_crew.github_token', groups='base.group_system')
    fs_crew_skip_backup = fields.Boolean(
        string="Don't try an automatic database backup", help='Tick this if you keep your own backups.',
        config_parameter='fs_crew.skip_backup', groups='base.group_system')

    @api.depends_context('uid')
    def _compute_fs_crew(self):
        s = self.env['fs_crew.updater'].status() if self.env.user.has_group('base.group_system') else {}
        for r in self:
            r.fs_crew_state = s.get('state', '')
            r.fs_crew_running = s.get('running', '')
            r.fs_crew_latest = s.get('latest', '')
            r.fs_crew_notes = s.get('notes', '')
            r.fs_crew_last_checked = s.get('last_checked', '')
            r.fs_crew_check_error = s.get('check_error', '')
            r.fs_crew_writable_problem = s.get('writable_problem', '')
            r.fs_crew_fix_line = s.get('fix_line', '')
            r.fs_crew_restart_line = s.get('restart_line', '')
            r.fs_crew_backup = s.get('backup', '')
            r.fs_crew_restart_mode = s.get('restart_mode', '')
            r.fs_crew_restart_note = s.get('restart_note', '')
            r.fs_crew_modules = ', '.join('%s %s' % kv for kv in s.get('modules', {}).items())
            r.fs_crew_not_installed = ', '.join(s.get('not_installed', []))
            r.fs_crew_can_rollback = s.get('can_rollback', False)
            r.fs_crew_self_update = s.get('self_update', False)

    def _fs_crew_reload(self):
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_fs_crew_check(self):
        self.env['fs_crew.updater'].check_now()
        return self._fs_crew_reload()

    def action_fs_crew_update(self):
        self.env['fs_crew.updater'].update_now()
        return self._fs_crew_reload()

    def action_fs_crew_finish(self):
        return self.env['fs_crew.updater'].finish_update() or self._fs_crew_reload()

    def action_fs_crew_restart(self):
        self.env['fs_crew.updater'].restart_odoo()
        return {'type': 'ir.actions.act_url', 'url': '/fs_crew/restarting', 'target': 'self'}

    def action_fs_crew_refresh_apps(self):
        self.env['fs_crew.updater'].refresh_apps_list()
        return self._fs_crew_reload()

    def action_fs_crew_rollback(self):
        self.env['fs_crew.updater'].rollback()
        return self._fs_crew_reload()

    def action_fs_crew_link_groups(self):
        self.env['fs_crew.role.links'].link_groups()
        return self._fs_crew_reload()

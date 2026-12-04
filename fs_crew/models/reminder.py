from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class FsCrewReminderLog(models.Model):
    """One row per to-do the nightly job made, so a to-do is never made twice, even if someone
    finishes or deletes it, and even when the job runs again the same night."""
    _name = 'fs_crew.reminder.log'
    _description = 'FS Crew reminder log'
    _order = 'id desc'

    kind = fields.Char(required=True, index=True)
    res_model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    key = fields.Char(required=True, help='What makes this reminder different from the next one on the same record.')
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)

    _once = models.Constraint('UNIQUE(kind, res_model, res_id, key)', 'This reminder was already made.')


class FsCrewReminder(models.AbstractModel):
    _name = 'fs_crew.reminder'
    _description = 'FS Crew nightly reminders'

    @api.model
    def _cron_run(self):
        self.run()

    @api.model
    def run(self):
        """Makes today's to-dos for every company that switched reminders on. Returns how many it made.
        Only creates to-dos; it never edits or deletes records and never contacts customers."""
        made = 0
        for company in self.env['res.company'].sudo().search([('fs_crew_reminders_on', '=', True)]):
            made += self.with_company(company).sudo()._run_company(company)
        return made

    @api.model
    def _run_company(self, company):
        return self._followups(company) + self._source_extras(company)

    @api.model
    def _source_extras(self, company):
        """Other parts of the family add their own reminders here."""
        return 0

    @api.model
    def _user_for(self, company):
        user = company.fs_crew_reminder_user_id
        if user and user.active:
            return user
        owner = self.env.ref('fs_crew.group_owner', raise_if_not_found=False)
        if owner:
            user = self.env['res.users'].sudo().search([('group_ids', 'in', owner.id), ('company_ids', 'in', company.id)], order='id', limit=1)
            if user:
                return user
        return self.env.ref('base.user_admin', raise_if_not_found=False) or self.env['res.users']

    @api.model
    def _todo(self, company, record, kind, key, summary, note='', deadline=None):
        """Makes one to-do on `record` unless this exact reminder was made before. True if made."""
        user = self._user_for(company)
        if not user:
            return False
        log = self.env['fs_crew.reminder.log'].sudo()
        if log.search_count([('kind', '=', kind), ('res_model', '=', record._name), ('res_id', '=', record.id), ('key', '=', key)]):
            return False
        with self.env.cr.savepoint():
            record.sudo().activity_schedule('mail.mail_activity_data_todo', date_deadline=deadline or fields.Date.context_today(self),
                                            summary=summary, note=note, user_id=user.id)
            log.create({'kind': kind, 'res_model': record._name, 'res_id': record.id, 'key': key, 'company_id': company.id})
        self.env['fs_crew.push'].notify_users(user, summary, note, {'kind': kind, 'model': record._name, 'id': record.id})
        return True

    @api.model
    def _followups(self, company):
        """A to-do on the customer a set number of months after an invoice. Only invoices that reached the
        date within the last 30 days, so turning this on never sweeps up old history."""
        months = company.fs_crew_followup_months
        if months <= 0 or 'account.move' not in self.env:
            return 0
        today = fields.Date.context_today(self)
        newest = today - relativedelta(months=months)
        oldest = newest - relativedelta(days=30)
        invoices = self.env['account.move'].sudo().search([
            ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('company_id', '=', company.id),
            ('invoice_date', '>=', oldest), ('invoice_date', '<=', newest), ('partner_id', '!=', False)])
        made = 0
        for inv in invoices:
            if self._todo(company, inv.partner_id, 'followup', 'move:%s' % inv.id,
                          self.env._('Follow up: %s', inv.name or inv.ref or ''),
                          self.env._('Invoice %(name)s was %(months)s months ago. Call to see how the work is holding up.', name=inv.name or '', months=months)):
                made += 1
        return made

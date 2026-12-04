import psycopg2

from odoo import api, fields, models
from odoo.exceptions import UserError


class FsCrewRepairOffer(models.Model):
    """A repair found on an inspection that never reached the invoice, kept so sales can call the customer.
    One per repair: the job and repair ids from the phone are unique together, so it can never be made twice."""
    _name = 'fs_crew.repair.offer'
    _description = 'FS Crew repair offer'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'due_date, id desc'

    name = fields.Char('Repair', required=True)
    where = fields.Char('Where', help='For example Door 1, Door 2 opener, Gate.')
    partner_id = fields.Many2one('res.partner', 'Customer', required=True, tracking=True)
    job_ref = fields.Char('Job id (from the app)', index=True)
    repair_ref = fields.Char('Repair id (from the app)')
    due_date = fields.Date('Call by')
    user_id = fields.Many2one('res.users', 'Sales contact')
    state = fields.Selection([('open', 'Open'), ('sold', 'Sold'), ('declined', 'Declined')], default='open', required=True, tracking=True, index=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)

    _once = models.Constraint('UNIQUE(job_ref, repair_ref)', 'This repair was already offered for this job.')

    def action_sold(self):
        self.write({'state': 'sold'})

    def action_declined(self):
        self.write({'state': 'declined'})

    @api.model
    def fs_crew_offer_once(self, job_ref, repair_ref, vals):
        """Makes the offer unless this job's repair already has one. Returns {'id', 'created'}."""
        job_ref, repair_ref = (job_ref or '').strip(), (repair_ref or '').strip()
        if not job_ref or not repair_ref:
            raise UserError(self.env._('A job id and a repair id are needed.'))
        found = self.search([('job_ref', '=', job_ref), ('repair_ref', '=', repair_ref)], limit=1)
        if found:
            return {'id': found.id, 'created': False}
        allowed = {k: v for k, v in (vals or {}).items() if k in ('name', 'where', 'partner_id', 'due_date', 'user_id')}
        try:
            with self.env.cr.savepoint():
                rec = self.create(dict(allowed, job_ref=job_ref, repair_ref=repair_ref))
        except psycopg2.errors.UniqueViolation:
            found = self.search([('job_ref', '=', job_ref), ('repair_ref', '=', repair_ref)], limit=1)
            if not found:
                raise
            return {'id': found.id, 'created': False}
        return {'id': rec.id, 'created': True}

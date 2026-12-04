import psycopg2

from odoo import api, fields, models
from odoo.exceptions import UserError


class FsCrewPartsRequest(models.Model):
    """A request for parts (for example from a salesperson), with lines and a status, instead of a to-do
    with a title convention. Nothing is ordered from here: the buyer makes the order the usual way and
    moves the request along."""
    _name = 'fs_crew.parts.request'
    _description = 'FS Crew parts request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'needed_by, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    app_id = fields.Char('App id', copy=False, index='btree_not_null', help='Set by the phone app so a repeat send never makes a double.')
    partner_id = fields.Many2one('res.partner', 'Customer', required=True, tracking=True)
    requested_by_id = fields.Many2one('res.users', 'Asked by', default=lambda s: s.env.user, readonly=True)
    needed_by = fields.Date('Needed by')
    note = fields.Text()
    state = fields.Selection([('asked', 'Asked'), ('ordered', 'Ordered'), ('received', 'Received'), ('cancelled', 'Cancelled')],
                             default='asked', required=True, tracking=True, index=True)
    line_ids = fields.One2many('fs_crew.parts.request.line', 'request_id', 'Parts')
    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company)

    _app_id_unique = models.Constraint('UNIQUE(app_id)', 'This app id is already used by another request.')

    @api.depends('line_ids.name', 'line_ids.qty')
    def _compute_name(self):
        for rec in self:
            lines = rec.line_ids
            if not lines:
                rec.name = self.env._('Parts request')
                continue
            first = '%s x %s' % (lines[0].qty, lines[0].name)
            rec.name = ('%s + %s more' % (first, len(lines) - 1) if len(lines) > 1 else first)[:120]

    @api.constrains('line_ids', 'state')
    def _check_lines(self):
        for rec in self:
            if rec.state != 'cancelled' and not rec.line_ids:
                raise UserError(self.env._('Add at least one part.'))

    def action_ordered(self):
        self.filtered(lambda r: r.state == 'asked').write({'state': 'ordered'})

    def action_received(self):
        self.filtered(lambda r: r.state in ('asked', 'ordered')).write({'state': 'received'})

    def action_cancel(self):
        self.filtered(lambda r: r.state in ('asked', 'ordered')).write({'state': 'cancelled'})

    @api.model
    def fs_crew_create_once(self, app_id, vals, lines):
        """Makes the request unless one with this app id exists. `lines` is [{'name', 'qty'}]. Safe to repeat,
        and safe when two phones send at once. Returns {'id', 'created'}."""
        app_id = (app_id or '').strip()
        if not app_id:
            raise UserError(self.env._('An app id is needed.'))
        found = self.search([('app_id', '=', app_id)], limit=1)
        if found:
            return {'id': found.id, 'created': False}
        clean = [{'name': (ln.get('name') or '').strip(), 'qty': ln.get('qty') or 0} for ln in (lines or [])]
        clean = [ln for ln in clean if ln['name'] and ln['qty'] > 0]
        if not clean:
            raise UserError(self.env._('Add at least one part.'))
        allowed = {k: v for k, v in (vals or {}).items() if k in ('partner_id', 'needed_by', 'note')}
        try:
            with self.env.cr.savepoint():
                rec = self.create(dict(allowed, app_id=app_id, line_ids=[(0, 0, ln) for ln in clean]))
        except psycopg2.errors.UniqueViolation:
            found = self.search([('app_id', '=', app_id)], limit=1)
            if not found:
                raise
            return {'id': found.id, 'created': False}
        return {'id': rec.id, 'created': True}


class FsCrewPartsRequestLine(models.Model):
    _name = 'fs_crew.parts.request.line'
    _description = 'FS Crew parts request line'
    _order = 'id'

    request_id = fields.Many2one('fs_crew.parts.request', required=True, ondelete='cascade', index=True)
    name = fields.Char('Part', required=True)
    qty = fields.Float('Quantity', required=True, default=1.0)

    _qty_positive = models.Constraint('CHECK(qty > 0)', 'The quantity must be above 0.')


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

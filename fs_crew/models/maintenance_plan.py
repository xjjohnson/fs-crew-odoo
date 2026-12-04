from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FsCrewMaintenancePlan(models.Model):
    _name = 'fs_crew.maintenance.plan'
    _description = 'Maintenance plan'
    _order = 'sequence, id'

    name = fields.Char(required=True)
    description = fields.Text('What the customer is told is included')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, required=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    every_months = fields.Integer('Visit every (months)', default=12, required=True)
    visits_per_year = fields.Integer(default=1, required=True)
    days_ahead = fields.Integer('Make the visit this many days early', default=30)
    term_months = fields.Integer('Plan length (months, 0 = ongoing)', default=12)
    renews = fields.Boolean('Set up again at the end of the term')
    notice_days = fields.Integer('Show the renewal notice this many days before the end', default=30)
    price = fields.Monetary('Fee', currency_field='currency_id', default=0.0, help='0 means no charge (record only).')
    perks = fields.Text('Perks', help='One per line, for example "Priority scheduling".')
    audience = fields.Selection([('all', 'Everyone'), ('homes', 'Homes'), ('commercial', 'Commercial')], default='all', required=True)
    customer_type_ids = fields.Many2many('res.partner.category', string='Customer types', help='Empty means everyone.')

    @api.constrains('every_months', 'visits_per_year', 'days_ahead', 'term_months', 'notice_days', 'price')
    def _check_numbers(self):
        for p in self:
            if p.every_months < 1:
                raise ValidationError(self.env._('"Visit every" must be at least 1 month.'))
            if p.visits_per_year < 1:
                raise ValidationError(self.env._('A plan needs at least one visit a year.'))
            if p.days_ahead < 0 or p.notice_days < 0 or p.term_months < 0:
                raise ValidationError(self.env._('Days and months cannot be negative.'))
            if p.price < 0:
                raise ValidationError(self.env._('The fee cannot be negative.'))

    @api.model
    def fs_crew_plans(self):
        """Plans for the phone app, with the same names its own plan screens use."""
        out = []
        for p in self.search([]):
            out.append({
                'id': p.id,
                'name': p.name,
                'description': p.description or '',
                'everyMonths': p.every_months,
                'visitsPerYear': p.visits_per_year,
                'daysAhead': p.days_ahead,
                'termMonths': p.term_months,
                'renews': p.renews,
                'noticeDays': p.notice_days,
                'priceCents': round(p.price * 100),
                'perks': [x.strip() for x in (p.perks or '').splitlines() if x.strip()],
                'audience': p.audience,
                'types': p.customer_type_ids.mapped('name'),
                'sort': p.sequence,
                'active': p.active,
            })
        return out

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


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
        return self._fs_crew_plan_rows(self.search([]))

    @api.model
    def _fs_crew_plan_rows(self, plans):
        out = []
        for p in plans:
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

    # App name -> field, for fs_crew_save_plan. `types` and `perks` are handled on their own.
    _FS_CREW_PLAN_SAVE = {
        'name': 'name', 'description': 'description', 'everyMonths': 'every_months', 'visitsPerYear': 'visits_per_year',
        'daysAhead': 'days_ahead', 'termMonths': 'term_months', 'renews': 'renews', 'noticeDays': 'notice_days',
        'audience': 'audience', 'sort': 'sequence', 'active': 'active',
    }

    @api.model
    def fs_crew_save_plan(self, values, request_id=None):
        """Creates or edits one plan from the app, with the same names fs_crew_plans() gives (`id` to edit, none to
        create). Owners and administrators only; own company only. Returns the plan in the app's shape.
        With a request id, a repeat of the same call returns the first answer and changes nothing."""
        if request_id:
            return self.env['fs_crew.request.once']._run_once(request_id, 'save_plan', lambda: self.fs_crew_save_plan(values))
        user = self.env.user
        if not (user.has_group('fs_crew.group_owner') or user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an Owner can change maintenance plans.'))
        values = dict(values or {})
        plan_id = values.pop('id', None)
        allowed = set(self._FS_CREW_PLAN_SAVE) | {'priceCents', 'perks', 'types'}
        unknown = sorted(set(values) - allowed)
        if unknown:
            raise UserError(self.env._('These plan details cannot be changed here: %s', ', '.join(unknown)))
        vals = {field: values[key] for key, field in self._FS_CREW_PLAN_SAVE.items() if key in values}
        if 'priceCents' in values:
            vals['price'] = (int(values['priceCents'] or 0)) / 100.0
        if 'perks' in values:
            perks = values['perks'] or []
            vals['perks'] = '\n'.join(str(x).strip() for x in perks if str(x).strip()) if isinstance(perks, (list, tuple)) else perks
        if 'types' in values:
            Tag = self.env['res.partner.category'].sudo()
            tags = Tag
            for name in values['types'] or []:
                name = str(name).strip()
                if name:
                    tags |= Tag.search([('name', '=ilike', name)], limit=1) or Tag.create({'name': name})
            vals['customer_type_ids'] = [(6, 0, tags.ids)]
        Plan = self.sudo().with_context(active_test=False)
        if plan_id:
            plan = Plan.browse(int(plan_id)).exists()
            if not plan or plan.company_id != self.env.company:
                raise UserError(self.env._('This plan was not found.'))
            plan.write(vals)
        else:
            if not vals.get('name'):
                raise UserError(self.env._('A plan needs a name.'))
            plan = Plan.create(dict(vals, company_id=self.env.company.id))
        return self._fs_crew_plan_rows(plan)[0]

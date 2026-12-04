from odoo import api, models
from odoo.exceptions import AccessError, UserError


class FsCrewMaintenancePlan(models.AbstractModel):
    """Maintenance plans for the phone app, kept in Odoo's own records: a plan is a normal product (name, description, price)
    that starts an OCA Field Service recurring order when sold, with a recurring template and a repeat rule. This model
    holds no data; it only gives the app the plan shape it has always used."""
    _name = 'fs_crew.maintenance.plan'
    _description = 'FS Crew maintenance plans (app calls over Odoo products and recurring orders)'

    # What an older app may still send. These have no place in Odoo's own records and are ignored.
    _DROPPED = {'perks', 'types', 'visitsPerYear', 'termMonths', 'renews', 'noticeDays', 'audience'}

    @api.model
    def _plans(self, active_test=True):
        return self.env['product.template'].sudo().with_context(active_test=active_test).search(
            [('field_service_tracking', '=', 'recurring'), ('company_id', 'in', (False, self.env.company.id))])

    @api.model
    def _every_months(self, freq_set):
        rules = freq_set.fsm_frequency_ids.filtered(lambda f: not f.is_exclusive)
        if len(rules) != 1:
            return None
        if rules.interval_type == 'monthly':
            return rules.interval
        if rules.interval_type == 'yearly':
            return rules.interval * 12
        return None

    @api.model
    def _rows(self, plans):
        out = []
        for p in plans:
            tmpl = p.fsm_recurring_template_id
            fset = tmpl.fsm_frequency_set_id
            every = self._every_months(fset) if fset else None
            out.append({
                'id': p.id,
                'name': p.name,
                'description': p.description_sale or '',
                'everyMonths': every,
                'visitsPerYear': round(12 / every) if every else None,
                'daysAhead': fset.schedule_days if fset else None,
                'priceCents': round(p.list_price * 100),
                'sort': p.sequence,
                'active': p.active,
            })
        return out

    @api.model
    def fs_crew_plans(self):
        """Plans for the phone app. A plan is a product that starts a recurring order. The repeat and days-ahead
        answers are empty when the plan's repeat rule is not a single monthly or yearly rule."""
        return self._rows(self._plans())

    @api.model
    def fs_crew_save_plan(self, values, request_id=None):
        """Creates or edits one plan (`id` to edit, none to create). Owners and administrators only; own company.
        Saves the product and, with `everyMonths`, its repeat rule. With a request id a repeat returns the first answer."""
        if request_id:
            return self.env['fs_crew.request.once']._run_once(request_id, 'save_plan', lambda: self.fs_crew_save_plan(values))
        user = self.env.user
        if not (user.has_group('fs_crew.group_owner') or user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an Owner can change maintenance plans.'))
        values = dict(values or {})
        plan_id = values.pop('id', None)
        for key in self._DROPPED:
            values.pop(key, None)
        allowed = {'name', 'description', 'priceCents', 'everyMonths', 'daysAhead', 'sort', 'active'}
        unknown = sorted(set(values) - allowed)
        if unknown:
            raise UserError(self.env._('These plan details cannot be changed here: %s', ', '.join(unknown)))
        for key in ('everyMonths', 'daysAhead'):
            if key in values and values[key] is not None and int(values[key]) < (1 if key == 'everyMonths' else 0):
                raise UserError(self.env._('"Visit every" must be at least 1 month and days cannot be negative.'))
        if 'priceCents' in values and int(values['priceCents'] or 0) < 0:
            raise UserError(self.env._('The fee cannot be negative.'))
        Product = self.env['product.template'].sudo().with_context(active_test=False)
        if plan_id:
            plan = Product.browse(int(plan_id)).exists()
            if not plan or plan.field_service_tracking != 'recurring' or plan.company_id not in (self.env['res.company'], self.env.company):
                raise UserError(self.env._('This plan was not found.'))
        else:
            if not values.get('name'):
                raise UserError(self.env._('A plan needs a name.'))
            plan = Product.create({
                'name': values['name'], 'type': 'service', 'sale_ok': True, 'purchase_ok': False,
                'field_service_tracking': 'recurring', 'company_id': self.env.company.id})
        vals = {}
        if 'name' in values and values['name']:
            vals['name'] = values['name']
        if 'description' in values:
            vals['description_sale'] = values['description'] or False
        if 'priceCents' in values:
            vals['list_price'] = int(values['priceCents'] or 0) / 100.0
        if 'sort' in values:
            vals['sequence'] = int(values['sort'] or 0)
        if 'active' in values:
            vals['active'] = bool(values['active'])
        if 'everyMonths' in values or 'daysAhead' in values or not plan.fsm_recurring_template_id:
            self._set_schedule(plan, values.get('everyMonths'), values.get('daysAhead'), vals.get('name') or plan.name)
        if vals:
            plan.write(vals)
        return self._rows(plan)[0]

    @api.model
    def _set_schedule(self, plan, every, days, name):
        """Gives the plan a recurring template with one repeat rule (every N months). Odoo's own models, nothing of ours."""
        env = self.sudo().env
        tmpl = plan.fsm_recurring_template_id
        fset = tmpl.fsm_frequency_set_id
        if not tmpl:
            fset = env['fsm.frequency.set'].create({'name': name})
            tmpl = env['fsm.recurring.template'].create({'name': name, 'fsm_frequency_set_id': fset.id})
            plan.fsm_recurring_template_id = tmpl
        elif not fset:
            fset = env['fsm.frequency.set'].create({'name': name})
            tmpl.fsm_frequency_set_id = fset
        if every:
            every = int(every)
            Freq = env['fsm.frequency']
            rule = Freq.search([('interval_type', '=', 'monthly'), ('interval', '=', every), ('is_exclusive', '=', False),
                                ('use_bymonthday', '=', False), ('use_byweekday', '=', False), ('use_bymonth', '=', False)], limit=1) \
                or Freq.create({'name': self.env._('Every %s months', every), 'interval_type': 'monthly', 'interval': every})
            fset.fsm_frequency_ids = [(6, 0, rule.ids)]
        if days is not None:
            fset.schedule_days = int(days)

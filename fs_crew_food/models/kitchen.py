from odoo import api, fields, models
from odoo.exceptions import UserError


class FsCrewFoodKitchenCheck(models.Model):
    """The daily kitchen check: fridge and freezer temperatures, surfaces, hands."""
    _name = 'fs_crew.food.kitchen.check'
    _description = 'Kitchen check'
    _inherit = ['fs_crew.food.by.who', 'mail.thread', 'mail.activity.mixin']
    _order = 'date desc'

    fridge_temp = fields.Float('Fridge (°F)', digits=(5, 1))
    freezer_temp = fields.Float('Freezer (°F)', digits=(5, 1))
    surfaces_clean = fields.Boolean('Surfaces cleaned')
    hands_ok = fields.Boolean('Hands washed and covered')
    notes = fields.Text()
    out_of_range = fields.Boolean('Temperature out of range', compute='_compute_out_of_range', store=True)

    @api.model
    def _limits(self):
        s = self.env['fs_crew.app.setting'].sudo()._rows()

        def num(key, default):
            row = s.get(key)
            try:
                return float(row.value) if row and row.value else default
            except ValueError:
                return default
        return num('food.fridge_max_f', 41.0), num('food.freezer_max_f', 0.0)

    @api.depends('fridge_temp', 'freezer_temp')
    def _compute_out_of_range(self):
        fridge_max, freezer_max = self._limits()
        for r in self:
            r.out_of_range = r.fridge_temp > fridge_max or r.freezer_temp > freezer_max

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        recs.filtered('out_of_range')._fs_crew_food_alert()
        return recs

    def _fs_crew_food_alert(self):
        """Optional automation (off until the Owner switches on the app setting food.temperature_alerts):
        a to-do for each Owner when a reading is out of range. Never a text message."""
        row = self.env['fs_crew.app.setting'].sudo()._rows().get('food.temperature_alerts')
        if not self or not row or (row.value or '').strip().lower() not in ('on', 'yes', 'true', '1'):
            return
        owners = self.env.ref('fs_crew.group_owner').sudo().all_user_ids.filtered(lambda u: not u.share and u.active)
        todo = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        fridge_max, freezer_max = self._limits()
        for r in self.sudo():
            for owner in owners:
                r.activity_schedule(
                    activity_type_id=todo.id if todo else False, user_id=owner.id,
                    summary=self.env._('Kitchen check: temperature out of range'),
                    note=self.env._('Fridge %(f)s°F (limit %(fm)s), freezer %(z)s°F (limit %(zm)s), by %(who)s.',
                                    f=r.fridge_temp, fm=fridge_max, z=r.freezer_temp, zm=freezer_max, who=r.user_id.name))


class FsCrewFoodTasting(models.Model):
    _name = 'fs_crew.food.tasting'
    _description = 'Tasting'
    _inherit = ['fs_crew.food.by.who']
    _order = 'date desc'

    product_id = fields.Many2one('product.product', 'What was tasted')
    production_id = fields.Many2one('mrp.production', 'Batch')
    what = fields.Char('What (if not a product)')
    score = fields.Integer(help='1 to 5')
    comment = fields.Text()

    @api.constrains('score')
    def _check_score(self):
        for r in self:
            if r.score and not 1 <= r.score <= 5:
                raise UserError(self.env._('The score goes from 1 to 5.'))


class FsCrewFoodShelfCheck(models.Model):
    _name = 'fs_crew.food.shelf.check'
    _description = 'Shelf-life check'
    _inherit = ['fs_crew.food.by.who']
    _order = 'date desc'

    product_id = fields.Many2one('product.product', 'Product', required=True)
    lot_id = fields.Many2one('stock.lot', 'Batch number')
    result = fields.Selection([('good', 'Good'), ('off', 'Off')], required=True, default='good')
    notes = fields.Text()


class FsCrewFoodTestBatch(models.Model):
    _name = 'fs_crew.food.test.batch'
    _description = 'Test batch'
    _inherit = ['fs_crew.food.by.who']
    _order = 'date desc'

    bom_id = fields.Many2one('mrp.bom', 'Recipe')
    product_tmpl_id = fields.Many2one('product.template', 'Product')
    result = fields.Selection([('good', 'Good'), ('adjust', 'Needs changes'), ('failed', 'Failed')], required=True, default='good')
    notes = fields.Text()


class FsCrewFoodChecklistStep(models.Model):
    """The batch checklist (wash jars, cook, fill, seal, label...), owned here. Empty: the app keeps its built-in list."""
    _name = 'fs_crew.food.checklist.step'
    _description = 'Batch checklist step'
    _order = 'sequence, id'

    name = fields.Char('Step', required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    product_tmpl_ids = fields.Many2many('product.template', string='Only for these products', help='Empty: every batch.')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)

    @api.model
    def food_checklist_template(self, product_tmpl_id=None):
        """The batch steps in order: [{id, name}]. Steps limited to other products are left out. Empty list: keep the
        app's built-in steps."""
        steps = self.search([])
        if product_tmpl_id:
            steps = steps.filtered(lambda s: not s.product_tmpl_ids or int(product_tmpl_id) in s.product_tmpl_ids.ids)
        else:
            steps = steps.filtered(lambda s: not s.product_tmpl_ids)
        return [{'id': s.id, 'name': s.name} for s in steps]

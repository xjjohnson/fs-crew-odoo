from odoo import api, fields, models
from odoo.exceptions import UserError


def _once(env, request_id, what, fn):
    if request_id:
        return env['fs_crew.request.once']._run_once(request_id, what, fn)
    return fn()


class FsCrewFoodBatchStep(models.Model):
    """A tick on one step of a batch (manufacturing order): which step, who, when."""
    _name = 'fs_crew.food.batch.step'
    _description = 'Batch step done'
    _inherit = ['fs_crew.food.by.who']
    _order = 'production_id, sequence, id'

    production_id = fields.Many2one('mrp.production', 'Batch', required=True, ondelete='cascade', index=True)
    step = fields.Char(required=True)
    sequence = fields.Integer(default=10)

    _step_unique = models.Constraint('UNIQUE(production_id, step)', 'This step is already ticked on this batch.')

    @api.model
    def food_batch_steps(self, production_id):
        """The ticked steps of one batch: [{step, sequence, doneBy, doneById, doneAt}]."""
        rows = self.search([('production_id', '=', int(production_id))])
        return [{'step': r.step, 'sequence': r.sequence, 'doneBy': r.user_id.name, 'doneById': r.user_id.id,
                 'doneAt': fields.Datetime.to_string(r.date)} for r in rows]

    @api.model
    def food_tick_step(self, production_id, step, done=True, sequence=10, request_id=None):
        """Ticks (or unticks with done=False) one step. Ticking twice keeps the first tick. Returns the batch's steps."""
        step = (step or '').strip()
        if not step:
            raise UserError(self.env._('Which step?'))
        production = self.env['mrp.production'].browse(int(production_id)).exists()
        if not production:
            raise UserError(self.env._('This batch was not found.'))

        def work():
            found = self.search([('production_id', '=', production.id), ('step', '=', step)])
            if done and not found:
                self.create({'production_id': production.id, 'step': step, 'sequence': sequence})
            elif not done and found:
                found.unlink()
            return self.food_batch_steps(production.id)
        return _once(self.env, request_id, 'food_tick_step', work)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    fs_crew_delivered_at = fields.Datetime('Delivered at', readonly=True, copy=False, tracking=True)
    fs_crew_delivered_by_id = fields.Many2one('res.users', 'Delivered by', readonly=True, copy=False)
    fs_crew_picked_up = fields.Boolean('Picked up by the customer', readonly=True, copy=False)
    fs_crew_feedback_ids = fields.One2many('fs_crew.food.order.feedback', 'sale_order_id', 'Feedback')

    def _fs_crew_food_finish_deliveries(self):
        """Completes every open delivery of these orders with the full ordered amounts, so the stock leaves the
        shelf in Odoo. Lots are the ones Odoo reserved; if Odoo needs a lot it could not pick, nothing is done and
        the reason is given."""
        for order in self:
            for picking in order.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel') and p.picking_type_code == 'outgoing'):
                if picking.state == 'draft':
                    picking.action_confirm()
                picking.action_assign()
                for move in picking.move_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
                    if move.quantity < move.product_uom_qty and move.product_id.tracking == 'none':
                        move.quantity = move.product_uom_qty
                    move.picked = True
                missing = picking.move_ids.filtered(lambda m: m.state not in ('done', 'cancel') and m.quantity < m.product_uom_qty)
                if missing:
                    raise UserError(self.env._('Odoo could not set aside everything for %(order)s (%(items)s). Check stock and batch numbers in Odoo.',
                                               order=order.name, items=', '.join(missing.mapped('product_id.display_name'))))
                res = picking.with_context(skip_backorder=True, picking_ids_not_to_backorder=picking.ids, skip_sms=True).button_validate()
                if isinstance(res, dict) and picking.state != 'done':
                    raise UserError(self.env._('Odoo needs more answers to finish the delivery of %s. Finish it in Odoo.', order.name))

    def food_mark_delivered(self, picked_up=False, request_id=None):
        """Marks one order delivered (or picked up): finishes its open deliveries in Odoo (stock leaves) and records
        who and when. Doing it twice keeps the first time. Returns {id, deliveredAt, deliveredBy, pickedUp}."""
        self.ensure_one()
        order = self

        def work():
            if not order.fs_crew_delivered_at:
                order._fs_crew_food_finish_deliveries()
                order.sudo().write({'fs_crew_delivered_at': fields.Datetime.now(), 'fs_crew_delivered_by_id': self.env.uid,
                                    'fs_crew_picked_up': bool(picked_up)})
            return order._fs_crew_food_delivered_row()
        return _once(self.env, request_id, 'food_mark_delivered', work)

    def _fs_crew_food_delivered_row(self):
        self.ensure_one()
        return {'id': self.id, 'deliveredAt': fields.Datetime.to_string(self.fs_crew_delivered_at) if self.fs_crew_delivered_at else False,
                'deliveredBy': self.fs_crew_delivered_by_id.name or False, 'pickedUp': self.fs_crew_picked_up}


class FsCrewFoodOrderFeedback(models.Model):
    """Stars and a comment on a sale order. One per order: a new save replaces the old one."""
    _name = 'fs_crew.food.order.feedback'
    _description = 'Order feedback'
    _inherit = ['fs_crew.food.by.who']
    _order = 'date desc'

    sale_order_id = fields.Many2one('sale.order', 'Order', required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one(related='sale_order_id.partner_id', store=True, string='Customer')
    stars = fields.Integer(required=True)
    comment = fields.Text()

    _order_unique = models.Constraint('UNIQUE(sale_order_id)', 'This order already has feedback.')

    @api.constrains('stars')
    def _check_stars(self):
        for r in self:
            if not 1 <= r.stars <= 5:
                raise UserError(self.env._('Stars go from 1 to 5.'))

    @api.model
    def food_save_feedback(self, sale_order_id, stars, comment='', request_id=None):
        """Saves the feedback of one order (replaces earlier feedback). Returns {id, stars, comment}."""
        def work():
            rec = self.search([('sale_order_id', '=', int(sale_order_id))], limit=1)
            vals = {'stars': int(stars), 'comment': comment or False, 'date': fields.Datetime.now()}
            if rec:
                rec.write(vals)
            else:
                rec = self.create(dict(vals, sale_order_id=int(sale_order_id)))
            return {'id': rec.id, 'stars': rec.stars, 'comment': rec.comment or ''}
        return _once(self.env, request_id, 'food_save_feedback', work)


class FsCrewFoodRecipeVersion(models.Model):
    """A change to a recipe (bill of materials): old one, new one, why, who and when."""
    _name = 'fs_crew.food.recipe.version'
    _description = 'Recipe change'
    _inherit = ['fs_crew.food.by.who']
    _order = 'date desc'

    product_tmpl_id = fields.Many2one('product.template', 'Product', index=True)
    old_bom_id = fields.Many2one('mrp.bom', 'Old recipe', ondelete='set null')
    new_bom_id = fields.Many2one('mrp.bom', 'New recipe', ondelete='set null')
    reason = fields.Text(required=True)
    summary = fields.Text('What changed')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('product_tmpl_id'):
                bom = self.env['mrp.bom'].browse(vals.get('new_bom_id') or vals.get('old_bom_id'))
                vals['product_tmpl_id'] = bom.product_tmpl_id.id
        return super().create(vals_list)

    @api.model
    def food_recipe_versions(self, product_tmpl_id):
        rows = self.search([('product_tmpl_id', '=', int(product_tmpl_id))])
        return [{'id': r.id, 'oldBomId': r.old_bom_id.id or False, 'newBomId': r.new_bom_id.id or False, 'reason': r.reason,
                 'summary': r.summary or '', 'by': r.user_id.name, 'at': fields.Datetime.to_string(r.date)} for r in rows]


class FsCrewFoodEventNote(models.Model):
    """A small keyed value on an event (a market day, an event list): newest wins."""
    _name = 'fs_crew.food.event.note'
    _description = 'Event note'
    _inherit = ['fs_crew.food.by.who']
    _order = 'date desc, id desc'

    event = fields.Char(required=True, index=True, help='Which event, for example market-2026-12-05.')
    key = fields.Char(required=True, index=True)
    value = fields.Text()

    @api.model
    def food_event_notes(self, event):
        """{key: value} for one event, newest value of each key."""
        out = {}
        for r in self.search([('event', '=', event)]):
            out.setdefault(r.key, r.value or '')
        return out

    @api.model
    def food_save_event_note(self, event, key, value, request_id=None):
        def work():
            self.create({'event': event, 'key': key, 'value': value})
            return self.food_event_notes(event)
        return _once(self.env, request_id, 'food_save_event_note', work)

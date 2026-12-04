from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

OPEN_BATCH = ('confirmed', 'progress', 'to_close')


class FsCrewFoodReports(models.AbstractModel):
    """Read-only calls that return ready numbers, so the app makes one call instead of many and adds nothing up.
    Amounts are Odoo's own (invoice lines, POS lines, product cost). Runs with the person's own Odoo rights."""
    _name = 'fs_crew.food.reports'
    _description = 'FS Crew food: summary numbers'

    def _day_bounds(self, day=None):
        day = fields.Date.to_date(day) if day else fields.Date.context_today(self)
        tz = pytz.timezone(self.env.context.get('tz') or self.env.user.tz or 'UTC')
        start = tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        return day, start, start + timedelta(days=1)

    def _dates(self, date_from, date_to):
        try:
            d1, d2 = fields.Date.to_date(date_from), fields.Date.to_date(date_to)
        except ValueError:
            d1 = d2 = None
        if not d1 or not d2 or d1 > d2:
            raise UserError(self.env._('Give a start and an end date, start first.'))
        return d1, d2

    def _has(self, model):
        return model in self.env and self.env[model].has_access('read')

    # ---- badges and today
    @api.model
    def food_badge_counts(self):
        """Small counts for the app's badges."""
        env = self.env
        out = {'batchesOpen': 0, 'toPack': 0, 'toDeliver': 0, 'unpaidInvoices': 0, 'toReceive': 0, 'kitchenCheckToday': False}
        if self._has('mrp.production'):
            out['batchesOpen'] = env['mrp.production'].search_count([('state', 'in', OPEN_BATCH)])
        if self._has('stock.picking'):
            out['toPack'] = env['stock.picking'].search_count([('picking_type_code', '=', 'outgoing'), ('state', 'in', ('confirmed', 'waiting', 'assigned'))])
            out['toReceive'] = env['stock.picking'].search_count([('picking_type_code', '=', 'incoming'), ('state', 'in', ('confirmed', 'waiting', 'assigned'))])
        if self._has('sale.order'):
            out['toDeliver'] = env['sale.order'].search_count([('state', '=', 'sale'), ('fs_crew_delivered_at', '=', False)])
        if self._has('account.move'):
            out['unpaidInvoices'] = env['account.move'].search_count([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
                                                                     ('payment_state', 'in', ('not_paid', 'partial'))])
        _day, start, end = self._day_bounds()
        out['kitchenCheckToday'] = bool(env['fs_crew.food.kitchen.check'].search_count([('date', '>=', start), ('date', '<', end)]))
        return out

    @api.model
    def food_today_summary(self, day=None):
        """What today looks like: batches to make, orders due, deliveries left, money still owed, the kitchen check."""
        env = self.env
        day, start, end = self._day_bounds(day)
        out = dict(self.food_badge_counts(), day=fields.Date.to_string(day))
        if self._has('mrp.production'):
            batches = env['mrp.production'].search([('state', 'in', OPEN_BATCH + ('draft',)), ('date_start', '<', end)], order='date_start', limit=50)
            out['batches'] = [{'id': b.id, 'name': b.name, 'product': b.product_id.display_name, 'qty': b.product_qty,
                               'unit': b.product_uom_id.name, 'state': b.state} for b in batches]
        if self._has('sale.order'):
            due = env['sale.order'].search([('state', '=', 'sale'), ('fs_crew_delivered_at', '=', False),
                                            '|', ('commitment_date', '=', False), ('commitment_date', '<', end)], order='commitment_date', limit=50)
            out['ordersDue'] = [{'id': o.id, 'name': o.name, 'customer': o.partner_id.display_name,
                                 'due': fields.Datetime.to_string(o.commitment_date) if o.commitment_date else False,
                                 'amountTotal': o.amount_total} for o in due]
            done = env['sale.order'].search_count([('fs_crew_delivered_at', '>=', start), ('fs_crew_delivered_at', '<', end)])
            out['deliveredToday'] = done
        if self._has('account.move'):
            unpaid = env['account.move'].search([('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
                                                 ('payment_state', 'in', ('not_paid', 'partial'))])
            out['owed'] = sum(unpaid.mapped('amount_residual_signed'))
        out['currency'] = env.company.currency_id.name
        return out

    # ---- shopping list
    @api.model
    def food_shopping_list(self, days=7):
        """What to buy for the batches planned in the next `days` days: needs against on hand and on the way,
        grouped by the product's first vendor. Amounts in each product's own unit."""
        env = self.env
        days = max(0, min(int(days or 0), 90))
        horizon = fields.Datetime.now() + timedelta(days=days)
        batches = env['mrp.production'].search([('state', 'in', ('draft',) + OPEN_BATCH), ('date_start', '<=', horizon)])
        need = {}
        for move in batches.move_raw_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
            left = move.product_qty - move.product_uom._compute_quantity(move.quantity, move.product_id.uom_id) if move.picked else move.product_qty
            if left > 0 and move.product_id.is_storable:
                need[move.product_id] = need.get(move.product_id, 0.0) + left
        groups = {}
        for product, qty in need.items():
            on_hand, incoming = product.qty_available, product.incoming_qty
            to_buy = qty - on_hand - incoming
            if to_buy <= 0:
                continue
            seller = product.seller_ids.filtered(lambda s: not s.product_id or s.product_id == product)[:1]
            key = seller.partner_id.id or 0
            g = groups.setdefault(key, {'supplierId': seller.partner_id.id or False,
                                        'supplier': seller.partner_id.display_name or self.env._('No vendor set'), 'items': []})
            g['items'].append({'productId': product.id, 'name': product.display_name, 'unit': product.uom_id.name,
                               'needed': qty, 'onHand': on_hand, 'incoming': incoming, 'toBuy': to_buy,
                               'minQty': seller.min_qty or 0.0})
        return {'days': days, 'batchCount': len(batches), 'suppliers': sorted(groups.values(), key=lambda g: (g['supplierId'] is False, g['supplier']))}

    # ---- recall trace
    @api.model
    def food_recall_trace(self, lot):
        """Follows one batch number both ways: which batches made it and which ingredient lots went in, which batches
        used it and what they made, and who it (and anything made from it) went to."""
        env = self.env
        Lot = env['stock.lot']
        rec = Lot.browse(lot) if isinstance(lot, int) else Lot.search([('name', '=', str(lot).strip())], limit=1)
        rec = rec.exists()
        if not rec:
            raise UserError(self.env._('This batch number was not found.'))
        ML = env['stock.move.line']
        done = [('state', '=', 'done')]

        def lot_row(lots):
            return [{'id': x.id, 'name': x.name, 'product': x.product_id.display_name} for x in lots]

        def batch_row(prods):
            return [{'id': p.id, 'name': p.name, 'product': p.product_id.display_name,
                     'date': fields.Datetime.to_string(p.date_finished or p.date_start)} for p in prods]

        made_in = ML.search(done + [('lot_id', '=', rec.id), ('move_id.production_id', '!=', False)]).mapped('move_id.production_id')
        ingredients = ML.search(done + [('move_id.raw_material_production_id', 'in', made_in.ids), ('lot_id', '!=', False)]).mapped('lot_id')
        used_in = ML.search(done + [('lot_id', '=', rec.id), ('move_id.raw_material_production_id', '!=', False)]).mapped('move_id.raw_material_production_id')
        made_from = ML.search(done + [('move_id.production_id', 'in', used_in.ids), ('lot_id', '!=', False)]).mapped('lot_id')
        sold = ML.search(done + [('lot_id', 'in', (rec | made_from).ids), ('location_dest_id.usage', '=', 'customer')])
        return {
            'lot': lot_row(rec)[0],
            'madeIn': batch_row(made_in),
            'ingredientLots': lot_row(ingredients),
            'usedIn': batch_row(used_in),
            'madeInto': lot_row(made_from),
            'soldTo': [{'lot': ml.lot_id.name, 'product': ml.product_id.display_name, 'qty': ml.quantity, 'unit': ml.product_uom_id.name,
                        'customerId': (ml.picking_id.partner_id or ml.move_id.partner_id).id or False,
                        'customer': (ml.picking_id.partner_id or ml.move_id.partner_id).display_name or '',
                        'order': ml.picking_id.origin or ml.picking_id.name or '', 'date': fields.Datetime.to_string(ml.date)} for ml in sold],
        }

    # ---- sales and margin
    def _sales_lines(self, d1, d2):
        """(product, qty, revenue) from posted customer invoices and credit notes, plus POS sales not invoiced."""
        env = self.env
        rows = []
        lines = env['account.move.line'].search([
            ('move_id.move_type', 'in', ('out_invoice', 'out_refund')), ('parent_state', '=', 'posted'),
            ('display_type', '=', 'product'), ('date', '>=', d1), ('date', '<=', d2)])
        for ln in lines:
            sign = -1 if ln.move_id.move_type == 'out_refund' else 1
            rows.append((ln.product_id, sign * ln.product_uom_id._compute_quantity(ln.quantity, ln.product_id.uom_id) if ln.product_id else 0.0,
                         -ln.balance, ln.date))
        if 'pos.order' in env and env['pos.order'].has_access('read'):
            _x, start, _y = self._day_bounds(d1)
            _x, _y, end = self._day_bounds(d2)
            for ln in env['pos.order.line'].search([('order_id.state', 'in', ('paid', 'done')), ('order_id.date_order', '>=', start),
                                                    ('order_id.date_order', '<', end)]):
                rate = ln.order_id.currency_rate or 1.0
                rows.append((ln.product_id, ln.qty, ln.price_subtotal / rate, fields.Datetime.context_timestamp(self, ln.order_id.date_order).date()))
        return rows

    @api.model
    def food_sales_report(self, date_from, date_to):
        """Sales between two dates (Odoo's amounts, before tax): total, by product and by day."""
        d1, d2 = self._dates(date_from, date_to)
        by_product, by_day, total = {}, {}, 0.0
        for product, qty, amount, day in self._sales_lines(d1, d2):
            total += amount
            p = by_product.setdefault(product.id or 0, {'productId': product.id or False, 'name': product.display_name or self.env._('Other'),
                                                        'qty': 0.0, 'amount': 0.0})
            p['qty'] += qty
            p['amount'] += amount
            key = fields.Date.to_string(day)
            by_day[key] = by_day.get(key, 0.0) + amount
        return {'from': fields.Date.to_string(d1), 'to': fields.Date.to_string(d2), 'currency': self.env.company.currency_id.name,
                'total': total, 'byProduct': sorted(by_product.values(), key=lambda r: -r['amount']),
                'byDay': [{'day': k, 'amount': v} for k, v in sorted(by_day.items())]}

    @api.model
    def food_margin_report(self, date_from, date_to):
        """Sales less cost, by product. Owner only. Cost is Odoo's product cost now (times the amount sold)."""
        if not self.env.user._fs_crew_food_sees_cost():
            raise AccessError(self.env._('Only the Owner can see margins.'))
        sales = self.food_sales_report(date_from, date_to)
        rows, total_cost = [], 0.0
        products = self.env['product.product'].browse([r['productId'] for r in sales['byProduct'] if r['productId']])
        cost_of = {p.id: p.sudo().standard_price for p in products}
        for r in sales['byProduct']:
            cost = r['qty'] * cost_of.get(r['productId'], 0.0)
            total_cost += cost
            rows.append(dict(r, cost=cost, margin=r['amount'] - cost,
                             marginPct=round((r['amount'] - cost) / r['amount'] * 100, 1) if r['amount'] else None))
        return {'from': sales['from'], 'to': sales['to'], 'currency': sales['currency'], 'sales': sales['total'], 'cost': total_cost,
                'margin': sales['total'] - total_cost, 'byProduct': rows}

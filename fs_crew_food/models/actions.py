import base64
import binascii

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

PHOTO_MODELS = ('product.template', 'product.product', 'res.partner', 'mrp.production', 'mrp.bom', 'stock.lot',
                'sale.order', 'purchase.order', 'account.move')


class FsCrewFoodActions(models.AbstractModel):
    """One call per job, each one all-or-nothing and safe to repeat (a request id is required). The app still picks
    what was received, the journal and the date; Odoo works out prices, taxes and amounts. Runs with the signed-in
    person's own Odoo rights."""
    _name = 'fs_crew.food.actions'
    _description = 'FS Crew food: one-call actions'

    def _once(self, request_id, what, fn):
        if not (request_id or '').strip():
            raise UserError(self.env._('A request id is needed, so a resend never does this twice.'))
        return self.env['fs_crew.request.once']._run_once(request_id, what, fn)

    # ---- shared steps
    def _journal(self, journal_id):
        journal = self.env['account.journal'].browse(int(journal_id)).exists()
        if not journal or journal.type not in ('cash', 'bank') or journal.company_id != self.env.company:
            raise UserError(self.env._('Choose a cash or bank journal of this company to pay from.'))
        return journal

    def _pay(self, moves, journal_id, date):
        """Registers payment of these posted moves in full from one journal (Odoo's own payment wizard)."""
        if not journal_id:
            return []
        journal = self._journal(journal_id)
        moves = moves.filtered(lambda m: m.state == 'posted' and m.payment_state not in ('paid', 'in_payment'))
        if not moves:
            return []
        wiz = self.env['account.payment.register'].with_context(active_model='account.move', active_ids=moves.ids).create({
            'journal_id': journal.id, 'payment_date': date or fields.Date.context_today(self)})
        wiz.action_create_payments()
        return moves.matched_payment_ids.ids if 'matched_payment_ids' in moves._fields else []

    def _validate(self, picking, backorder=True):
        ctx = {'skip_backorder': True, 'skip_sms': True}
        if not backorder:
            ctx['picking_ids_not_to_backorder'] = picking.ids
        res = picking.with_context(**ctx).button_validate()
        if picking.state != 'done':
            raise UserError(self.env._('Odoo needs more answers to finish %s. Finish it in Odoo.', picking.name))
        return res

    def _move_row(self, m):
        return {'id': m.id, 'name': m.name, 'state': m.state, 'amountTotal': m.amount_total, 'paymentState': m.payment_state}

    # ---- receive and bill
    @api.model
    def food_receive_and_bill(self, purchase_order_id, lines, journal_id=None, date=None, request_id=None):
        """Receives a delivery for a purchase order and bills it in one go: `lines` is
        [{product_id, qty, lot (batch number, optional), use_by (date, optional)}]. Anything not received waits
        as a backorder. Then makes the vendor bill from what was received, posts it, and pays it from `journal_id`
        if given. Returns {pickingIds, bill: {...}, paymentIds}."""
        def work():
            po = self.env['purchase.order'].browse(int(purchase_order_id)).exists()
            if not po:
                raise UserError(self.env._('This purchase order was not found.'))
            if po.state in ('draft', 'sent'):
                po.button_confirm()
            pickings = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel') and p.picking_type_code == 'incoming')
            if not pickings:
                raise UserError(self.env._('There is nothing left to receive on %s.', po.name))
            want = {}
            for ln in lines or []:
                if float(ln.get('qty') or 0) > 0:
                    want.setdefault(int(ln['product_id']), []).append(ln)
            if not want:
                raise UserError(self.env._('Say how much arrived.'))
            done = self.env['stock.picking']
            for picking in pickings:
                if picking.state == 'draft':
                    picking.action_confirm()
                used = False
                for move in picking.move_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
                    got = want.pop(move.product_id.id, None)
                    move.move_line_ids.unlink()
                    if not got:
                        continue
                    used = True
                    for ln in got:
                        vals = {'move_id': move.id, 'picking_id': picking.id, 'product_id': move.product_id.id,
                                'product_uom_id': move.product_uom.id, 'quantity': float(ln['qty']),
                                'location_id': move.location_id.id, 'location_dest_id': move.location_dest_id.id}
                        if ln.get('lot'):
                            vals['lot_name'] = str(ln['lot']).strip()
                        if ln.get('use_by') and 'expiration_date' in self.env['stock.move.line']._fields:
                            vals['expiration_date'] = fields.Datetime.to_datetime(ln['use_by'])
                        elif move.product_id.tracking != 'none':
                            if not ln.get('lot'):
                                raise UserError(self.env._('%s needs a batch number.', move.product_id.display_name))
                        self.env['stock.move.line'].create(vals)
                    move.picked = True
                if used:
                    self._validate(picking, backorder=True)
                    done |= picking
            if want:
                names = self.env['product.product'].browse(list(want)).mapped('display_name')
                raise UserError(self.env._('These are not on %(po)s: %(names)s', po=po.name, names=', '.join(names)))
            po.invalidate_recordset()
            action = po.action_create_invoice()
            bill = self.env['account.move'].browse(action.get('res_id')) if action.get('res_id') else \
                po.invoice_ids.filtered(lambda m: m.state == 'draft')[:1]
            if not bill:
                raise UserError(self.env._('Odoo made no bill: nothing received is waiting to be billed.'))
            bill.invoice_date = date or fields.Date.context_today(self)
            bill.action_post()
            payments = self._pay(bill, journal_id, date)
            return {'pickingIds': done.ids, 'bill': self._move_row(bill), 'paymentIds': payments}
        return self._once(request_id, 'food_receive_and_bill', work)

    # ---- deliver and pay
    @api.model
    def food_deliver_and_pay(self, sale_order_id, journal_id=None, date=None, picked_up=False, request_id=None):
        """Finishes the order's delivery (stock leaves), marks it delivered, makes and posts the invoice (Odoo's
        prices and taxes) and pays it from `journal_id` if given. Returns {delivered, invoice: {...}, paymentIds}."""
        def work():
            so = self.env['sale.order'].browse(int(sale_order_id)).exists()
            if not so:
                raise UserError(self.env._('This order was not found.'))
            if so.state in ('draft', 'sent'):
                so.action_confirm()
            delivered = so.food_mark_delivered(picked_up=picked_up)
            invoices = so.invoice_ids.filtered(lambda m: m.state != 'cancel' and m.move_type == 'out_invoice')
            new = so._create_invoices() if any(line.qty_to_invoice for line in so.order_line) else self.env['account.move']
            for inv in new:
                inv.invoice_date = date or fields.Date.context_today(self)
                inv.action_post()
            invoices = (invoices | new).filtered(lambda m: m.state != 'cancel')
            draft = invoices.filtered(lambda m: m.state == 'draft')
            if draft:
                draft.action_post()
            payments = self._pay(invoices, journal_id, date)
            inv = (new or invoices)[:1]
            return {'delivered': delivered, 'invoice': self._move_row(inv) if inv else False, 'paymentIds': payments}
        return self._once(request_id, 'food_deliver_and_pay', work)

    # ---- count, move, photo
    @api.model
    def food_apply_count(self, quant_id, counted, request_id=None):
        """Sets the counted amount on one stock line and applies it. Returns {id, quantity}."""
        def work():
            quant = self.env['stock.quant'].browse(int(quant_id)).exists()
            if not quant:
                raise UserError(self.env._('This stock line was not found.'))
            quant.with_context(inventory_mode=True).write({'inventory_quantity': float(counted)})
            res = quant.with_context(inventory_mode=True).action_apply_inventory()
            if isinstance(res, dict) and res.get('res_model') == 'stock.inventory.conflict':
                raise UserError(self.env._('Someone moved this stock since the count started. Count it again.'))
            quant.invalidate_recordset()
            return {'id': quant.id, 'quantity': quant.quantity}
        return self._once(request_id, 'food_apply_count', work)

    @api.model
    def food_move_stock(self, product_id, qty, from_location_id, to_location_id, lot_id=None, request_id=None):
        """Moves stock between two places as one finished internal transfer. Returns {pickingId}."""
        def work():
            product = self.env['product.product'].browse(int(product_id)).exists()
            src = self.env['stock.location'].browse(int(from_location_id)).exists()
            dst = self.env['stock.location'].browse(int(to_location_id)).exists()
            if not (product and src and dst) or src == dst or float(qty) <= 0:
                raise UserError(self.env._('Choose a product, an amount and two different places.'))
            ptype = src.warehouse_id.int_type_id or self.env['stock.picking.type'].with_context(active_test=False).search(
                [('code', '=', 'internal'), ('company_id', '=', self.env.company.id)], limit=1)
            if not ptype:
                raise UserError(self.env._('This Odoo has no internal transfer type.'))
            picking = self.env['stock.picking'].create({
                'picking_type_id': ptype.id, 'location_id': src.id, 'location_dest_id': dst.id,
                'move_ids': [(0, 0, {'product_id': product.id, 'product_uom_qty': float(qty), 'product_uom': product.uom_id.id,
                                     'location_id': src.id, 'location_dest_id': dst.id})]})
            picking.action_confirm()
            move = picking.move_ids
            move.move_line_ids.unlink()
            vals = {'move_id': move.id, 'picking_id': picking.id, 'product_id': product.id, 'quantity': float(qty),
                    'product_uom_id': product.uom_id.id, 'location_id': src.id, 'location_dest_id': dst.id}
            if lot_id:
                vals['lot_id'] = int(lot_id)
            elif product.tracking != 'none':
                raise UserError(self.env._('Say which batch number to move.'))
            self.env['stock.move.line'].create(vals)
            move.picked = True
            self._validate(picking, backorder=False)
            return {'pickingId': picking.id}
        return self._once(request_id, 'food_move_stock', work)

    @api.model
    def food_set_photo(self, model, record_id, name, data, request_id=None):
        """Saves a photo (base64) on a record: as its main picture where it has one (products, contacts), else as
        an attachment. Needs the right to change that record. Returns {model, id, attachmentId}."""
        if model not in PHOTO_MODELS and not str(model).startswith('fs_crew.food.'):
            raise AccessError(self.env._('Photos cannot be saved on this kind of record.'))

        def work():
            if model not in self.env:
                raise UserError(self.env._('Photos cannot be saved on this kind of record.'))
            rec = self.env[model].browse(int(record_id)).exists()
            if not rec:
                raise UserError(self.env._('This record was not found.'))
            rec.check_access('write')
            try:
                base64.b64decode(data or '', validate=True)
            except (binascii.Error, ValueError):
                raise UserError(self.env._('The photo could not be read.'))
            if 'image_1920' in rec._fields:
                rec.image_1920 = data
                return {'model': model, 'id': rec.id, 'attachmentId': False}
            att = self.env['ir.attachment'].create({'name': name or 'photo.jpg', 'datas': data, 'res_model': model, 'res_id': rec.id})
            return {'model': model, 'id': rec.id, 'attachmentId': att.id}
        return self._once(request_id, 'food_set_photo', work)

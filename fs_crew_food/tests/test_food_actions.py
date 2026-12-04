from odoo import fields
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestFoodActions(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        company = env.company
        mk = lambda login, *xmls: env['res.users'].create({
            'name': login, 'login': login, 'company_id': company.id, 'company_ids': [(6, 0, company.ids)],
            'group_ids': [(6, 0, [env.ref(x).id for x in xmls])]})
        cls.owner = mk('aowner@example.com', 'fs_crew.group_owner', 'account.group_account_manager')
        cls.buyer = mk('buyer@example.com', 'fs_crew_food.group_food_inventory', 'account.group_account_invoice')
        cls.seller = mk('aseller@example.com', 'fs_crew_food.group_food_sales')
        cls.cook = mk('acook@example.com', 'fs_crew_food.group_food_production')
        cls.vendor = env['res.partner'].create({'name': 'Fruit farm'})
        cls.customer = env['res.partner'].create({'name': 'Cafe'})
        cls.peaches = env['product.product'].create({'name': 'Peaches', 'is_storable': True, 'standard_price': 2.0,
                                                     'purchase_method': 'receive', 'seller_ids': [(0, 0, {'partner_id': cls.vendor.id, 'price': 2.0})]})
        cls.sugar = env['product.product'].create({'name': 'Sugar', 'is_storable': True, 'tracking': 'lot', 'standard_price': 1.0, 'purchase_method': 'receive'})
        cls.jam = env['product.product'].create({'name': 'Jam jar', 'is_storable': True, 'list_price': 8.0, 'standard_price': 3.0,
                                                 'invoice_policy': 'delivery', 'taxes_id': [(6, 0, [])]})
        cls.wh = env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
        cls.stock = cls.wh.lot_stock_id
        cls.cash = cls.company_data['default_journal_cash']

    def _po(self, *lines):
        po = self.env['purchase.order'].create({'partner_id': self.vendor.id, 'order_line': [
            (0, 0, {'product_id': p.id, 'product_qty': q, 'price_unit': 2.0}) for p, q in lines]})
        po.button_confirm()
        return po

    def test_receive_and_bill_and_pay_once(self):
        po = self._po((self.peaches, 10), (self.sugar, 5))
        A = self.env['fs_crew.food.actions'].with_user(self.buyer)
        lines = [{'product_id': self.peaches.id, 'qty': 6}, {'product_id': self.sugar.id, 'qty': 5, 'lot': 'S-1'}]
        out = A.food_receive_and_bill(po.id, lines, journal_id=self.cash.id, date='2026-12-01', request_id='rb-1')
        again = A.food_receive_and_bill(po.id, lines, journal_id=self.cash.id, date='2026-12-01', request_id='rb-1')
        self.assertEqual(out, again)
        bill = self.env['account.move'].browse(out['bill']['id'])
        self.assertEqual(bill.state, 'posted')
        self.assertEqual(len(po.invoice_ids), 1)
        self.assertIn(bill.payment_state, ('paid', 'in_payment'))
        self.assertEqual(bill.invoice_line_ids.filtered(lambda l: l.product_id == self.peaches).quantity, 6)
        self.assertEqual(self.peaches.with_context(location=self.stock.id).qty_available, 6)
        self.assertTrue(self.env['stock.lot'].search([('name', '=', 'S-1'), ('product_id', '=', self.sugar.id)]))
        # the 4 peaches still to come wait as a backorder
        self.assertEqual(sum(po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')).move_ids.mapped('product_uom_qty')), 4)
        with self.assertRaises(UserError):
            A.food_receive_and_bill(po.id, lines)  # no request id

    def test_receive_needs_lot_for_tracked(self):
        po = self._po((self.sugar, 5))
        with self.assertRaises(UserError):
            self.env['fs_crew.food.actions'].with_user(self.buyer).food_receive_and_bill(po.id, [{'product_id': self.sugar.id, 'qty': 5}], request_id='rb-2')

    def test_deliver_and_pay(self):
        self.env['stock.quant']._update_available_quantity(self.jam, self.stock, 10)
        so = self.env['sale.order'].sudo().create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': self.jam.id, 'product_uom_qty': 3})]})
        so.action_confirm()
        A = self.env['fs_crew.food.actions'].with_user(self.owner)
        out = A.food_deliver_and_pay(so.id, journal_id=self.cash.id, request_id='dp-1')
        self.assertTrue(out['delivered']['deliveredAt'])
        inv = self.env['account.move'].browse(out['invoice']['id'])
        self.assertEqual(inv.state, 'posted')
        self.assertEqual(inv.amount_total, 24.0)  # Odoo's price, no tax on this product
        self.assertIn(inv.payment_state, ('paid', 'in_payment'))
        self.assertEqual(A.food_deliver_and_pay(so.id, journal_id=self.cash.id, request_id='dp-1'), out)
        self.assertEqual(len(so.invoice_ids), 1)

    def test_count_move_and_photo(self):
        self.env['stock.quant']._update_available_quantity(self.jam, self.stock, 10)
        quant = self.env['stock.quant'].search([('product_id', '=', self.jam.id), ('location_id', '=', self.stock.id)])
        A = self.env['fs_crew.food.actions'].with_user(self.owner)
        self.assertEqual(A.food_apply_count(quant.id, 7, request_id='c-1')['quantity'], 7)
        self.assertEqual(A.food_apply_count(quant.id, 3, request_id='c-1')['quantity'], 7)  # repeat does nothing
        shelf = self.env['stock.location'].create({'name': 'Shelf', 'location_id': self.stock.id})
        A.food_move_stock(self.jam.id, 2, self.stock.id, shelf.id, request_id='m-1')
        self.assertEqual(self.jam.with_context(location=shelf.id).qty_available, 2)
        px = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
        A.food_set_photo('product.template', self.jam.product_tmpl_id.id, 'jam.png', px, request_id='ph-1')
        self.assertTrue(self.jam.product_tmpl_id.image_1920)
        out = A.food_set_photo('mrp.production', self.env['mrp.production'].create({'product_id': self.jam.id, 'product_qty': 1}).id, 'b.png', px, request_id='ph-2')
        self.assertTrue(out['attachmentId'])
        with self.assertRaises(AccessError):
            A.food_set_photo('res.users', self.owner.id, 'x.png', px, request_id='ph-3')
        with self.assertRaises(UserError):
            A.food_set_photo('product.template', self.jam.product_tmpl_id.id, 'x.png', 'not base64!', request_id='ph-4')

    def test_reports(self):
        self.env['stock.quant']._update_available_quantity(self.jam, self.stock, 10)
        so = self.env['sale.order'].sudo().create({'partner_id': self.customer.id, 'order_line': [(0, 0, {'product_id': self.jam.id, 'product_uom_qty': 2})]})
        so.action_confirm()
        self.env['fs_crew.food.actions'].with_user(self.owner).food_deliver_and_pay(so.id, request_id='dp-2')
        today = fields.Date.to_string(fields.Date.context_today(self.env['res.users']))
        R = self.env['fs_crew.food.reports']
        sales = R.with_user(self.owner).food_sales_report(today, today)
        row = next(r for r in sales['byProduct'] if r['productId'] == self.jam.id)
        self.assertEqual((row['qty'], row['amount']), (2, 16.0))
        margin = R.with_user(self.owner).food_margin_report(today, today)
        mrow = next(r for r in margin['byProduct'] if r['productId'] == self.jam.id)
        self.assertEqual((mrow['cost'], mrow['margin']), (6.0, 10.0))
        with self.assertRaises(AccessError):
            R.with_user(self.seller).food_margin_report(today, today)
        with self.assertRaises(UserError):
            R.food_sales_report('2026-12-05', '2026-12-01')
        badges = R.with_user(self.owner).food_badge_counts()
        self.assertIn('toDeliver', badges)
        self.assertGreaterEqual(R.with_user(self.owner).food_today_summary()['deliveredToday'], 1)

    def test_shopping_list_and_recall(self):
        bom = self.env['mrp.bom'].create({'product_tmpl_id': self.jam.product_tmpl_id.id, 'product_qty': 1, 'bom_line_ids': [
            (0, 0, {'product_id': self.peaches.id, 'product_qty': 2}), (0, 0, {'product_id': self.sugar.id, 'product_qty': 1})]})
        self.env['stock.quant']._update_available_quantity(self.peaches, self.stock, 5)
        batch = self.env['mrp.production'].create({'product_id': self.jam.id, 'bom_id': bom.id, 'product_qty': 4})
        batch.action_confirm()
        shop = self.env['fs_crew.food.reports'].with_user(self.cook).food_shopping_list(7)
        farm = next(g for g in shop['suppliers'] if g['supplierId'] == self.vendor.id)
        self.assertEqual(farm['items'][0]['toBuy'], 3)  # 8 needed, 5 on hand
        self.assertTrue(any(i['productId'] == self.sugar.id for g in shop['suppliers'] for i in g['items']))
        # make the batch with sugar lot S-9 into jam lot J-1, sell some, then trace both ways
        lot_s = self.env['stock.lot'].create({'name': 'S-9', 'product_id': self.sugar.id})
        self.env['stock.quant']._update_available_quantity(self.sugar, self.stock, 10, lot_id=lot_s)
        self.env['stock.quant']._update_available_quantity(self.peaches, self.stock, 10)
        self.jam.tracking = 'lot'
        lot_j = self.env['stock.lot'].create({'name': 'J-1', 'product_id': self.jam.id})
        batch.action_assign()
        batch.lot_producing_ids = [(6, 0, lot_j.ids)]
        batch.qty_producing = 4
        batch.move_raw_ids.picked = True
        batch.button_mark_done()
        self.assertEqual(batch.state, 'done')
        R = self.env['fs_crew.food.reports'].with_user(self.owner)
        up = R.food_recall_trace('J-1')
        self.assertEqual([b['id'] for b in up['madeIn']], [batch.id])
        self.assertIn('S-9', [x['name'] for x in up['ingredientLots']])
        down = R.food_recall_trace('S-9')
        self.assertEqual([b['id'] for b in down['usedIn']], [batch.id])
        self.assertIn('J-1', [x['name'] for x in down['madeInto']])
        with self.assertRaises(UserError):
            R.food_recall_trace('nope')

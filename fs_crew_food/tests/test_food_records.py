from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestFoodRecords(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        mk = lambda login, *xmls: env['res.users'].create({'name': login, 'login': login,
                                                            'group_ids': [(6, 0, [env.ref(x).id for x in xmls])]})
        cls.owner = mk('fowner@example.com', 'fs_crew.group_owner')
        cls.cook = mk('cook@example.com', 'fs_crew_food.group_food_production')
        cls.seller = mk('seller@example.com', 'fs_crew_food.group_food_sales')
        cls.driver = mk('driver@example.com', 'fs_crew_food.group_food_shipping')
        cls.jam = env['product.product'].create({'name': 'Peach jam', 'is_storable': True, 'list_price': 8.0, 'standard_price': 3.0})
        cls.stock = env.ref('stock.warehouse0').lot_stock_id
        env['stock.quant']._update_available_quantity(cls.jam, cls.stock, 20)
        cls.partner = env['res.partner'].create({'name': 'Market customer'})
        cls.bom = env['mrp.bom'].create({'product_tmpl_id': cls.jam.product_tmpl_id.id, 'product_qty': 1})
        cls.batch = env['mrp.production'].create({'product_id': cls.jam.id, 'bom_id': cls.bom.id, 'product_qty': 12})

    def _order(self, qty=2):
        so = self.env['sale.order'].create({'partner_id': self.partner.id, 'order_line': [(0, 0, {'product_id': self.jam.id, 'product_uom_qty': qty})]})
        so.action_confirm()
        return so

    def test_roles_and_access(self):
        roles = self.env['res.groups'].with_user(self.owner).fs_crew_roles()
        self.assertIn('food_production', [r['key'] for r in roles])
        U = self.env['res.users'].with_user(self.owner)
        self.assertEqual(U.fs_crew_set_roles(self.seller.id, ['food_sales', 'food_shipping']), ['food_sales', 'food_shipping'])
        acc = self.env['res.users'].with_user(self.cook).fs_crew_my_access()
        self.assertEqual(acc['roles'], ['food_production'])
        self.assertFalse(acc['can']['seeCost'])
        self.assertTrue(acc['can']['production'])
        self.assertFalse(acc['can']['selling'])
        self.assertTrue(self.env['res.users'].with_user(self.owner).fs_crew_my_access()['can']['seeCost'])
        # the role links give the Odoo rights the job needs
        self.assertTrue(self.cook.has_group('mrp.group_mrp_user'))
        st = self.env['fs_crew.status'].with_user(self.cook).get_status()
        self.assertIn('food_roles', st['features'])
        self.assertIn('access', st['features'])

    def test_cost_hidden_on_product_screen(self):
        arch = self.env['product.template'].with_user(self.cook).get_view(self.env.ref('product.product_template_form_view').id)['arch']
        self.assertNotIn('standard_price_uom', arch)
        arch = self.env['product.template'].with_user(self.owner).get_view(self.env.ref('product.product_template_form_view').id)['arch']
        self.assertIn('standard_price_uom', arch)

    def test_batch_steps(self):
        S = self.env['fs_crew.food.batch.step'].with_user(self.cook)
        S.food_tick_step(self.batch.id, 'Cook', request_id='t-1')
        out = S.food_tick_step(self.batch.id, 'Cook', request_id='t-2')
        self.assertEqual([r['step'] for r in out], ['Cook'])
        self.assertEqual(out[0]['doneBy'], self.cook.name)
        self.assertEqual(S.food_tick_step(self.batch.id, 'Cook', done=False), [])
        with self.assertRaises(AccessError):
            self.env['fs_crew.food.batch.step'].with_user(self.seller).food_tick_step(self.batch.id, 'Label')

    def test_mark_delivered_finishes_delivery(self):
        so = self._order(3)
        before = self.jam.with_context(location=self.stock.id).qty_available
        row = so.with_user(self.driver).food_mark_delivered(request_id='d-1')
        self.assertTrue(row['deliveredAt'])
        self.assertEqual(row['deliveredBy'], self.driver.name)
        self.assertEqual(so.picking_ids.mapped('state'), ['done'])
        self.assertEqual(self.jam.with_context(location=self.stock.id).qty_available, before - 3)
        again = so.with_user(self.driver).food_mark_delivered(picked_up=True)
        self.assertEqual(again['deliveredAt'], row['deliveredAt'])
        self.assertFalse(again['pickedUp'])

    def test_feedback_recipe_and_event_notes(self):
        so = self._order()
        F = self.env['fs_crew.food.order.feedback'].with_user(self.seller)
        F.food_save_feedback(so.id, 4, 'Good', request_id='f-1')
        out = F.food_save_feedback(so.id, 5, 'Great')
        self.assertEqual(out['stars'], 5)
        self.assertEqual(len(so.fs_crew_feedback_ids), 1)
        with self.assertRaises(UserError):
            F.food_save_feedback(so.id, 6)
        V = self.env['fs_crew.food.recipe.version'].with_user(self.cook)
        once = self.env['fs_crew.request.once'].with_user(self.cook)
        a = once.fs_crew_create_once('rv-1', 'fs_crew.food.recipe.version', {'new_bom_id': self.bom.id, 'reason': 'Less sugar', 'user_id': self.owner.id})
        once.fs_crew_create_once('rv-1', 'fs_crew.food.recipe.version', {'new_bom_id': self.bom.id, 'reason': 'Less sugar'})
        rows = V.food_recipe_versions(self.jam.product_tmpl_id.id)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['by'], self.cook.name)  # a helper cannot say it was someone else
        self.assertEqual(V.browse(a['id']).product_tmpl_id, self.jam.product_tmpl_id)
        E = self.env['fs_crew.food.event.note'].with_user(self.seller)
        E.food_save_event_note('market-1', 'stall', 'A4')
        self.assertEqual(E.food_save_event_note('market-1', 'stall', 'B2'), {'stall': 'B2'})

    def test_kitchen_logs_and_alerts(self):
        once = self.env['fs_crew.request.once'].with_user(self.cook)
        Check = self.env['fs_crew.food.kitchen.check']
        a = Check.browse(once.fs_crew_create_once('k-1', 'fs_crew.food.kitchen.check', {'fridge_temp': 45, 'freezer_temp': -2, 'surfaces_clean': True})['id'])
        self.assertTrue(a.out_of_range)
        self.assertFalse(a.activity_ids)  # alerts are off until the Owner switches them on
        self.env['fs_crew.app.setting'].with_user(self.owner).fs_crew_save_setting('food.temperature_alerts', 'on')
        b = Check.browse(once.fs_crew_create_once('k-2', 'fs_crew.food.kitchen.check', {'fridge_temp': 45})['id'])
        self.assertIn(self.owner, b.activity_ids.mapped('user_id'))
        c = Check.browse(once.fs_crew_create_once('k-3', 'fs_crew.food.kitchen.check', {'fridge_temp': 38})['id'])
        self.assertFalse(c.out_of_range)
        with self.assertRaises(AccessError):
            a.with_user(self.cook).write({'fridge_temp': 40})
        once.fs_crew_create_once('k-4', 'fs_crew.food.tasting', {'product_id': self.jam.id, 'score': 4})
        once.fs_crew_create_once('k-5', 'fs_crew.food.shelf.check', {'product_id': self.jam.id, 'result': 'off'})
        once.fs_crew_create_once('k-6', 'fs_crew.food.test.batch', {'bom_id': self.bom.id, 'result': 'adjust'})
        with self.assertRaises(UserError):
            once.fs_crew_create_once('k-7', 'fs_crew.food.tasting', {'score': 9})

    def test_checklist_template(self):
        T = self.env['fs_crew.food.checklist.step']
        self.assertEqual(T.with_user(self.cook).food_checklist_template(), [])
        T.create([{'name': 'Wash jars', 'sequence': 1}, {'name': 'Cook', 'sequence': 2},
                  {'name': 'Pit peaches', 'sequence': 3, 'product_tmpl_ids': [(6, 0, self.jam.product_tmpl_id.ids)]}])
        self.assertEqual([s['name'] for s in T.with_user(self.cook).food_checklist_template()], ['Wash jars', 'Cook'])
        self.assertEqual(len(T.food_checklist_template(self.jam.product_tmpl_id.id)), 3)

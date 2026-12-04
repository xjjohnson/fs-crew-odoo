from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestPlans(TransactionCase):

    def setUp(self):
        super().setUp()
        group = lambda xid: [(6, 0, [self.env.ref(xid).id])]
        self.owner = self.env['res.users'].create({'name': 'O', 'login': 'plan-o@example.com', 'group_ids': group('fs_crew.group_owner')})
        self.tech = self.env['res.users'].create({'name': 'T', 'login': 'plan-t@example.com', 'group_ids': group('fs_crew.group_tech')})
        self.Plan = self.env['fs_crew.maintenance.plan']

    def test_a_plan_is_a_product_with_a_recurring_template(self):
        row = self.Plan.with_user(self.owner).fs_crew_save_plan(
            {'name': 'Tune-up', 'description': 'One visit a year', 'priceCents': 12950, 'everyMonths': 12, 'daysAhead': 20,
             'perks': ['x'], 'types': ['y']}, request_id='p-1')
        again = self.Plan.with_user(self.owner).fs_crew_save_plan({'name': 'Tune-up'}, request_id='p-1')
        self.assertEqual(row, again)
        self.assertEqual((row['priceCents'], row['everyMonths'], row['visitsPerYear'], row['daysAhead']), (12950, 12, 1, 20))
        product = self.env['product.template'].browse(row['id'])
        self.assertEqual(product.field_service_tracking, 'recurring')
        self.assertEqual(product.list_price, 129.5)
        self.assertEqual(product.description_sale, 'One visit a year')
        self.assertTrue(product.fsm_recurring_template_id.fsm_frequency_set_id)

    def test_list_and_edit(self):
        a = self.Plan.with_user(self.owner).fs_crew_save_plan({'name': 'Gold', 'everyMonths': 6})
        self.assertEqual(a['visitsPerYear'], 2)
        self.assertIn(a['id'], [r['id'] for r in self.Plan.with_user(self.tech).fs_crew_plans()])
        b = self.Plan.with_user(self.owner).fs_crew_save_plan({'id': a['id'], 'everyMonths': 3, 'active': False})
        self.assertEqual((b['everyMonths'], b['active']), (3, False))
        self.assertNotIn(a['id'], [r['id'] for r in self.Plan.fs_crew_plans()])

    def test_checks(self):
        P = self.Plan.with_user(self.owner)
        with self.assertRaises(UserError):
            P.fs_crew_save_plan({'name': 'x', 'company_id': 2})
        with self.assertRaises(UserError):
            P.fs_crew_save_plan({'name': 'x', 'everyMonths': 0})
        with self.assertRaises(UserError):
            P.fs_crew_save_plan({'name': 'x', 'priceCents': -1})
        with self.assertRaises(UserError):
            P.fs_crew_save_plan({'priceCents': 1})
        with self.assertRaises(UserError):
            P.fs_crew_save_plan({'id': self.env['product.template'].create({'name': 'Not a plan'}).id, 'name': 'y'})
        with self.assertRaises(AccessError):
            self.Plan.with_user(self.tech).fs_crew_save_plan({'name': 'x'})

    def test_status_lists_plans(self):
        feats = self.env['fs_crew.status'].with_user(self.tech).get_status()['features']
        self.assertIn('maintenance_plans', feats)
        self.assertIn('save_plans', feats)

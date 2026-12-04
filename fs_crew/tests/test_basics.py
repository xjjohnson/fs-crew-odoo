from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestBasics(TransactionCase):

    def test_status_is_open_to_any_user_and_lists_features(self):
        user = self.env['res.users'].create({'name': 'Plain', 'login': 'plain@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        st = self.env['fs_crew.status'].with_user(user).get_status()
        self.assertEqual(st['addon'], 'fs_crew')
        self.assertRegex(st['version'], r'^\d+\.\d+\.\d+$')
        self.assertIn('roles', st['features'])
        self.assertEqual(st['compatible'], 1)

    def test_business_fields(self):
        c = self.env.company
        c.write({'fs_crew_cashtag': '$johnsons', 'fs_crew_customer_types': 'Homeowner\n\nCommercial ', 'fs_crew_use_odoo_logo': True})
        b = self.env['res.company'].fs_crew_business()
        self.assertEqual(b['cashtag'], '$johnsons')
        self.assertEqual(b['customerTypes'], ['Homeowner', 'Commercial'])
        self.assertTrue(b['useOdooLogo'])
        self.assertEqual(b['venmo'], '')
        with self.assertRaises(ValidationError):
            c.fs_crew_review_url = 'not a link'
        with self.assertRaises(ValidationError):
            c.fs_crew_venmo = 'two words'

    def test_role_groups(self):
        owner = self.env.ref('fs_crew.group_owner')
        self.assertIn(self.env.ref('fs_crew.group_dispatch'), owner.all_implied_ids)
        for r in ('tech', 'dispatch', 'office', 'sales', 'warehouse', 'owner'):
            g = self.env.ref('fs_crew.group_' + r)
            self.assertIn(self.env.ref('base.group_user'), g.all_implied_ids)
        # tech must not include dispatcher
        self.assertNotIn(self.env.ref('fs_crew.group_dispatch'), self.env.ref('fs_crew.group_tech').all_implied_ids)

    def test_link_groups_adds_only_and_touches_no_user(self):
        users_before = self.env['res.users'].search_count([])
        grp_before = self.env['res.groups'].search([]).mapped(lambda g: (g.id, len(g.user_ids)))
        res = self.env['fs_crew.role.links'].link_groups()
        self.assertIsInstance(res['linked'], list)
        self.assertEqual(self.env['res.users'].search_count([]), users_before)
        again = self.env['fs_crew.role.links'].link_groups()
        self.assertEqual(again['linked'], [])  # second run adds nothing
        self.assertEqual(self.env['res.groups'].search([]).mapped(lambda g: (g.id, len(g.user_ids))), grp_before)

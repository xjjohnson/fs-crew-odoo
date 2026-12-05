from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestBasics(TransactionCase):

    def test_status_is_open_to_any_user_and_lists_features(self):
        user = self.env['res.users'].create({'name': 'Plain', 'login': 'plain@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        st = self.env['fs_crew.status'].with_user(user).get_status()
        self.assertEqual(st['addon'], 'fs_crew')
        self.assertRegex(st['version'], r'^\d+\.\d+\.\d+$')
        self.assertLessEqual({'access', 'food_settings', 'push', 'request_ids', 'roles', 'status', 'updater'}, set(st['features']))
        self.assertEqual(st['compatible'], 1)

    def test_role_groups(self):
        owner = self.env.ref('fs_crew.group_owner')
        self.assertIn(self.env.ref('fs_crew.group_dispatch'), owner.all_implied_ids)
        for r in ('tech', 'dispatch', 'office', 'sales', 'warehouse', 'owner'):
            g = self.env.ref('fs_crew.group_' + r)
            self.assertIn(self.env.ref('base.group_user'), g.all_implied_ids)
        self.assertNotIn(self.env.ref('fs_crew.group_dispatch'), self.env.ref('fs_crew.group_tech').all_implied_ids)

    def test_link_groups_adds_only_and_touches_no_user(self):
        links = self.env['fs_crew.role.links']
        users_before = self.env['res.users'].search_count([])
        out = links.link_groups()
        self.assertIn('linked', out)
        self.assertEqual(self.env['res.users'].search_count([]), users_before)

    def test_my_access(self):
        mk = lambda xml, login: self.env['res.users'].create({'name': login, 'login': login, 'group_ids': [(6, 0, [self.env.ref(xml).id])]})
        owner, tech = mk('fs_crew.group_owner', 'o@example.com'), mk('fs_crew.group_tech', 't@example.com')
        a = self.env['res.users'].with_user(owner).fs_crew_my_access()
        self.assertTrue(a['isOwner'])
        self.assertEqual(sorted(a['roles']), ['dispatch', 'owner'])
        b = self.env['res.users'].with_user(tech).fs_crew_my_access()
        self.assertEqual((b['roles'], b['isOwner'], b['isAdmin']), (['tech'], False, False))

    def test_food_settings_reads_only_the_food_app_prefix(self):
        P = self.env['ir.config_parameter'].sudo()
        P.set_param('food_app.cottage', 'yes')
        P.set_param('food_app.nutrition.7', '{"cal": 90}')
        P.set_param('foodapp.other', 'no')
        P.set_param('xfood_app.other', 'no')
        P.set_param('database.secret', 'no')
        user = self.env['res.users'].create({'name': 'Plain', 'login': 'plain2@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        out = self.env['fs_crew.status'].with_user(user).fs_crew_food_settings()
        self.assertEqual(out, {'food_app.cottage': 'yes', 'food_app.nutrition.7': '{"cal": 90}'})

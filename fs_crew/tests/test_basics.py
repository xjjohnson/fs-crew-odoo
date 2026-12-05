from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestBasics(TransactionCase):

    def test_status_is_open_to_any_user_and_lists_features(self):
        user = self.env['res.users'].create({'name': 'Plain', 'login': 'plain@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        st = self.env['fs_crew.status'].with_user(user).get_status()
        self.assertEqual(st['addon'], 'fs_crew')
        self.assertRegex(st['version'], r'^\d+\.\d+\.\d+$')
        self.assertLessEqual({'food_settings', 'push', 'request_ids', 'status', 'updater'}, set(st['features']))
        self.assertEqual(st['compatible'], 1)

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

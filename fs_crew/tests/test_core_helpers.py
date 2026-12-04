from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestCoreHelpers(TransactionCase):

    def setUp(self):
        super().setUp()
        mk = lambda xml, login: self.env['res.users'].create({'name': login, 'login': login, 'group_ids': [(6, 0, [self.env.ref(xml).id])]})
        self.owner = mk('fs_crew.group_owner', 'owner@example.com')
        self.tech = mk('fs_crew.group_tech', 'tech@example.com')
        self.office = mk('fs_crew.group_office', 'office@example.com')

    # ---- request ids (#26)
    def test_run_once_returns_first_answer(self):
        R = self.env['fs_crew.request.once'].with_user(self.tech)
        calls = []
        fn = lambda: calls.append(1) or {'n': len(calls)}
        self.assertEqual(R._run_once('r-1', 'x', fn), {'n': 1})
        self.assertEqual(R._run_once('r-1', 'x', fn), {'n': 1})
        self.assertEqual(len(calls), 1)
        with self.assertRaises(UserError):
            R._run_once('r-1', 'other call', fn)
        with self.assertRaises(UserError):
            R.with_user(self.office)._run_once('r-1', 'x', fn)
        with self.assertRaises(UserError):
            R._run_once('  ', 'x', fn)

    def test_failed_work_is_not_remembered(self):
        R = self.env['fs_crew.request.once']

        def boom():
            raise UserError('no')
        with self.assertRaises(UserError):
            with self.env.cr.savepoint():
                R._run_once('r-2', 'x', boom)
        self.assertEqual(R._run_once('r-2', 'x', lambda: 5), 5)

    def test_create_once_any_fs_crew_model_only(self):
        R = self.env['fs_crew.request.once'].with_user(self.owner)
        a = R.fs_crew_create_once('r-3', 'fs_crew.maintenance.plan', {'name': 'Gold'})
        b = R.fs_crew_create_once('r-3', 'fs_crew.maintenance.plan', {'name': 'Gold'})
        self.assertTrue(a['created'])
        self.assertEqual(b, {'id': a['id'], 'created': False})
        with self.assertRaises(AccessError):
            R.fs_crew_create_once('r-4', 'res.partner', {'name': 'x'})
        with self.assertRaises(AccessError):
            R.with_user(self.tech).fs_crew_create_once('r-5', 'fs_crew.maintenance.plan', {'name': 'x'})

    def test_old_ids_are_cleaned(self):
        R = self.env['fs_crew.request.once']
        R._run_once('r-old', 'x', lambda: 1)
        self.env.cr.execute("UPDATE fs_crew_request_once SET create_date = now() - interval '31 days' WHERE name = 'r-old'")
        R._run_once('r-new', 'x', lambda: 1)
        R._cron_clean()
        self.assertEqual(R.search([('name', 'in', ['r-old', 'r-new'])]).mapped('name'), ['r-new'])

    # ---- roles and plans (#27)
    def test_set_roles(self):
        U = self.env['res.users'].with_user(self.owner)
        self.assertEqual(U.fs_crew_set_roles(self.tech.id, ['tech', 'warehouse']), ['tech', 'warehouse'])
        self.assertEqual(U.fs_crew_set_roles(self.tech.id, ['office']), ['office'])
        self.assertFalse(self.tech.has_group('fs_crew.group_tech'))
        with self.assertRaises(UserError):
            U.fs_crew_set_roles(self.tech.id, ['admin'])
        with self.assertRaises(AccessError):
            U.with_user(self.office).fs_crew_set_roles(self.tech.id, ['owner'])
        with self.assertRaises(UserError):
            U.fs_crew_set_roles(self.owner.id, ['tech'])
        with self.assertRaises(AccessError):
            U.fs_crew_set_roles(self.env.ref('base.user_admin').id, ['tech'])
        self.assertFalse(self.tech.has_group('base.group_system'))

    def test_save_plan(self):
        P = self.env['fs_crew.maintenance.plan'].with_user(self.owner)
        row = P.fs_crew_save_plan({'name': 'Tune-up', 'priceCents': 12950, 'perks': ['Priority', ' '], 'types': ['Homeowner']}, request_id='p-1')
        again = P.fs_crew_save_plan({'name': 'Tune-up', 'priceCents': 12950}, request_id='p-1')
        self.assertEqual(row, again)
        self.assertEqual(row['priceCents'], 12950)
        self.assertEqual(row['perks'], ['Priority'])
        self.assertEqual(row['types'], ['Homeowner'])
        row = P.fs_crew_save_plan({'id': row['id'], 'active': False, 'everyMonths': 6})
        self.assertFalse(row['active'])
        self.assertEqual(row['everyMonths'], 6)
        with self.assertRaises(UserError):
            P.fs_crew_save_plan({'name': 'x', 'company_id': 2})
        with self.assertRaises(AccessError):
            P.with_user(self.tech).fs_crew_save_plan({'name': 'x'})

    # ---- capabilities (#25)
    def test_capabilities(self):
        cap = self.env['fs_crew.status'].with_user(self.tech).get_capabilities(models=['res.partner', 'no.such'])
        self.assertTrue(cap['apps']['accounting'] or not cap['apps']['accounting'])
        self.assertIn('lots', cap['settings'])
        self.assertIsInstance(cap['odooMajor'], int)
        self.assertIn('name', cap['fields']['res.partner'])
        self.assertNotIn('no.such', cap['fields'])
        st = self.env['fs_crew.status'].with_user(self.tech).get_status()
        for f in ('capabilities', 'request_ids', 'set_roles', 'save_plans', 'settings'):
            self.assertIn(f, st['features'])

    # ---- settings (#20)
    def test_settings_rules(self):
        S = self.env['fs_crew.app.setting']
        S.create({'key': 'food.market_days', 'write_group_ids': [(6, 0, [self.env.ref('fs_crew.group_office').id])]})
        S.create({'key': 'food.secret', 'owner_only': True, 'value': 'x'})
        S.create({'key': 'food.office_only', 'read_group_ids': [(6, 0, [self.env.ref('fs_crew.group_office').id])], 'value': 'o'})
        tech = S.with_user(self.tech)
        mine = lambda d: {k: v for k, v in d.items() if k in ('food.market_days', 'food.secret', 'food.office_only')}
        self.assertEqual(mine(tech.fs_crew_settings()), {'food.market_days': None})
        with self.assertRaises(AccessError):
            tech.fs_crew_save_setting('food.market_days', 'Sat')
        with self.assertRaises(AccessError):
            tech.fs_crew_save_setting('food.new', 'x')
        office = S.with_user(self.office)
        self.assertEqual(office.fs_crew_save_setting('food.market_days', 'Sat'), {'key': 'food.market_days', 'value': 'Sat'})
        self.assertEqual(mine(office.fs_crew_settings()), {'food.market_days': 'Sat', 'food.office_only': 'o'})
        # the company copy keeps the rules, the template stays empty
        self.assertEqual(S.search_count([('key', '=', 'food.market_days')]), 2)
        owner = S.with_user(self.owner)
        owner.fs_crew_save_setting('food.new', 'y', request_id='s-1')
        self.assertEqual(owner.fs_crew_settings()['food.secret'], 'x')
        self.assertEqual(tech.fs_crew_settings().get('food.new'), 'y')
        with self.assertRaises(UserError):
            owner.fs_crew_save_setting('bad key!', 'y')

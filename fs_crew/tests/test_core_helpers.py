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

    def test_create_once_repeats_do_nothing_and_rights_still_apply(self):
        R = self.env['fs_crew.request.once'].with_user(self.office)
        a = R.fs_crew_create_once('r-3', 'res.partner.category', {'name': 'Gold'})
        b = R.fs_crew_create_once('r-3', 'res.partner.category', {'name': 'Gold'})
        self.assertTrue(a['created'])
        self.assertEqual(b, {'id': a['id'], 'created': False})
        self.assertEqual(self.env['res.partner.category'].search_count([('name', '=', 'Gold')]), 1)
        with self.assertRaises(AccessError):  # a plain role cannot make what Odoo does not let it make
            R.fs_crew_create_once('r-5', 'res.users', {'name': 'x', 'login': 'x@example.com'})
        with self.assertRaises(UserError):
            R.fs_crew_create_once('r-6', 'no.such.model', {})

    def test_old_ids_are_cleaned(self):
        R = self.env['fs_crew.request.once']
        R._run_once('r-old', 'x', lambda: 1)
        self.env.cr.execute("UPDATE fs_crew_request_once SET create_date = now() - interval '31 days' WHERE name = 'r-old'")
        R._run_once('r-new', 'x', lambda: 1)
        R._cron_clean()
        self.assertEqual(R.search([('name', 'in', ['r-old', 'r-new'])]).mapped('name'), ['r-new'])

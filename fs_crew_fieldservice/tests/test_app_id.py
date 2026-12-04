from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'fs_crew')
class TestAppId(TransactionCase):

    def _order_vals(self):
        loc = self.env['fsm.location'].create({'name': 'House', 'owner_id': self.env['res.partner'].create({'name': 'Cust'}).id})
        return {'location_id': loc.id}

    def test_create_once_returns_same_record(self):
        Order = self.env['fsm.order']
        vals = self._order_vals()
        a = Order.fs_crew_create_once('job-1', vals)
        b = Order.fs_crew_create_once('job-1', vals)
        self.assertTrue(a['created'])
        self.assertFalse(b['created'])
        self.assertEqual(a['id'], b['id'])
        self.assertEqual(Order.search_count([('fs_crew_app_id', '=', 'job-1')]), 1)
        self.assertEqual(Order.fs_crew_find(' job-1 '), a['id'])
        self.assertFalse(Order.fs_crew_find('nope'))

    def test_database_refuses_a_duplicate_id(self):
        Order = self.env['fsm.order']
        vals = self._order_vals()
        Order.create(dict(vals, fs_crew_app_id='dup'))
        with self.assertRaises(Exception), mute_logger('odoo.sql_db'):
            with self.env.cr.savepoint():
                Order.create(dict(vals, fs_crew_app_id='dup'))

    def test_race_is_caught(self):
        """If another phone creates the record between our check and our insert, we get theirs back."""
        Order = self.env['fsm.order']
        vals = self._order_vals()
        real_find = type(Order).fs_crew_find
        calls = []

        def racy_find(self, app_id):
            calls.append(app_id)
            if len(calls) == 1:  # first look: nothing there yet; another phone then creates it
                self.create(dict(vals, fs_crew_app_id=app_id))
                return False
            return real_find(self, app_id)
        type(Order).fs_crew_find = racy_find
        try:
            with mute_logger('odoo.sql_db'):
                out = Order.fs_crew_create_once('race-1', vals)
        finally:
            type(Order).fs_crew_find = real_find
        self.assertFalse(out['created'])
        self.assertEqual(Order.search_count([('fs_crew_app_id', '=', 'race-1')]), 1)

    def test_empty_id_refused(self):
        with self.assertRaises(UserError):
            self.env['fsm.order'].fs_crew_create_once('  ', {})

    def test_equipment_and_copy(self):
        Eq = self.env['fsm.equipment']
        a = Eq.fs_crew_create_once('eq-1', {'name': 'Door 1'})
        self.assertTrue(a['created'])
        rec = Eq.browse(a['id'])
        self.assertFalse(rec.copy({'name': 'Door 1 copy'}).fs_crew_app_id, 'a copy must not carry the app id')
        self.assertEqual(Eq.fs_crew_find('eq-1'), rec.id)

    def test_status_lists_app_ids(self):
        st = self.env['fs_crew.status'].get_status()
        self.assertIn('app_ids', st['features'])
        self.assertIn('fs_crew_fieldservice', st['modules'])

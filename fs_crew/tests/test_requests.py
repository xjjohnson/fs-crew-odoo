from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'fs_crew')
class TestRequests(TransactionCase):

    def setUp(self):
        super().setUp()
        self.partner = self.env['res.partner'].create({'name': 'Cust'})
        mk = lambda xml, login: self.env['res.users'].create({'name': login, 'login': login, 'group_ids': [(6, 0, [self.env.ref(xml).id])]})
        self.tech = mk('fs_crew.group_tech', 'tech@example.com')
        self.wh = mk('fs_crew.group_warehouse', 'wh@example.com')

    def test_create_once_and_title(self):
        R = self.env['fs_crew.parts.request'].with_user(self.tech)
        lines = [{'name': 'Torsion spring', 'qty': 2}, {'name': 'Rollers', 'qty': 10}]
        a = R.fs_crew_create_once('req-1', {'partner_id': self.partner.id, 'note': 'Rush'}, lines)
        b = R.fs_crew_create_once('req-1', {'partner_id': self.partner.id}, lines)
        self.assertTrue(a['created'])
        self.assertFalse(b['created'])
        self.assertEqual(a['id'], b['id'])
        rec = self.env['fs_crew.parts.request'].browse(a['id'])
        self.assertEqual(rec.name, '2.0 x Torsion spring + 1 more')
        self.assertEqual(rec.requested_by_id, self.tech)

    def test_needs_a_part_and_ignores_other_fields(self):
        R = self.env['fs_crew.parts.request']
        with self.assertRaises(UserError):
            R.fs_crew_create_once('req-2', {'partner_id': self.partner.id}, [{'name': ' ', 'qty': 1}])
        rec = R.browse(R.fs_crew_create_once('req-3', {'partner_id': self.partner.id, 'state': 'received'}, [{'name': 'x', 'qty': 1}])['id'])
        self.assertEqual(rec.state, 'asked')

    def test_status_steps_are_for_the_buyer(self):
        R = self.env['fs_crew.parts.request']
        rec = R.browse(R.fs_crew_create_once('req-4', {'partner_id': self.partner.id}, [{'name': 'x', 'qty': 1}])['id'])
        with self.assertRaises(AccessError):
            rec.with_user(self.tech).action_ordered()
        rec.with_user(self.wh).action_ordered()
        self.assertEqual(rec.state, 'ordered')
        rec.with_user(self.wh).action_received()
        self.assertEqual(rec.state, 'received')

    def test_bad_quantity_refused(self):
        R = self.env['fs_crew.parts.request']
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            with self.env.cr.savepoint():
                R.create({'partner_id': self.partner.id, 'line_ids': [(0, 0, {'name': 'x', 'qty': 0})]})

    def test_repair_offer_once_per_job_repair(self):
        O = self.env['fs_crew.repair.offer'].with_user(self.tech)
        v = {'name': 'Replace rollers', 'where': 'Door 1', 'partner_id': self.partner.id}
        a = O.fs_crew_offer_once('job-9', 'r1', v)
        b = O.fs_crew_offer_once('job-9', 'r1', v)
        c = O.fs_crew_offer_once('job-9', 'r2', v)
        self.assertTrue(a['created'])
        self.assertFalse(b['created'])
        self.assertEqual(a['id'], b['id'])
        self.assertNotEqual(a['id'], c['id'])
        with self.assertRaises(UserError):
            O.fs_crew_offer_once('', 'r3', v)

    def test_repair_offer_status_is_for_sales(self):
        O = self.env['fs_crew.repair.offer']
        offer = O.browse(O.fs_crew_offer_once('job-8', 'r1', {'name': 'Springs', 'partner_id': self.partner.id})['id'])
        with self.assertRaises(AccessError):
            offer.with_user(self.tech).action_sold()
        offer.action_sold()
        self.assertEqual(offer.state, 'sold')

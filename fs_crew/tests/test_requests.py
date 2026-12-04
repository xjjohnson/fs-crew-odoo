from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestRequests(TransactionCase):

    def setUp(self):
        super().setUp()
        self.partner = self.env['res.partner'].create({'name': 'Cust'})
        mk = lambda xml, login: self.env['res.users'].create({'name': login, 'login': login, 'group_ids': [(6, 0, [self.env.ref(xml).id])]})
        self.tech = mk('fs_crew.group_tech', 'tech@example.com')
        self.wh = mk('fs_crew.group_warehouse', 'wh@example.com')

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

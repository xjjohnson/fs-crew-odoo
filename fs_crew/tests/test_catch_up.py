from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestCatchUp(TransactionCase):

    def setUp(self):
        super().setUp()
        self.partner = self.env['res.partner'].create({'name': 'Cust'})
        todo = self.env.ref('mail.mail_activity_data_todo')
        mk = lambda summary, note: self.partner.activity_schedule(act_type_xmlid='mail.mail_activity_data_todo', summary=summary, note=note)
        self.parts = mk('Parts request: 2 x Torsion spring + 1 more', '2 x Torsion spring\n10 x Roller\nNeeded by Mon\nRush job')
        self.offer = mk('Offer repair: Replace rollers (Door 1)', 'johnsons-repair:job-7:rep-1')
        self.other = mk('Call back about a quote', 'nothing special')
        self.Wiz = self.env['fs_crew.catch.up']

    def test_counts_first_and_changes_nothing(self):
        wiz = self.Wiz.create(self.Wiz.default_get(list(self.Wiz._fields)))
        self.assertEqual((wiz.parts_count, wiz.offers_count), (1, 1))
        self.assertFalse(self.env['fs_crew.parts.request'].search([]))
        self.assertFalse(self.env['fs_crew.repair.offer'].search([]))

    def test_press_brings_over_once_and_leaves_the_todos(self):
        wiz = self.Wiz.create(self.Wiz.default_get(list(self.Wiz._fields)))
        wiz.action_run()
        req = self.env['fs_crew.parts.request'].search([])
        self.assertEqual(len(req), 1)
        self.assertEqual(sorted((ln.name, ln.qty) for ln in req.line_ids), [('Roller', 10.0), ('Torsion spring', 2.0)])
        offer = self.env['fs_crew.repair.offer'].search([])
        self.assertEqual((offer.name, offer.where, offer.job_ref, offer.repair_ref), ('Replace rollers', 'Door 1', 'job-7', 'rep-1'))
        self.assertTrue(self.parts.exists() and self.offer.exists() and self.other.exists())
        again = self.Wiz.create(self.Wiz.default_get(list(self.Wiz._fields)))
        self.assertEqual((again.parts_count, again.offers_count), (0, 0))
        again.action_run()
        self.assertEqual(len(self.env['fs_crew.parts.request'].search([])), 1)
        self.assertEqual(len(self.env['fs_crew.repair.offer'].search([])), 1)

    def test_only_admins(self):
        user = self.env['res.users'].create({'name': 'O', 'login': 'o@example.com', 'group_ids': [(6, 0, [self.env.ref('fs_crew.group_owner').id])]})
        with self.assertRaises(AccessError):
            self.Wiz.with_user(user).create({})
        wiz = self.Wiz.create({})
        with self.assertRaises(AccessError):
            wiz.with_user(user).action_run()

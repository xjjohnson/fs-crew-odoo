from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestReminders(TransactionCase):

    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.company.write({'fs_crew_reminders_on': True, 'fs_crew_followup_months': 6})
        self.Rem = self.env['fs_crew.reminder']

    def _invoice(self, when, partner=None):
        if 'account.move' not in self.env:
            self.skipTest('Invoicing is not installed')
        partner = partner or self.env['res.partner'].create({'name': 'Cust'})
        inv = self.env['account.move'].create({
            'move_type': 'out_invoice', 'partner_id': partner.id, 'invoice_date': when,
            'invoice_line_ids': [(0, 0, {'name': 'Spring', 'quantity': 1, 'price_unit': 100})]})
        inv.action_post()
        return inv, partner

    def _todos(self, partner):
        return self.env['mail.activity'].search([('res_model', '=', 'res.partner'), ('res_id', '=', partner.id)])

    def test_followup_made_once(self):
        when = fields.Date.today() - relativedelta(months=6, days=2)
        inv, partner = self._invoice(when)
        self.assertEqual(self.Rem.run(), 1)
        self.assertEqual(len(self._todos(partner)), 1)
        self.assertEqual(self.Rem.run(), 0)
        self.assertEqual(len(self._todos(partner)), 1)

    def test_done_todo_is_not_made_again(self):
        when = fields.Date.today() - relativedelta(months=6, days=2)
        inv, partner = self._invoice(when)
        self.Rem.run()
        self._todos(partner).action_feedback()
        self.Rem.run()
        self.assertFalse(self._todos(partner))

    def test_old_and_new_invoices_are_left_alone(self):
        old, p1 = self._invoice(fields.Date.today() - relativedelta(months=9))
        new, p2 = self._invoice(fields.Date.today() - relativedelta(months=2))
        self.Rem.run()
        self.assertFalse(self._todos(p1))
        self.assertFalse(self._todos(p2))

    def test_off_by_default_and_zero_months(self):
        when = fields.Date.today() - relativedelta(months=6, days=2)
        inv, partner = self._invoice(when)
        self.company.fs_crew_reminders_on = False
        self.assertEqual(self.Rem.run(), 0)
        self.company.write({'fs_crew_reminders_on': True, 'fs_crew_followup_months': 0})
        self.assertEqual(self.Rem.run(), 0)

    def test_goes_to_chosen_user(self):
        user = self.env['res.users'].create({'name': 'Dee', 'login': 'dee@example.com'})
        self.company.fs_crew_reminder_user_id = user
        when = fields.Date.today() - relativedelta(months=6, days=2)
        inv, partner = self._invoice(when)
        self.Rem.run()
        self.assertEqual(self._todos(partner).user_id, user)

    def test_negative_refused(self):
        from odoo.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            self.company.fs_crew_followup_months = -1

    def test_business_dict_has_reminder_settings(self):
        b = self.env['res.company'].fs_crew_business()
        self.assertEqual(b['followUpMonths'], 6)
        self.assertTrue(b['remindersOn'])

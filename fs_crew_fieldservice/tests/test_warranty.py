from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestWarranty(TransactionCase):

    def _equip(self, **vals):
        return self.env['fsm.equipment'].create(dict({'name': 'Opener'}, **vals))

    def test_ends_are_worked_out(self):
        e = self._equip(fs_crew_warranty_start='2026-01-31', fs_crew_parts_months=12, fs_crew_labor_days=30)
        self.assertEqual(e.fs_crew_parts_end, date(2027, 1, 31))
        self.assertEqual(e.fs_crew_labor_end, date(2026, 3, 2))

    def test_no_warranty_means_no_end(self):
        e = self._equip(fs_crew_warranty_start='2026-01-01')
        self.assertFalse(e.fs_crew_parts_end)
        self.assertFalse(e.fs_crew_labor_end)

    def test_ends_follow_changes(self):
        e = self._equip(fs_crew_warranty_start='2026-01-01', fs_crew_parts_months=12)
        e.fs_crew_parts_months = 36
        self.assertEqual(e.fs_crew_parts_end, date(2029, 1, 1))

    def test_end_can_be_set_by_hand(self):
        e = self._equip(fs_crew_parts_end='2030-05-05')
        self.assertEqual(e.fs_crew_parts_end, date(2030, 5, 5))

    def test_ending_soon_list(self):
        today = fields.Date.today()
        soon = self._equip(name='Soon', fs_crew_parts_end=today + relativedelta(days=10))
        self._equip(name='Later', fs_crew_parts_end=today + relativedelta(days=90))
        self._equip(name='Gone', fs_crew_parts_end=today - relativedelta(days=1))
        got = self.env['fsm.equipment'].fs_crew_warranties_ending(30)
        self.assertIn(soon.id, [r['id'] for r in got])
        self.assertNotIn('Later', [r['name'] for r in got])
        self.assertNotIn('Gone', [r['name'] for r in got])

    def test_negative_length_refused(self):
        from odoo.tools import mute_logger
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self._equip(fs_crew_parts_months=-1)


@tagged('post_install', '-at_install', 'fs_crew')
class TestWarrantyReminders(TransactionCase):

    def test_warranty_todo_once_per_end_date(self):
        company = self.env.company
        company.write({'fs_crew_reminders_on': True, 'fs_crew_warranty_notice_days': 30, 'fs_crew_followup_months': 0})
        today = fields.Date.today()
        soon = self.env['fsm.equipment'].create({'name': 'Opener', 'fs_crew_parts_end': today + relativedelta(days=10)})
        self.env['fsm.equipment'].create({'name': 'Far', 'fs_crew_parts_end': today + relativedelta(days=200)})
        Rem = self.env['fs_crew.reminder']
        self.assertEqual(Rem.run(), 1)
        self.assertEqual(Rem.run(), 0)
        acts = self.env['mail.activity'].search([('res_model', '=', 'fsm.equipment'), ('res_id', '=', soon.id)])
        self.assertEqual(len(acts), 1)
        self.assertEqual(acts.date_deadline, soon.fs_crew_parts_end)
        # a new end date later (warranty extended) is a new reminder
        soon.fs_crew_parts_end = today + relativedelta(days=20)
        self.assertEqual(Rem.run(), 1)

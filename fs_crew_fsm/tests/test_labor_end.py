from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestLaborEnd(TransactionCase):

    def test_labor_end_saves_and_is_optional(self):
        Eq = self.env['fsm.equipment']
        loc = self.env['fsm.location'].create({'name': 'Site', 'owner_id': self.env['res.partner'].create({'name': 'Cust'}).id})
        plain = Eq.create({'name': 'Opener', 'location_id': loc.id, 'current_location_id': loc.id})
        self.assertFalse(plain.fs_crew_labor_end)
        plain.fs_crew_labor_end = '2027-06-30'
        self.assertEqual(str(plain.fs_crew_labor_end), '2027-06-30')

    def test_shown_on_form_and_listed_as_feature(self):
        view = self.env['fsm.equipment'].get_view(view_type='form')
        self.assertIn('fs_crew_labor_end', view['arch'])
        self.assertIn('equipment_labor_end', self.env['fs_crew.status']._features())

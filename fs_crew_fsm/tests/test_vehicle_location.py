from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestVehicleLocation(TransactionCase):

    def test_link_is_optional_and_saves(self):
        truck = self.env['fsm.vehicle'].create({'name': 'Truck 1'})
        self.assertFalse(truck.inventory_location_id)
        loc = self.env['stock.location'].create({'name': 'Truck 1 stock', 'usage': 'internal'})
        truck.inventory_location_id = loc
        self.assertEqual(truck.inventory_location_id, loc)

    def test_shown_on_form_internal_only_and_listed_as_feature(self):
        view = self.env['fsm.vehicle'].get_view(view_type='form')
        self.assertIn('inventory_location_id', view['arch'])
        field = self.env['fsm.vehicle']._fields['inventory_location_id']
        self.assertEqual(field.comodel_name, 'stock.location')
        self.assertIn('internal', field.domain)
        self.assertIn('vehicle_stock_location', self.env['fs_crew.status']._features())

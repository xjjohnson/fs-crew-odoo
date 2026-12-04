from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestTruck(TransactionCase):

    def setUp(self):
        super().setUp()
        if 'fsm.vehicle' not in self.env:
            self.skipTest('Field Service Vehicles is not installed')
        self.Person = self.env['fsm.person']
        self.Vehicle = self.env['fsm.vehicle']
        self.tech = self.Person.create({'name': 'Tech One'})

    def test_no_truck(self):
        self.assertFalse(self.Person.fs_crew_truck_for_person(self.tech.id))
        self.assertFalse(self.Person.fs_crew_truck_for_person(0))

    def test_default_vehicle_wins(self):
        a = self.Vehicle.create({'name': 'Truck A'})
        b = self.Vehicle.create({'name': 'Truck B', 'person_id': self.tech.id})
        self.tech.vehicle_id = a
        self.assertEqual(self.Person.fs_crew_truck_for_person(self.tech.id), {'id': a.id, 'name': 'Truck A'})

    def test_single_driver_truck_is_used_but_two_are_not_guessed(self):
        a = self.Vehicle.create({'name': 'Truck C', 'person_id': self.tech.id})
        self.assertEqual(self.Person.fs_crew_truck_for_person(self.tech.id), {'id': a.id, 'name': 'Truck C'})
        self.Vehicle.create({'name': 'Truck D', 'person_id': self.tech.id})
        self.assertFalse(self.Person.fs_crew_truck_for_person(self.tech.id))

    def test_my_truck_for_the_signed_in_user(self):
        user = self.env['res.users'].create({'name': 'Tech Two', 'login': 'tech2@example.com',
                                             'group_ids': [(6, 0, [self.env.ref('fs_crew.group_tech').id])]})
        # a worker is a partner-backed record: link it to the user's partner
        person = self.Person.create({'name': 'Tech Two Worker'})
        person.partner_id.write({'email': 'tech2@example.com'})
        v = self.Vehicle.create({'name': 'Truck E'})
        person.vehicle_id = v
        user.partner_id = person.partner_id
        self.assertEqual(self.Person.with_user(user).fs_crew_my_truck(), {'id': v.id, 'name': 'Truck E'})

    def test_feature_is_listed(self):
        self.assertIn('truck', self.env['fs_crew.status'].get_status()['features'])

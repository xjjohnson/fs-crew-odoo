from odoo import api, models


class FsmPerson(models.Model):
    _inherit = 'fsm.person'

    @api.model
    def _fs_crew_has_vehicles(self):
        """True when OCA's Field Service Vehicles app is installed here."""
        return 'fsm.vehicle' in self.env and 'vehicle_id' in self._fields

    @api.model
    def fs_crew_truck_for_person(self, person_id):
        """The truck for a Field Service worker, as {'id', 'name'} or False. The worker's own Default Vehicle
        (a real field of OCA Field Service Vehicles) comes first. Without one, the truck that lists them as its
        driver, only when that is exactly one. Never guesses between two. Read only."""
        if not person_id or not self._fs_crew_has_vehicles():
            return False
        person = self.sudo().browse(person_id).exists()
        if not person:
            return False
        vehicle = person.vehicle_id
        if not vehicle:
            drivers = self.env['fsm.vehicle'].sudo().search([('person_id', '=', person.id)], limit=2)
            vehicle = drivers if len(drivers) == 1 else False
        return {'id': vehicle.id, 'name': vehicle.name} if vehicle else False

    @api.model
    def fs_crew_my_truck(self):
        """The signed-in user's own truck (see fs_crew_truck_for_person), or False."""
        person = self.sudo().search([('partner_id', '=', self.env.user.partner_id.id)], limit=1)
        return self.fs_crew_truck_for_person(person.id) if person else False

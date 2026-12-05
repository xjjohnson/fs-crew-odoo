from odoo import fields, models


class FsmVehicle(models.Model):
    _inherit = 'fsm.vehicle'

    inventory_location_id = fields.Many2one(
        'stock.location', string='Stock location',
        domain="[('usage', '=', 'internal')]",
        help="The truck's own stock location. Parts used and truck counts are taken from here.")

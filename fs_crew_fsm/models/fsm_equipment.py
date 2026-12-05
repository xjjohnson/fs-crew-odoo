from odoo import api, fields, models


class FsmEquipment(models.Model):
    _inherit = 'fsm.equipment'

    fs_crew_labor_end = fields.Date(
        string='Labor warranty ends',
        help='Last day labor is covered. This is the labor end date only; it does not replace '
             'a warranty end date from a warranty module.')


class FsCrewStatus(models.AbstractModel):
    _inherit = 'fs_crew.status'

    @api.model
    def _features(self):
        return super()._features() + ['equipment_labor_end', 'vehicle_stock_location']

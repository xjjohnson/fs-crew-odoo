from odoo import api, models


class FsCrewStatus(models.AbstractModel):
    _inherit = 'fs_crew.status'

    @api.model
    def _features(self):
        return super()._features() + ['app_ids', 'equipment_warranty']

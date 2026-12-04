from odoo import api, models


class FsCrewStatus(models.AbstractModel):
    _inherit = 'fs_crew.status'

    @api.model
    def _features(self):
        feats = super()._features() + ['app_ids', 'equipment_warranty', 'maintenance_plans', 'save_plans']
        if self.env['fsm.person']._fs_crew_has_vehicles():
            feats.append('truck')
        return feats

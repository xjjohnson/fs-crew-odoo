from odoo import api, models

FOOD_FEATURES = [
    'food_roles',
    'food_batch_steps', 'food_delivery_status', 'food_order_feedback', 'food_recipe_versions', 'food_event_notes',
    'food_kitchen_checks', 'food_tastings', 'food_shelf_checks', 'food_test_batches', 'food_checklist_template',
]


class FsCrewStatus(models.AbstractModel):
    _inherit = 'fs_crew.status'

    @api.model
    def _features(self):
        return super()._features() + FOOD_FEATURES

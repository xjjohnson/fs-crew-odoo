from odoo import api, models

FOOD_FEATURES = [
    'food_roles',
    'food_batch_steps', 'food_delivery_status', 'food_order_feedback', 'food_recipe_versions', 'food_event_notes',
    'food_kitchen_checks', 'food_tastings', 'food_shelf_checks', 'food_test_batches', 'food_checklist_template',
    'food_receive_and_bill', 'food_deliver_and_pay', 'food_apply_count', 'food_move_stock', 'food_set_photo',
    'food_today_summary', 'food_badge_counts', 'food_shopping_list', 'food_recall_trace', 'food_sales_report', 'food_margin_report',
]


class FsCrewStatus(models.AbstractModel):
    _inherit = 'fs_crew.status'

    @api.model
    def _features(self):
        return super()._features() + FOOD_FEATURES

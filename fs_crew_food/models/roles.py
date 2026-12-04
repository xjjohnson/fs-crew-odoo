import logging

from odoo import api, models

_logger = logging.getLogger(__name__)

FOOD_ROLE_KEYS = {
    'fs_crew_food.group_food_production': 'food_production',
    'fs_crew_food.group_food_inventory': 'food_inventory',
    'fs_crew_food.group_food_sales': 'food_sales',
    'fs_crew_food.group_food_shipping': 'food_shipping',
}

# Food role -> the smallest Odoo groups that do the job (added only, never removed).
FOOD_ROLE_LINKS = {
    'fs_crew_food.group_food_production': ['mrp.group_mrp_user', 'stock.group_stock_user'],
    'fs_crew_food.group_food_inventory': ['stock.group_stock_user', 'purchase.group_purchase_user'],
    'fs_crew_food.group_food_sales': ['sales_team.group_sale_salesman', 'account.group_account_invoice', 'point_of_sale.group_pos_user'],
    'fs_crew_food.group_food_shipping': ['stock.group_stock_user'],
    'fs_crew.group_owner': ['product.group_product_manager', 'mrp.group_mrp_manager', 'stock.group_stock_manager', 'purchase.group_purchase_manager',
                            'sales_team.group_sale_manager', 'account.group_account_invoice', 'point_of_sale.group_pos_manager'],
}

COST_HIDDEN = 'fs_crew_food.group_food_cost_hidden'


class ResGroups(models.Model):
    _inherit = 'res.groups'

    @api.model
    def _fs_crew_role_keys(self):
        return dict(super()._fs_crew_role_keys(), **FOOD_ROLE_KEYS)


class FsCrewFoodRoleLinks(models.AbstractModel):
    _name = 'fs_crew.food.role.links'
    _description = 'Link the food roles to the Odoo groups installed here'

    @api.model
    def link_groups(self):
        """Adds links only; never removes one and never touches a person. Safe to run again."""
        env = self.sudo().env
        linked, skipped = [], []
        for role_xmlid, targets in FOOD_ROLE_LINKS.items():
            role = env.ref(role_xmlid, raise_if_not_found=False)
            if not role:
                continue
            for t in targets:
                g = env.ref(t, raise_if_not_found=False)
                if not g:
                    skipped.append(t)
                elif g not in role.implied_ids:
                    role.write({'implied_ids': [(4, g.id)]})
                    linked.append(t)
        _logger.info('FS Crew food role links added: %s; not installed: %s', linked, skipped)
        return {'linked': linked, 'skipped': skipped}


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _fs_crew_food_sees_cost(self):
        self.ensure_one()
        if self.has_group('base.group_system'):
            return True
        return self.has_group('fs_crew.group_owner') and not self.has_group(COST_HIDDEN)

    @api.model
    def fs_crew_my_access(self):
        out = super().fs_crew_my_access()
        me = self.env.user
        roles = set(out['roles'])
        boss = out['isOwner'] or out['isAdmin']
        out['can'].update({
            'seeCost': me._fs_crew_food_sees_cost(),
            'seeMargin': me._fs_crew_food_sees_cost(),
            'production': boss or 'food_production' in roles,
            'inventory': boss or 'food_inventory' in roles,
            'buying': boss or 'food_inventory' in roles,
            'selling': boss or 'food_sales' in roles,
            'payments': boss or 'food_sales' in roles,
            'shipping': boss or bool(roles & {'food_shipping', 'food_sales'}),
            'kitchenLogs': boss or bool(roles & {'food_production', 'food_inventory'}),
        })
        return out

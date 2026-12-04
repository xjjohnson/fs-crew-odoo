import logging

from odoo import api, models

_logger = logging.getLogger(__name__)

# Our role -> the Odoo groups it should include, if this Odoo has them. Each is the
# smallest Odoo group that does the job (for example Invoicing, not Billing Administrator).
ROLE_LINKS = {
    'fs_crew.group_tech': ['fieldservice.group_fsm_user'],
    'fs_crew.group_dispatch': ['fieldservice.group_fsm_dispatcher'],
    'fs_crew.group_owner': ['fieldservice.group_fsm_manager'],
    'fs_crew.group_office': ['account.group_account_invoice'],
    'fs_crew.group_sales': ['sales_team.group_sale_salesman_all_leads'],
    'fs_crew.group_warehouse': ['stock.group_stock_user', 'purchase.group_purchase_user'],
}


class FsCrewRoleLinks(models.AbstractModel):
    _name = 'fs_crew.role.links'
    _description = 'Link FS Crew roles to the Odoo groups installed here'

    @api.model
    def link_groups(self):
        """Adds links only, never removes one and never touches a user. Safe to run again after another app is installed."""
        env = self.sudo().env
        linked, skipped = [], []
        for role_xmlid, targets in ROLE_LINKS.items():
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
        _logger.info('FS Crew role links added: %s; Odoo groups not installed: %s', linked, skipped)
        return {'linked': linked, 'skipped': skipped}

from odoo import api, models

# Role group -> the short key the apps use.
ROLE_KEYS = {
    'fs_crew.group_tech': 'tech',
    'fs_crew.group_dispatch': 'dispatch',
    'fs_crew.group_office': 'office',
    'fs_crew.group_sales': 'sales',
    'fs_crew.group_warehouse': 'warehouse',
    'fs_crew.group_owner': 'owner',
}


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def fs_crew_my_access(self):
        """Who the signed-in person is and which FS Crew roles they have, so the app can hide what would fail.
        Any signed-in user; read only."""
        me = self.env.user
        return {
            'userId': me.id,
            'name': me.name,
            'companyId': me.company_id.id,
            'roles': [key for xmlid, key in ROLE_KEYS.items() if me.has_group(xmlid)],
            'isOwner': me.has_group('fs_crew.group_owner'),
            'isAdmin': me.has_group('base.group_system'),
        }

from odoo import api, fields, models
from odoo.exceptions import AccessError

ROLE_KEYS = {
    'fs_crew.group_tech': 'tech',
    'fs_crew.group_dispatch': 'dispatch',
    'fs_crew.group_office': 'office',
    'fs_crew.group_sales': 'sales',
    'fs_crew.group_warehouse': 'warehouse',
    'fs_crew.group_owner': 'owner',
}


class ResGroups(models.Model):
    _inherit = 'res.groups'

    fs_crew_gives = fields.Text('This gives them', translate=True, help='Plain words: what a person with this role can do. Shown when assigning the role.')

    @api.model
    def _fs_crew_role_keys(self):
        """xmlid -> role key for every role on this install. Industry parts (food) add theirs."""
        return dict(ROLE_KEYS)

    @api.model
    def fs_crew_roles(self):
        """The six FS Crew roles for a Team screen: key, name, the plain-words "This gives them" text, and the
        Odoo access each one links to on this server. Owners and administrators only."""
        user = self.env.user
        if not (user.has_group('fs_crew.group_owner') or user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an Owner can see the role list.'))
        out = []
        for xmlid, key in self._fs_crew_role_keys().items():
            role = self.env.ref(xmlid, raise_if_not_found=False)
            if not role:
                continue
            role = role.sudo()
            base_user = self.env.ref('base.group_user')
            access = sorted({g.full_name for g in role.implied_ids if g != base_user and not g.fs_crew_gives})
            out.append({'key': key, 'group': xmlid, 'name': role.name, 'gives': role.fs_crew_gives or role.comment or '',
                        'odooAccess': access})
        return out

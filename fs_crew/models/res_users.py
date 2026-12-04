from odoo import api, models
from odoo.exceptions import AccessError, UserError



class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def fs_crew_set_roles(self, user_id, keys):
        """Gives a person exactly these FS Crew roles (keys from fs_crew_roles(): tech, dispatch, office, sales,
        warehouse, owner) and takes away the other FS Crew roles. Nothing else about the person changes, so this
        can never hand out other Odoo rights. Owners and administrators only. Returns the person's role keys."""
        me = self.env.user
        if not (me.has_group('fs_crew.group_owner') or me.has_group('base.group_system')):
            raise AccessError(self.env._('Only an Owner can give out roles.'))
        keys = list(keys or [])
        role_keys = self.env['res.groups']._fs_crew_role_keys()
        known = set(role_keys.values())
        unknown = sorted({str(k) for k in keys} - known)
        if unknown:
            raise UserError(self.env._('Unknown roles: %s', ', '.join(unknown)))
        person = self.sudo().browse(int(user_id)).exists()
        if not person or person.share:
            raise UserError(self.env._('This person cannot be given a role.'))
        if me.company_id not in person.company_ids and not me.has_group('base.group_system'):
            raise AccessError(self.env._('This person is not in your company.'))
        if person.has_group('base.group_system') and not me.has_group('base.group_system'):
            raise AccessError(self.env._('Only an administrator can change an administrator.'))
        cmds = []
        for xmlid, key in role_keys.items():
            group = self.env.ref(xmlid, raise_if_not_found=False)
            if group:
                cmds.append((4 if key in keys else 3, group.id))
        if person == me and 'owner' not in keys and not me.has_group('base.group_system'):
            raise UserError(self.env._('You cannot take the Owner role away from yourself.'))
        person.write({'group_ids': cmds})
        return self.fs_crew_roles_of(person.id)

    @api.model
    def fs_crew_roles_of(self, user_id):
        """The FS Crew role keys a person has. Owners and administrators only (any user for themselves)."""
        me = self.env.user
        if int(user_id) != me.id and not (me.has_group('fs_crew.group_owner') or me.has_group('base.group_system')):
            raise AccessError(self.env._('Only an Owner can see other people\'s roles.'))
        person = self.sudo().browse(int(user_id))
        return [key for xmlid, key in self.env['res.groups']._fs_crew_role_keys().items() if person.has_group(xmlid)]

    @api.model
    def fs_crew_my_access(self):
        """Who the signed-in person is and what they may do, so the app can hide what would fail. Any signed-in user.
        Industry parts add their own entries to `can`."""
        me = self.env.user
        boss = me.has_group('fs_crew.group_owner') or me.has_group('base.group_system')
        return {
            'userId': me.id,
            'name': me.name,
            'companyId': me.company_id.id,
            'roles': self.fs_crew_roles_of(me.id),
            'isOwner': me.has_group('fs_crew.group_owner'),
            'isAdmin': me.has_group('base.group_system'),
            'can': {'businessSettings': boss, 'roles': boss, 'plans': boss, 'seeCost': boss},
        }

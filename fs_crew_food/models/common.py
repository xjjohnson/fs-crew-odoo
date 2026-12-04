from odoo import api, fields, models


class FsCrewFoodByWho(models.AbstractModel):
    """Who and when, filled by Odoo: the app cannot say it was someone else, except an Owner or administrator."""
    _name = 'fs_crew.food.by.who'
    _description = 'FS Crew food: who and when'

    user_id = fields.Many2one('res.users', 'Who', default=lambda s: s.env.user, required=True, index=True)
    date = fields.Datetime('When', default=fields.Datetime.now, required=True, index=True)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, required=True)

    def _fs_crew_is_boss(self):
        u = self.env.user
        return u.has_group('fs_crew.group_owner') or u.has_group('base.group_system')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and not self._fs_crew_is_boss():
            for vals in vals_list:
                vals['user_id'] = self.env.uid
        return super().create(vals_list)

    def write(self, vals):
        if 'user_id' in vals and not self.env.su and not self._fs_crew_is_boss():
            vals = dict(vals)
            vals.pop('user_id')
        return super().write(vals)

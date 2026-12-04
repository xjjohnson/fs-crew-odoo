from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError


class FsCrewAppSetting(models.Model):
    """Small app settings by key (for keys that differ per app or industry; fixed business settings such as payment
    handles stay real company fields). Each key says who may read it and who may change it. By default everyone
    signed in may read and only the Owner (or an administrator) may change it.

    An industry part registers its keys as records with no company (the template). The first save on a company makes
    that company's own copy with the same rules."""
    _name = 'fs_crew.app.setting'
    _description = 'FS Crew app setting'
    _order = 'key, company_id'

    key = fields.Char(required=True, index=True, help='For example food.market_days. Letters, digits, dots, dashes, underscores.')
    name = fields.Char('Label', help='Plain words shown in Odoo.')
    value = fields.Text()
    owner_only = fields.Boolean('Owner only', help='Only the Owner and administrators can see this setting.')
    read_group_ids = fields.Many2many('res.groups', 'fs_crew_app_setting_read_rel', 'setting_id', 'group_id', 'Who can see it',
                                      help='Empty means everyone signed in (unless Owner only).')
    write_group_ids = fields.Many2many('res.groups', 'fs_crew_app_setting_write_rel', 'setting_id', 'group_id', 'Who can change it',
                                       help='Empty means the Owner only. The Owner and administrators can always change it.')
    company_id = fields.Many2one('res.company', help='Empty: the rules for every company (the template).')
    module = fields.Char('Added by', readonly=True)

    _key_company_unique = models.UniqueIndex('(key, COALESCE(company_id, 0))', 'This setting already exists for this company.')

    @api.constrains('key')
    def _check_key(self):
        import re
        for rec in self:
            if not re.fullmatch(r'[A-Za-z0-9_.\-]{1,100}', rec.key or ''):
                raise UserError(self.env._('A setting key may only use letters, digits, dots, dashes and underscores.'))

    def _is_boss(self):
        user = self.env.user
        return user.has_group('fs_crew.group_owner') or user.has_group('base.group_system')

    def _can_read(self):
        self.ensure_one()
        if self._is_boss():
            return True
        if self.owner_only:
            return False
        return not self.read_group_ids or bool(self.read_group_ids & self.env.user.all_group_ids)

    def _can_write(self):
        self.ensure_one()
        if self._is_boss():
            return True
        if self.owner_only:
            return False
        return bool(self.write_group_ids & self.env.user.all_group_ids)

    @api.model
    def _rows(self):
        """This company's setting for each key, else the template."""
        rows = self.sudo().search([('company_id', 'in', [False, self.env.company.id])], order='key, company_id')
        by_key = {}
        for r in rows:
            if r.key not in by_key or r.company_id:
                by_key[r.key] = r
        return by_key

    @api.model
    def fs_crew_settings(self):
        """Every setting this person may see on their company: {key: value} (value is text, or None if never set)."""
        return {k: (r.value if r.value is not False else None) for k, r in self._rows().items() if r._can_read()}

    @api.model
    def fs_crew_save_setting(self, key, value, request_id=None):
        """Saves one setting on the signed-in person's company if they may change it. A key nobody registered can be
        made by the Owner only (it starts with the default rules). Returns {key, value}."""
        if request_id:
            return self.env['fs_crew.request.once']._run_once(request_id, 'save_setting', lambda: self.fs_crew_save_setting(key, value))
        key = (key or '').strip()
        if value is not None and not isinstance(value, str):
            raise UserError(self.env._('A setting value must be text.'))
        row = self._rows().get(key)
        if not row:
            if not self._is_boss():
                raise AccessError(self.env._('Only an Owner can add a new setting.'))
            row = self.sudo().create({'key': key, 'company_id': self.env.company.id})
        if not row._can_write():
            raise AccessError(self.env._('You cannot change this setting.'))
        if not row.company_id:
            row = row.sudo().copy({'key': row.key, 'company_id': self.env.company.id, 'module': row.module})
        row.sudo().value = value if value is not None else False
        return {'key': key, 'value': value}

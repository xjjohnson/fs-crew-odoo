import psycopg2

from odoo import api, fields, models
from odoo.exceptions import UserError


class FsCrewAppIdMixin(models.AbstractModel):
    """A unique id the phone app puts on a record it creates, so sending the same thing twice never makes two."""
    _name = 'fs_crew.app.id.mixin'
    _description = 'FS Crew app id'

    fs_crew_app_id = fields.Char('App id', copy=False, index='btree_not_null', help='Set by the phone app. Never reused.')

    _fs_crew_app_id_unique = models.Constraint('UNIQUE(fs_crew_app_id)', 'This app id is already used by another record.')

    @api.model
    def fs_crew_find(self, app_id):
        """The id of the record with this app id, or False."""
        app_id = (app_id or '').strip()
        if not app_id:
            return False
        return self.with_context(active_test=False).search([('fs_crew_app_id', '=', app_id)], limit=1).id or False

    @api.model
    def fs_crew_create_once(self, app_id, vals):
        """Creates the record unless one with this app id already exists. Safe to repeat and safe when
        two phones send at the same moment. Returns {'id': ..., 'created': bool}."""
        app_id = (app_id or '').strip()
        if not app_id:
            raise UserError(self.env._('An app id is needed.'))
        found = self.fs_crew_find(app_id)
        if found:
            return {'id': found, 'created': False}
        try:
            with self.env.cr.savepoint():
                rec = self.create(dict(vals, fs_crew_app_id=app_id))
        except psycopg2.errors.UniqueViolation:
            found = self.fs_crew_find(app_id)
            if not found:
                raise
            return {'id': found, 'created': False}
        return {'id': rec.id, 'created': True}


class FsmOrder(models.Model):
    _name = 'fsm.order'
    _inherit = ['fsm.order', 'fs_crew.app.id.mixin']


class FsmEquipment(models.Model):
    _name = 'fsm.equipment'
    _inherit = ['fsm.equipment', 'fs_crew.app.id.mixin']

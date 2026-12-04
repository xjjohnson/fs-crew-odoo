import json
from datetime import timedelta

import psycopg2

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

KEEP_DAYS = 30


class FsCrewRequestOnce(models.Model):
    """Remembers each request id an app sent, with the answer it got, so a repeated call (the phone's offline
    queue resending after a lost reply) gets the first answer back and does nothing more. Kept for 30 days.

    Any FS Crew call can use it: wrap the work in `self.env['fs_crew.request.once']._run_once(request_id, what, fn)`.
    Not tied to Field Service (unlike the app id on jobs and equipment)."""
    _name = 'fs_crew.request.once'
    _description = 'FS Crew request already done'
    _order = 'id desc'

    name = fields.Char('Request id', required=True, readonly=True, index=True)
    what = fields.Char('Call', required=True, readonly=True, help='Which call the id was used for.')
    user_id = fields.Many2one('res.users', 'Sent by', required=True, readonly=True, ondelete='cascade')
    result = fields.Text('Answer', readonly=True)

    _name_unique = models.Constraint('UNIQUE(name)', 'This request id was already used.')

    @api.model
    def _run_once(self, request_id, what, fn):
        """Runs fn() the first time this request id is seen and remembers its (JSON-able) answer. A repeat returns
        the remembered answer without running fn again. Two sends at the same moment: the second waits for the
        first and gets its answer. If fn fails, nothing is remembered, so a later retry runs it again."""
        request_id = (request_id or '').strip()
        if not request_id:
            raise UserError(self.env._('A request id is needed.'))
        if len(request_id) > 200:
            raise UserError(self.env._('The request id is too long.'))
        done = self._find(request_id, what)
        if done is not None:
            return done
        try:
            with self.env.cr.savepoint():
                row = self.sudo().create({'name': request_id, 'what': what, 'user_id': self.env.uid})
        except psycopg2.errors.UniqueViolation:
            done = self._find(request_id, what)
            if done is None:
                raise
            return done
        out = fn()
        row.result = json.dumps(out)
        return out

    @api.model
    def _find(self, request_id, what):
        row = self.sudo().search([('name', '=', request_id)], limit=1)
        if not row:
            return None
        if row.what != what or row.user_id.id != self.env.uid:
            raise UserError(self.env._('This request id was already used for something else.'))
        return json.loads(row.result) if row.result else None

    @api.model
    def fs_crew_create_once(self, request_id, model, vals):
        """For records that have no call of their own: creates one `model` record from `vals` as the signed-in user
        (their normal Odoo rights apply). Repeats return the first record. Returns {'id', 'created'}.
        Only FS Crew models (fs_crew.*) can be made this way."""
        if not isinstance(model, str) or not model.startswith('fs_crew.') or model not in self.env:
            raise AccessError(self.env._('Records of this kind cannot be made here.'))
        state = {'created': False}

        def make():
            state['created'] = True
            return {'id': self.env[model].create(vals or {}).id}

        out = self._run_once(request_id, 'create:' + model, make)
        return {'id': out['id'], 'created': state['created']}

    @api.model
    def _cron_clean(self):
        self.sudo().search([('create_date', '<', fields.Datetime.now() - timedelta(days=KEEP_DAYS))]).unlink()

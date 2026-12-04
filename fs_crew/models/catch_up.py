import re

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import html2plaintext

OFFER_PREFIX = 'Offer repair'
REF = re.compile(r'johnsons-repair:([^:\s]+):([^:\s]+)')


class FsCrewCatchUp(models.TransientModel):
    """Admin button "Bring older records up to date". It never runs by itself. It first shows how many older
    to-dos from the phone app it would turn into real records, and does nothing until it is pressed. The old
    to-dos are left exactly as they are (nothing is edited or deleted), and pressing it again never makes doubles."""
    _name = 'fs_crew.catch.up'
    _description = 'FS Crew: bring older records up to date'

    offers_count = fields.Integer('Repair offers to bring over', readonly=True)
    result = fields.Text(readonly=True)

    def _require_admin(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only an Odoo administrator can do this.'))

    @api.model
    def _legacy(self, prefix):
        return self.env['mail.activity'].sudo().search([('res_model', '=', 'res.partner'), ('summary', '=like', prefix + '%')])

    @api.model
    def _offers_todo(self):
        Offer = self.env['fs_crew.repair.offer'].sudo()
        out = self.env['mail.activity']
        for act in self._legacy(OFFER_PREFIX):
            ref = REF.search(html2plaintext(act.note or ''))
            if ref and not Offer.search_count([('job_ref', '=', ref.group(1)), ('repair_ref', '=', ref.group(2))]):
                out |= act
        return out

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.user.has_group('base.group_system'):
            res['offers_count'] = len(self._offers_todo())
        return res

    def action_run(self):
        """Brings the counted records over. Needs a click on the button, and an administrator."""
        self._require_admin()
        made_offers = 0
        Offer = self.env['fs_crew.repair.offer'].sudo()
        for act in self._offers_todo():
            ref = REF.search(html2plaintext(act.note or ''))
            label = re.sub(r'^%s:?\s*' % OFFER_PREFIX, '', act.summary or '').strip()
            where = ''
            m = re.match(r'^(.*?)\s*\(([^()]*)\)\s*$', label)
            if m:
                label, where = m.group(1), m.group(2)
            r = Offer.fs_crew_offer_once(ref.group(1), ref.group(2),
                                         {'name': label or self.env._('Repair'), 'where': where, 'partner_id': act.res_id, 'due_date': act.date_deadline})
            made_offers += 1 if r['created'] else 0
        self.write({'offers_count': len(self._offers_todo()),
                    'result': self.env._('Brought over %(o)s repair offers. The older to-dos were not changed.', o=made_offers)})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

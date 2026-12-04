import re

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools import html2plaintext

PARTS_PREFIX = 'Parts request'
OFFER_PREFIX = 'Offer repair'
LINE = re.compile(r'^\s*(\d+(?:\.\d+)?)\s*x\s*(.+?)\s*$', re.I)
REF = re.compile(r'johnsons-repair:([^:\s]+):([^:\s]+)')


class FsCrewCatchUp(models.TransientModel):
    """Admin button "Bring older records up to date". It never runs by itself. It first shows how many older
    to-dos from the phone app it would turn into real records, and does nothing until it is pressed. The old
    to-dos are left exactly as they are (nothing is edited or deleted), and pressing it again never makes doubles."""
    _name = 'fs_crew.catch.up'
    _description = 'FS Crew: bring older records up to date'

    parts_count = fields.Integer('Parts requests to bring over', readonly=True)
    offers_count = fields.Integer('Repair offers to bring over', readonly=True)
    result = fields.Text(readonly=True)

    def _require_admin(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only an Odoo administrator can do this.'))

    @api.model
    def _legacy(self, prefix):
        return self.env['mail.activity'].sudo().search([('res_model', '=', 'res.partner'), ('summary', '=like', prefix + '%')])

    @api.model
    def _parts_todo(self):
        """Open to-dos that look like a parts request and are not brought over yet."""
        Req = self.env['fs_crew.parts.request'].sudo()
        out = self.env['mail.activity']
        for act in self._legacy(PARTS_PREFIX):
            if self._parse_lines(act) and not Req.search_count([('app_id', '=', 'legacy-activity-%d' % act.id)]):
                out |= act
        return out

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
    def _parse_lines(self, act):
        lines = []
        for raw in html2plaintext(act.note or '').splitlines():
            m = LINE.match(raw)
            if m:
                lines.append({'name': m.group(2), 'qty': float(m.group(1))})
        return lines

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.user.has_group('base.group_system'):
            res['parts_count'] = len(self._parts_todo())
            res['offers_count'] = len(self._offers_todo())
        return res

    def action_run(self):
        """Brings the counted records over. Needs a click on the button, and an administrator."""
        self._require_admin()
        made_parts = made_offers = 0
        Req, Offer = self.env['fs_crew.parts.request'].sudo(), self.env['fs_crew.repair.offer'].sudo()
        for act in self._parts_todo():
            r = Req.fs_crew_create_once('legacy-activity-%d' % act.id,
                                        {'partner_id': act.res_id, 'needed_by': act.date_deadline, 'note': self.env._('Brought over from an older to-do.')},
                                        self._parse_lines(act))
            made_parts += 1 if r['created'] else 0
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
        self.write({'parts_count': len(self._parts_todo()), 'offers_count': len(self._offers_todo()),
                    'result': self.env._('Brought over %(p)s parts requests and %(o)s repair offers. The older to-dos were not changed.', p=made_parts, o=made_offers)})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id, 'view_mode': 'form', 'target': 'new'}

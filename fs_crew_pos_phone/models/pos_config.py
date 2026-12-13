import re

from odoo import models

NEEDED_DIGITS = 10


def phone_key(text):
    """The last 10 digits of a phone number, or '' when it is too short to trust."""
    digits = re.sub(r'\D', '', text or '')
    return digits[-NEEDED_DIGITS:] if len(digits) >= NEEDED_DIGITS else ''


class PosConfig(models.Model):
    _inherit = 'pos.config'

    def _fs_crew_partner_for_phone(self, phone):
        """The one customer whose phone ends with the same 10 digits, else an empty record.
        Spaces, dashes, brackets and a leading +1 do not matter. Two matches count as no match."""
        self.ensure_one()
        key = phone_key(phone)
        if not key:
            return self.env['res.partner']
        self.env['res.partner'].flush_model(['active', 'phone', 'company_id'])
        self.env.cr.execute(
            """SELECT id FROM res_partner
                WHERE active AND right(regexp_replace(coalesce(phone, ''), '\\D', '', 'g'), %s) = %s
                  AND (company_id IS NULL OR company_id = %s)
                LIMIT 2""",
            (NEEDED_DIGITS, key, self.company_id.id),
        )
        ids = [r[0] for r in self.env.cr.fetchall()]
        return self.env['res.partner'].sudo().browse(ids) if len(ids) == 1 else self.env['res.partner']

    def _fs_crew_register_is_open(self):
        """A customer can only be put on an order while this register has an open session."""
        self.ensure_one()
        return bool(self.sudo().current_session_id)

    def fs_crew_phone_lookup(self, device_uuid, phone):
        """Called by the customer display. Tells the register which customer to put on the open order.
        Returns {'found': bool, 'first_name': str}; never creates or changes a customer."""
        self.ensure_one()
        if not self._fs_crew_register_is_open():
            return {'found': False}
        partner = self._fs_crew_partner_for_phone(phone)
        if not partner:
            return {'found': False}
        self._notify('FS_CREW_CUSTOMER_PHONE', {'partner_id': partner.id, 'device_uuid': device_uuid})
        return {'found': True, 'first_name': (partner.name or '').split(' ')[0]}

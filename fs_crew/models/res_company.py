import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    fs_crew_cashtag = fields.Char('Cash App $cashtag')
    fs_crew_venmo = fields.Char('Venmo username')
    fs_crew_zelle = fields.Char('Zelle email or phone')
    fs_crew_review_url = fields.Char('Review link')
    fs_crew_text_on_my_way = fields.Text('Text: on my way')
    fs_crew_text_eta = fields.Text('Text: arrival time')
    fs_crew_text_confirm = fields.Text('Text: appointment confirmation')
    fs_crew_text_review = fields.Text('Text: ask for a review')
    fs_crew_plan_heading = fields.Char('Ticket heading: plan')
    fs_crew_payments_heading = fields.Char('Ticket heading: payments')
    fs_crew_customer_types = fields.Text('Customer types', help='One per line, in order. Each is a tag on the customer in Odoo.')
    fs_crew_use_odoo_logo = fields.Boolean('Use the Odoo company logo in the app')
    fs_crew_industry = fields.Selection([('garage_doors', 'Garage doors'), ('other', 'Other')], 'Industry',
                                        help='Which tool packs the app turns on. Blank means the app asks.')
    fs_crew_discount_presets = fields.Char('Discount presets (%)', help='Quick discounts offered on a ticket, as percentages separated by commas, for example 5, 10, 15.')
    fs_crew_reminders_on = fields.Boolean('Nightly reminders', help='Odoo makes to-dos each night. Nothing is texted or emailed to customers.')
    fs_crew_followup_months = fields.Integer('Follow up after (months)', default=0, help='A to-do to call the customer this many months after an invoice. 0 means none.')
    fs_crew_warranty_notice_days = fields.Integer('Warranty notice (days)', default=30, help='A to-do this many days before a warranty ends. 0 means none.')
    fs_crew_reminder_user_id = fields.Many2one('res.users', 'Reminders go to', help='Who gets the to-dos. Blank means the first Owner, then the Odoo administrator.')

    @api.constrains('fs_crew_followup_months', 'fs_crew_warranty_notice_days')
    def _check_reminder_numbers(self):
        for c in self:
            if c.fs_crew_followup_months < 0 or c.fs_crew_warranty_notice_days < 0:
                raise ValidationError(self.env._('Reminder lengths cannot be negative.'))

    @api.constrains('fs_crew_discount_presets')
    def _check_discount_presets(self):
        for c in self:
            if c.fs_crew_discount_presets and self._parse_presets(c.fs_crew_discount_presets) is None:
                raise ValidationError(self.env._('Discount presets must be numbers from 1 to 100 separated by commas, for example 5, 10, 15.'))

    @api.model
    def _parse_presets(self, text):
        """List of numbers, or None if the text is not a clean list of percentages."""
        out = []
        for part in (text or '').replace(';', ',').split(','):
            part = part.strip().rstrip('%').strip()
            if not part:
                continue
            try:
                v = float(part)
            except ValueError:
                return None
            if not 0 < v <= 100:
                return None
            out.append(int(v) if v == int(v) else v)
        return out

    @api.constrains('fs_crew_review_url')
    def _check_review_url(self):
        for c in self:
            u = (c.fs_crew_review_url or '').strip()
            if u and not re.match(r'^https?://\S+$', u):
                raise ValidationError(self.env._('The review link must start with http:// or https://'))

    @api.constrains('fs_crew_cashtag', 'fs_crew_venmo')
    def _check_handles(self):
        for c in self:
            for label, v in (('Cash App', c.fs_crew_cashtag), ('Venmo', c.fs_crew_venmo)):
                if v and re.search(r'\s', v.strip()):
                    raise ValidationError(self.env._('%s name cannot contain spaces.', label))

    @api.model
    def fs_crew_business(self):
        """Business details for the phone app, from the user's own company. Same names as the app uses."""
        c = self.env.company.sudo()
        return {
            'name': c.name or '',
            'phone': c.phone or '',
            'cashtag': c.fs_crew_cashtag or '',
            'venmo': c.fs_crew_venmo or '',
            'zelle': c.fs_crew_zelle or '',
            'reviewUrl': c.fs_crew_review_url or '',
            'textOnMyWay': c.fs_crew_text_on_my_way or '',
            'textEta': c.fs_crew_text_eta or '',
            'textConfirm': c.fs_crew_text_confirm or '',
            'textReview': c.fs_crew_text_review or '',
            'planHeading': c.fs_crew_plan_heading or '',
            'paymentsHeading': c.fs_crew_payments_heading or '',
            'customerTypes': [t.strip() for t in (c.fs_crew_customer_types or '').splitlines() if t.strip()],
            'useOdooLogo': bool(c.fs_crew_use_odoo_logo),
            'industry': c.fs_crew_industry or '',
            'discountPresets': self._parse_presets(c.fs_crew_discount_presets) or [],
            'remindersOn': bool(c.fs_crew_reminders_on),
            'followUpMonths': c.fs_crew_followup_months or 0,
            'warrantyNoticeDays': c.fs_crew_warranty_notice_days or 0,
        }

    # app name -> company field, for the owner's own save call
    _FS_CREW_SAVE = {
        'cashtag': 'fs_crew_cashtag', 'venmo': 'fs_crew_venmo', 'zelle': 'fs_crew_zelle', 'reviewUrl': 'fs_crew_review_url',
        'textOnMyWay': 'fs_crew_text_on_my_way', 'textEta': 'fs_crew_text_eta', 'textConfirm': 'fs_crew_text_confirm',
        'textReview': 'fs_crew_text_review', 'planHeading': 'fs_crew_plan_heading', 'paymentsHeading': 'fs_crew_payments_heading',
        'customerTypes': 'fs_crew_customer_types', 'useOdooLogo': 'fs_crew_use_odoo_logo', 'industry': 'fs_crew_industry',
        'discountPresets': 'fs_crew_discount_presets', 'remindersOn': 'fs_crew_reminders_on',
        'followUpMonths': 'fs_crew_followup_months', 'warrantyNoticeDays': 'fs_crew_warranty_notice_days',
    }

    @api.model
    def fs_crew_save_business(self, values):
        """Lets an Owner change the FS Crew business settings without being an Odoo administrator.
        Only the settings listed in _FS_CREW_SAVE can be changed (never the company name, address or anything else),
        and only on the user's own company. `values` uses the app's names, the same as fs_crew_business()."""
        user = self.env.user
        if not (user.has_group('fs_crew.group_owner') or user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an Owner can change the business settings.'))
        unknown = sorted(set(values or {}) - set(self._FS_CREW_SAVE))
        if unknown:
            raise UserError(self.env._('These settings cannot be changed here: %s', ', '.join(unknown)))
        vals = {}
        for key, field in self._FS_CREW_SAVE.items():
            if key not in (values or {}):
                continue
            v = values[key]
            if key == 'customerTypes' and isinstance(v, (list, tuple)):
                v = '\n'.join(str(x).strip() for x in v if str(x).strip())
            elif key == 'discountPresets' and isinstance(v, (list, tuple)):
                v = ', '.join(str(x) for x in v)
            if self._fields[field].type == 'selection' and not v:
                v = False
            vals[field] = v
        if vals:
            self.env.company.sudo().write(vals)
        return self.fs_crew_business()

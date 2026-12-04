import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError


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
        }

from odoo import api, fields, models

# wizard field -> app name used by fs_crew_business() / fs_crew_save_business()
FIELD_TO_KEY = {
    'cashtag': 'cashtag', 'venmo': 'venmo', 'zelle': 'zelle', 'review_url': 'reviewUrl',
    'text_on_my_way': 'textOnMyWay', 'text_eta': 'textEta', 'text_confirm': 'textConfirm', 'text_review': 'textReview',
    'plan_heading': 'planHeading', 'payments_heading': 'paymentsHeading', 'customer_types': 'customerTypes',
    'industry': 'industry', 'discount_presets': 'discountPresets', 'reminders_on': 'remindersOn',
    'followup_months': 'followUpMonths', 'warranty_notice_days': 'warrantyNoticeDays', 'use_odoo_logo': 'useOdooLogo',
}


class FsCrewBusinessSettings(models.TransientModel):
    """The business settings page for Owners. An Owner is not an Odoo administrator, so this page reads and
    saves through fs_crew_save_business, which allows only these settings and only for the Owner's own company."""
    _name = 'fs_crew.business.settings'
    _description = 'FS Crew business settings (Owner page)'

    cashtag = fields.Char('Cash App $cashtag')
    venmo = fields.Char('Venmo username')
    zelle = fields.Char('Zelle email or phone')
    review_url = fields.Char('Review link')
    text_on_my_way = fields.Text('Text: on my way')
    text_eta = fields.Text('Text: arrival time')
    text_confirm = fields.Text('Text: appointment confirmation')
    text_review = fields.Text('Text: ask for a review')
    plan_heading = fields.Char('Ticket heading: plan')
    payments_heading = fields.Char('Ticket heading: payments')
    customer_types = fields.Text('Customer types', help='One per line, in order.')
    industry = fields.Selection([('garage_doors', 'Garage doors'), ('other', 'Other')], 'Industry')
    discount_presets = fields.Char('Discount presets (%)', help='For example 5, 10, 15.')
    reminders_on = fields.Boolean('Make to-dos each night')
    followup_months = fields.Integer('Follow up after (months)')
    warranty_notice_days = fields.Integer('Warranty notice (days)')
    use_odoo_logo = fields.Boolean('Use the Odoo company logo in the app')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        business = self.env['res.company'].fs_crew_business()
        for field, key in FIELD_TO_KEY.items():
            if field in fields_list:
                v = business.get(key)
                if key == 'customerTypes':
                    v = '\n'.join(v or [])
                elif key == 'discountPresets':
                    v = ', '.join(str(x) for x in (v or []))
                res[field] = v or False if isinstance(v, str) else v
        return res

    def action_save(self):
        self.ensure_one()
        values = {}
        for field, key in FIELD_TO_KEY.items():
            v = self[field]
            if key == 'customerTypes':
                v = [t for t in (v or '').splitlines()]
            values[key] = v
        self.env['res.company'].fs_crew_save_business(values)
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'title': self.env._('Saved'), 'message': self.env._('Business settings saved.'), 'type': 'success',
                           'next': {'type': 'ir.actions.act_window_close'}}}

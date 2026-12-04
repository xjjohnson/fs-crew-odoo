from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class FsCrewReminder(models.AbstractModel):
    _inherit = 'fs_crew.reminder'

    @api.model
    def _source_extras(self, company):
        return super()._source_extras(company) + self._warranties(company)

    @api.model
    def _warranties(self, company):
        """A to-do on the equipment before its warranty ends. Only equipment ending within the notice days."""
        days = company.fs_crew_warranty_notice_days
        if days <= 0:
            return 0
        made = 0
        for item in self.env['fsm.equipment'].sudo().with_company(company).fs_crew_warranties_ending(days):
            equip = self.env['fsm.equipment'].sudo().browse(item['id'])
            for label, end in (('parts', item['parts_end']), ('labor', item['labor_end'])):
                if not end:
                    continue
                end_date = fields.Date.from_string(end)
                today = fields.Date.context_today(self)
                if not today <= end_date <= today + relativedelta(days=days):
                    continue
                if self._todo(company, equip, 'warranty_' + label, end,
                              self.env._('Warranty ending: %s', equip.display_name),
                              self.env._('The %(kind)s warranty ends on %(date)s.', kind=label, date=end),
                              deadline=end_date):
                    made += 1
        return made

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class FsmEquipment(models.Model):
    _inherit = 'fsm.equipment'

    fs_crew_warranty_start = fields.Date('Warranty starts', tracking=True, help='Usually the day it was sold or installed.')
    fs_crew_parts_months = fields.Integer('Parts warranty (months)', help='0 means no parts warranty.')
    fs_crew_labor_days = fields.Integer('Labor warranty (days)', help='0 means no labor warranty.')
    fs_crew_parts_end = fields.Date('Parts warranty ends', compute='_compute_fs_crew_ends', store=True, readonly=False, index=True)
    fs_crew_labor_end = fields.Date('Labor warranty ends', compute='_compute_fs_crew_ends', store=True, readonly=False, index=True)
    fs_crew_warranty_source = fields.Char('Warranty from', help='For example the invoice number it was sold on.')

    _fs_crew_warranty_len = models.Constraint(
        'CHECK(COALESCE(fs_crew_parts_months, 0) >= 0 AND COALESCE(fs_crew_labor_days, 0) >= 0)',
        'Warranty lengths cannot be negative.')

    @api.depends('fs_crew_warranty_start', 'fs_crew_parts_months', 'fs_crew_labor_days')
    def _compute_fs_crew_ends(self):
        for rec in self:
            start = rec.fs_crew_warranty_start
            rec.fs_crew_parts_end = start + relativedelta(months=rec.fs_crew_parts_months) if start and rec.fs_crew_parts_months > 0 else False
            rec.fs_crew_labor_end = start + relativedelta(days=rec.fs_crew_labor_days) if start and rec.fs_crew_labor_days > 0 else False

    @api.model
    def fs_crew_warranties_ending(self, days=30):
        """Equipment whose parts or labor warranty ends from today up to `days` from now, soonest first.
        Read-only; the nightly reminders and reports use it."""
        today = fields.Date.context_today(self)
        limit = today + relativedelta(days=int(days))
        recs = self.search(['|',
                            '&', ('fs_crew_parts_end', '>=', today), ('fs_crew_parts_end', '<=', limit),
                            '&', ('fs_crew_labor_end', '>=', today), ('fs_crew_labor_end', '<=', limit)])
        out = []
        for rec in recs:
            ends = [d for d in (rec.fs_crew_parts_end, rec.fs_crew_labor_end) if d and today <= d <= limit]
            out.append({'id': rec.id, 'name': rec.display_name, 'ends': min(ends).isoformat(),
                        'parts_end': rec.fs_crew_parts_end and rec.fs_crew_parts_end.isoformat() or False,
                        'labor_end': rec.fs_crew_labor_end and rec.fs_crew_labor_end.isoformat() or False})
        return sorted(out, key=lambda r: r['ends'])

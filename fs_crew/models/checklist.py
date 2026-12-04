import re

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from ..default_checklist import MAKERS, RATINGS, SCALES, SECTIONS

SECTION_NAMES = [('door', 'Garage door'), ('motor', 'Opener'), ('ul', 'Gate: UL 325'), ('slide', 'Gate: slide'),
                 ('swing', 'Gate: swing'), ('astm', 'Gate: ASTM F2200')]
SCALE_NAMES = [('condition', 'Good / Fair / Poor / Safety risk / N/A'), ('gfp', 'Good / Fair / Poor'),
               ('compliance', 'Compliant / Non-compliant / N/A'), ('passfail', 'Pass / Fail / N/A')]


class FsCrewChecklistItem(models.Model):
    """One line of the inspection checklist. The code is what the phone saves answers under, so it never changes
    after the line is made. Everything else (label, order, who may work on it) the owner can edit."""
    _name = 'fs_crew.checklist.item'
    _description = 'FS Crew inspection checklist item'
    _order = 'section, sequence, id'

    section = fields.Selection(SECTION_NAMES, required=True, index=True)
    code = fields.Char('Code', required=True, help='What the app saves answers under. Lower-case letters, numbers and dashes. Never changes after the line is made.')
    name = fields.Char('What the tech checks', required=True, translate=False)
    scale = fields.Selection(SCALE_NAMES, required=True, default='condition',
                             help='The answers offered. Changing it later does not change answers already saved.')
    pro = fields.Boolean('Trained techs only', help='Working on it means being near spring tension.')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _code_unique = models.Constraint('UNIQUE(section, code)', 'This code is already used in that part of the checklist.')

    @api.constrains('code')
    def _check_code(self):
        for rec in self:
            if not re.match(r'^[a-z0-9][a-z0-9-]*$', rec.code or ''):
                raise ValidationError(self.env._('The code can use only lower-case letters, numbers and dashes.'))

    def write(self, vals):
        for k in ('code', 'section'):
            if k in vals and any(rec[k] != vals[k] for rec in self):
                raise UserError(self.env._('The code and the part of the checklist cannot change after a line is made, because answers are saved under them. Hide this line and add a new one.'))
        return super().write(vals)

    @api.model
    def fs_crew_fill_standard(self):
        """Owner or administrator: puts the standard checklist (the one built into the app) into any part that is
        still empty. Parts that already have lines are left exactly as they are. Returns how many lines it added."""
        user = self.env.user
        if not (user.has_group('fs_crew.group_owner') or user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an Owner can do this.'))
        added = 0
        Item, Maker = self.sudo().with_context(active_test=False), self.env['fs_crew.checklist.maker'].sudo().with_context(active_test=False)
        for section, items in SECTIONS:
            if Item.search_count([('section', '=', section)]):
                continue
            for n, (code, label, scale, pro) in enumerate(items):
                Item.create({'section': section, 'code': code, 'name': label, 'scale': scale, 'pro': pro, 'sequence': (n + 1) * 10})
                added += 1
        for kind, names in MAKERS:
            if Maker.search_count([('kind', '=', kind)]):
                continue
            for n, name in enumerate(names):
                Maker.create({'kind': kind, 'name': name, 'sequence': (n + 1) * 10})
                added += 1
        return added

    @api.model
    def fs_crew_checklist(self):
        """The checklist for the app, in the app's own shape. A part with no lines is left out, and the app keeps
        using its built-in list for it. Any signed-in user."""
        out = {}
        items = self.sudo().search([])
        for section, _label in SECTION_NAMES:
            rows = items.filtered(lambda r, s=section: r.section == s)
            if rows:
                out[section] = [dict(id=r.code, label=r.name, scale=r.scale, **({'pro': True} if r.pro else {})) for r in rows]
        makers = self.env['fs_crew.checklist.maker'].sudo().search([])
        for kind, key in (('door', 'doorMakers'), ('motor', 'motorMakers')):
            names = makers.filtered(lambda m, k=kind: m.kind == k).mapped('name')
            if names:
                out[key] = names
        ratings = self.env['fs_crew.checklist.rating'].sudo().search([])
        out['points'] = {r.key: r.points for r in ratings}
        out['ratingLabels'] = {r.key: r.name for r in ratings}
        out['scales'] = SCALES
        return out


class FsCrewChecklistMaker(models.Model):
    _name = 'fs_crew.checklist.maker'
    _description = 'FS Crew checklist maker'
    _order = 'kind, sequence, id'

    kind = fields.Selection([('door', 'Door maker'), ('motor', 'Opener maker')], required=True)
    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    _name_unique = models.Constraint('UNIQUE(kind, name)', 'That maker is already in the list.')


class FsCrewChecklistRating(models.Model):
    """What each answer is called and how many points it is worth in the score. The answers themselves are fixed."""
    _name = 'fs_crew.checklist.rating'
    _description = 'FS Crew checklist answer'
    _order = 'id'

    key = fields.Selection([(k, label) for k, label, _p in RATINGS], required=True, readonly=True)
    name = fields.Char('Shown as', required=True)
    points = fields.Integer('Points', help='Points toward the score. N/A does not count either way.')

    _key_unique = models.Constraint('UNIQUE(key)', 'Each answer exists once.')
    _points_range = models.Constraint('CHECK(points >= 0 AND points <= 10)', 'Points must be from 0 to 10.')

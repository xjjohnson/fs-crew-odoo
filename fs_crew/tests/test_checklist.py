from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'fs_crew')
class TestChecklist(TransactionCase):

    def setUp(self):
        super().setUp()
        mk = lambda xml, login: self.env['res.users'].create({'name': login, 'login': login, 'group_ids': [(6, 0, [self.env.ref(xml).id])]})
        self.owner = mk('fs_crew.group_owner', 'owner@example.com')
        self.tech = mk('fs_crew.group_tech', 'tech@example.com')
        self.Item = self.env['fs_crew.checklist.item']

    def test_nothing_until_filled_and_app_keeps_its_own(self):
        out = self.Item.with_user(self.tech).fs_crew_checklist()
        for k in ('door', 'motor', 'ul', 'slide', 'swing', 'astm', 'doorMakers', 'motorMakers'):
            self.assertNotIn(k, out)
        self.assertEqual(out['points']['good'], 2)  # the nine answers are always there
        self.assertEqual(len(out['ratingLabels']), 9)

    def test_fill_standard_matches_the_app_and_is_safe_to_repeat(self):
        added = self.Item.with_user(self.owner).fs_crew_fill_standard()
        self.assertEqual(added, 45 + 17)
        out = self.Item.with_user(self.tech).fs_crew_checklist()
        self.assertEqual([len(out[k]) for k in ('door', 'motor', 'ul', 'slide', 'swing', 'astm')], [18, 9, 4, 5, 2, 7])
        self.assertEqual(out['door'][1], {'id': 'balance', 'label': 'Spring balance', 'scale': 'condition', 'pro': True})
        self.assertEqual(out['doorMakers'][0], 'Clopay')
        self.assertEqual(self.Item.with_user(self.owner).fs_crew_fill_standard(), 0)

    def test_fill_standard_leaves_a_part_that_has_lines(self):
        self.Item.with_user(self.owner).create({'section': 'door', 'code': 'my-item', 'name': 'Mine', 'scale': 'gfp'})
        self.Item.with_user(self.owner).fs_crew_fill_standard()
        door = self.Item.search([('section', '=', 'door')])
        self.assertEqual(door.mapped('code'), ['my-item'])
        self.assertTrue(self.Item.search([('section', '=', 'motor')]))

    def test_owner_edits_tech_cannot(self):
        item = self.Item.with_user(self.owner).create({'section': 'door', 'code': 'x1', 'name': 'One', 'scale': 'gfp'})
        item.with_user(self.owner).name = 'Renamed'
        self.assertEqual(item.name, 'Renamed')
        with self.assertRaises(AccessError):
            item.with_user(self.tech).write({'name': 'Hacked'})
        with self.assertRaises(AccessError):
            self.Item.with_user(self.tech).fs_crew_fill_standard()

    def test_code_and_part_never_change(self):
        item = self.Item.with_user(self.owner).create({'section': 'door', 'code': 'x2', 'name': 'Two', 'scale': 'gfp'})
        with self.assertRaises(UserError):
            item.write({'code': 'x3'})
        with self.assertRaises(UserError):
            item.write({'section': 'motor'})

    def test_bad_and_duplicate_codes_refused(self):
        with self.assertRaises(ValidationError):
            self.Item.create({'section': 'door', 'code': 'Bad Code', 'name': 'x', 'scale': 'gfp'})
        self.Item.create({'section': 'door', 'code': 'dup', 'name': 'x', 'scale': 'gfp'})
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self.Item.create({'section': 'door', 'code': 'dup', 'name': 'y', 'scale': 'gfp'})
        self.Item.create({'section': 'motor', 'code': 'dup', 'name': 'ok in another part', 'scale': 'gfp'})

    def test_hidden_lines_are_not_sent(self):
        item = self.Item.create({'section': 'door', 'code': 'h1', 'name': 'Hide me', 'scale': 'gfp'})
        self.Item.create({'section': 'door', 'code': 'h2', 'name': 'Keep', 'scale': 'gfp'})
        item.active = False
        self.assertEqual([r['id'] for r in self.Item.fs_crew_checklist()['door']], ['h2'])

    def test_points_editable_but_answers_fixed(self):
        Rating = self.env['fs_crew.checklist.rating']
        good = Rating.search([('key', '=', 'good')])
        good.with_user(self.owner).points = 3
        self.assertEqual(self.Item.fs_crew_checklist()['points']['good'], 3)
        with self.assertRaises(AccessError):
            Rating.with_user(self.owner).create({'key': 'pass', 'name': 'x', 'points': 1})
        with self.assertRaises(AccessError):
            good.with_user(self.tech).points = 9

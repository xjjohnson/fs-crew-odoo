from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'fs_crew')
class TestOwnerSettings(TransactionCase):

    def _user(self, group_xmlid, login):
        return self.env['res.users'].create({
            'name': login, 'login': login, 'group_ids': [(6, 0, [self.env.ref(group_xmlid).id])]})

    def setUp(self):
        super().setUp()
        self.owner = self._user('fs_crew.group_owner', 'owner@example.com')
        self.tech = self._user('fs_crew.group_tech', 'tech@example.com')

    def test_owner_can_save_without_being_admin(self):
        self.assertFalse(self.owner.has_group('base.group_system'))
        res = self.env['res.company'].with_user(self.owner).fs_crew_save_business({
            'cashtag': '$Johnsons', 'discountPresets': [5, 10], 'customerTypes': ['Homeowner', 'Builder'],
            'industry': 'garage_doors', 'followUpMonths': 6})
        self.assertEqual(res['cashtag'], '$Johnsons')
        self.assertEqual(res['discountPresets'], [5, 10])
        self.assertEqual(res['customerTypes'], ['Homeowner', 'Builder'])
        self.assertEqual(res['industry'], 'garage_doors')
        self.assertEqual(res['followUpMonths'], 6)

    def test_nothing_but_the_listed_settings_can_change(self):
        Company = self.env['res.company'].with_user(self.owner)
        name = self.env.company.name
        with self.assertRaises(UserError):
            Company.fs_crew_save_business({'name': 'Hacked', 'cashtag': '$x'})
        self.assertEqual(self.env.company.name, name)
        with self.assertRaises(AccessError):  # the normal route stays closed to an Owner
            self.env.company.with_user(self.owner).write({'name': 'Hacked'})

    def test_other_roles_cannot_save(self):
        with self.assertRaises(AccessError):
            self.env['res.company'].with_user(self.tech).fs_crew_save_business({'cashtag': '$x'})

    def test_bad_presets_refused(self):
        for bad in ('abc', '0', '150', '5, x'):
            with self.assertRaises(ValidationError, msg=bad):
                self.env.company.fs_crew_discount_presets = bad
        self.env.company.fs_crew_discount_presets = '5, 10%, 12.5'
        self.assertEqual(self.env['res.company'].fs_crew_business()['discountPresets'], [5, 10, 12.5])

    def test_owner_page_reads_and_saves(self):
        self.env.company.sudo().fs_crew_venmo = 'johnsons'
        Page = self.env['fs_crew.business.settings'].with_user(self.owner)
        page = Page.create(Page.default_get(list(Page._fields)))
        self.assertEqual(page.venmo, 'johnsons')
        page.venmo = 'johnsons2'
        page.discount_presets = '5, 10'
        page.action_save()
        self.assertEqual(self.env.company.sudo().fs_crew_venmo, 'johnsons2')
        self.assertEqual(self.env.company.sudo().fs_crew_discount_presets, '5, 10')

    def test_roles_list_has_plain_text(self):
        roles = self.env['res.groups'].with_user(self.owner).fs_crew_roles()
        keys = [r['key'] for r in roles]
        self.assertLessEqual({'dispatch', 'office', 'owner', 'sales', 'tech', 'warehouse'}, set(keys))
        for r in roles:
            self.assertTrue(r['gives'], r['key'])
        tech = next(r for r in roles if r['key'] == 'tech')
        self.assertTrue(any('Field Service' in a or 'User' in a for a in tech['odooAccess']) or tech['odooAccess'] == [])
        with self.assertRaises(AccessError):
            self.env['res.groups'].with_user(self.tech).fs_crew_roles()

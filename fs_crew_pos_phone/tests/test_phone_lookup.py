from unittest import mock

from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.fs_crew_pos_phone.controllers import main as ctl
from odoo.addons.fs_crew_pos_phone.models.pos_config import phone_key


@tagged('post_install', '-at_install', 'fs_crew')
class TestPhoneKey(TransactionCase):
    def test_formats_give_the_same_key(self):
        for text in ('5551234567', '(555) 123-4567', '+1 555 123 4567', '555.123.4567', '1-555-123-4567'):
            self.assertEqual(phone_key(text), '5551234567', text)

    def test_short_or_empty_gives_no_key(self):
        for text in ('', None, '123456789', 'abc', '+1 555'):
            self.assertEqual(phone_key(text), '', text)


@tagged('post_install', '-at_install', 'fs_crew')
class TestPhoneLookup(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.config = cls.env['pos.config'].create({'name': 'Phone test register'})
        cls.ann = cls.env['res.partner'].create({'name': 'Ann Baker', 'phone': '(555) 123-4567'})

    def _open(self, is_open=True):
        return mock.patch.object(type(self.config), '_fs_crew_register_is_open', lambda s: is_open)

    def test_finds_one_customer_in_any_format(self):
        for typed in ('5551234567', '+1 555 123 4567', '15551234567'):
            self.assertEqual(self.config._fs_crew_partner_for_phone(typed), self.ann, typed)

    def test_no_match_and_too_short(self):
        self.assertFalse(self.config._fs_crew_partner_for_phone('5559999999'))
        self.assertFalse(self.config._fs_crew_partner_for_phone('1234567'))

    def test_two_customers_with_one_number_is_no_match(self):
        self.env['res.partner'].create({'name': 'Bob Baker', 'phone': '555-123-4567'})
        self.assertFalse(self.config._fs_crew_partner_for_phone('5551234567'))

    def test_archived_customer_is_not_matched(self):
        self.ann.active = False
        self.assertFalse(self.config._fs_crew_partner_for_phone('5551234567'))

    def test_other_company_customer_is_not_matched(self):
        other = self.env['res.company'].create({'name': 'Other co'})
        self.ann.company_id = other
        self.assertFalse(self.config._fs_crew_partner_for_phone('5551234567'))

    def test_found_tells_the_register_and_returns_only_first_name(self):
        with self._open(), mock.patch.object(type(self.config), '_notify') as notify:
            res = self.config.fs_crew_phone_lookup('dev1', '5551234567')
        self.assertEqual(res, {'found': True, 'first_name': 'Ann'})
        notify.assert_called_once_with('FS_CREW_CUSTOMER_PHONE', {'partner_id': self.ann.id, 'device_uuid': 'dev1'})

    def test_not_found_sends_nothing(self):
        with self._open(), mock.patch.object(type(self.config), '_notify') as notify:
            res = self.config.fs_crew_phone_lookup('dev1', '5559999999')
        self.assertEqual(res, {'found': False})
        notify.assert_not_called()

    def test_closed_register_sends_nothing(self):
        with self._open(False), mock.patch.object(type(self.config), '_notify') as notify:
            res = self.config.fs_crew_phone_lookup('dev1', '5551234567')
        self.assertEqual(res, {'found': False})
        notify.assert_not_called()

    def test_never_creates_a_customer(self):
        before = self.env['res.partner'].search_count([])
        with self._open(), mock.patch.object(type(self.config), '_notify'):
            self.config.fs_crew_phone_lookup('dev1', '5559999999')
        self.assertEqual(self.env['res.partner'].search_count([]), before)


@tagged('post_install', '-at_install', 'fs_crew')
class TestPhoneRoute(HttpCase):
    def setUp(self):
        super().setUp()
        ctl._recent.clear()
        self.config = self.env['pos.config'].create({'name': 'Phone route register'})
        self.env['res.partner'].create({'name': 'Cy Dale', 'phone': '555 222 3333'})

    def _call(self, **over):
        params = {'config_id': self.config.id, 'device_uuid': 'dev1', 'access_token': self.config.access_token,
                  'phone': '5552223333'}
        params.update(over)
        return self.make_jsonrpc_request('/fs_crew_pos_phone/lookup', params)

    def _open(self):
        return mock.patch.object(type(self.config), '_fs_crew_register_is_open', lambda s: True)

    def test_works_without_signing_in_when_the_token_is_right(self):
        with self._open(), mock.patch.object(type(self.config), '_notify') as notify:
            res = self._call()
        self.assertEqual(res, {'found': True, 'first_name': 'Cy'})
        notify.assert_called_once()

    def test_wrong_token_or_register_finds_nothing(self):
        with self._open(), mock.patch.object(type(self.config), '_notify') as notify:
            self.assertEqual(self._call(access_token='nope'), {'found': False})
            self.assertEqual(self._call(config_id=0), {'found': False})
            self.assertEqual(self._call(config_id='x'), {'found': False})
            self.assertEqual(self._call(access_token=5), {'found': False})
        notify.assert_not_called()

    def test_bad_phone_type_or_length_finds_nothing(self):
        with self._open():
            self.assertEqual(self._call(phone=5552223333), {'found': False})
            self.assertEqual(self._call(phone='5' * 31), {'found': False})

    def test_stops_after_five_tries_a_minute(self):
        with self._open(), mock.patch.object(type(self.config), '_notify'):
            for _i in range(ctl.TRIES):
                self.assertTrue(self._call(phone='5550000000') == {'found': False})
            res = self._call()
        self.assertEqual(res, {'found': False, 'too_many': True})

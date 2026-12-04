import json
from unittest import mock

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.fs_crew.models import push as push_mod


def fake_key():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    pem = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return {'type': 'service_account', 'project_id': 'demo-proj', 'client_email': 'sa@demo-proj.iam.gserviceaccount.com', 'private_key': pem}


class Resp:
    def __init__(self, code=200, body=None, text=''):
        self.status_code, self._body, self.text = code, body or {}, text

    def json(self):
        return self._body


@tagged('post_install', '-at_install', 'fs_crew')
class TestPush(TransactionCase):

    def setUp(self):
        super().setUp()
        push_mod._token_cache.clear()
        self.Push = self.env['fs_crew.push']
        self.Dev = self.env['fs_crew.push.device']
        self.key = fake_key()
        self.params = self.env['ir.config_parameter'].sudo()
        self.user = self.env['res.users'].create({'name': 'T', 'login': 't@example.com', 'group_ids': [(6, 0, [self.env.ref('fs_crew.group_tech').id])]})
        self.other = self.env['res.users'].create({'name': 'O', 'login': 'o@example.com', 'group_ids': [(6, 0, [self.env.ref('fs_crew.group_tech').id])]})

    def _on(self):
        self.params.set_param(push_mod.P_KEY, json.dumps(self.key))
        self.params.set_param(push_mod.P_ON, 'True')

    def _post(self, sent):
        def fake(url, **kw):
            sent.append((url, kw))
            if url == push_mod.TOKEN_URL:
                return Resp(200, {'access_token': 'tok', 'expires_in': 3600})
            return Resp(200, {'name': 'x'})
        return mock.patch('odoo.addons.fs_crew.models.push.requests.post', fake)

    def test_register_moves_and_removes_only_own(self):
        a = self.Dev.with_user(self.user).fs_crew_register_device('tok-1', 'android', 'johnsons')
        b = self.Dev.with_user(self.other).fs_crew_register_device('tok-1')
        self.assertEqual(a['id'], b['id'])
        self.assertEqual(self.Dev.browse(a['id']).user_id, self.other)
        self.Dev.with_user(self.user).fs_crew_unregister_device('tok-1')
        self.assertTrue(self.Dev.browse(a['id']).exists())  # not theirs any more
        self.Dev.with_user(self.other).fs_crew_unregister_device('tok-1')
        self.assertFalse(self.Dev.browse(a['id']).exists())
        with self.assertRaises(UserError):
            self.Dev.with_user(self.user).fs_crew_register_device('')

    def test_devices_are_private(self):
        self.Dev.with_user(self.user).fs_crew_register_device('tok-9')
        with self.assertRaises(AccessError):
            self.Dev.with_user(self.other).search([])

    def test_key_check_is_plain_and_never_echoes(self):
        for bad in ('not json', '{"type": "x"}', json.dumps(dict(self.key, private_key='garbage'))):
            with self.assertRaises(UserError) as cm:
                self.Push._check_key_text(bad)
            self.assertNotIn(self.key['private_key'][:30], str(cm.exception))
        self.assertEqual(self.Push._check_key_text(json.dumps(self.key))['project_id'], 'demo-proj')

    def test_nothing_sent_when_off(self):
        self.Dev.with_user(self.user).fs_crew_register_device('tok-2')
        sent = []
        with self._post(sent):
            self.assertEqual(self.Push.notify_users(self.user, 'Hi'), 0)
        self.assertEqual(sent, [])

    def test_sends_to_that_users_phones_only(self):
        self._on()
        self.Dev.with_user(self.user).fs_crew_register_device('tok-A')
        self.Dev.with_user(self.other).fs_crew_register_device('tok-B')
        sent = []
        with self._post(sent):
            n = self.Push.notify_users(self.user, 'Warranty ending', 'Opener', {'id': 5})
        self.assertEqual(n, 1)
        urls = [u for u, _ in sent]
        self.assertEqual(urls[0], push_mod.TOKEN_URL)
        self.assertEqual(urls[1], push_mod.SEND_URL % 'demo-proj')
        msg = sent[1][1]['json']['message']
        self.assertEqual(msg['token'], 'tok-A')
        self.assertEqual(msg['data'], {'id': '5'})
        self.assertEqual(sent[1][1]['headers']['Authorization'], 'Bearer tok')

    def test_dead_address_is_removed_and_errors_never_raise(self):
        self._on()
        self.Dev.with_user(self.user).fs_crew_register_device('tok-dead')
        def fake(url, **kw):
            if url == push_mod.TOKEN_URL:
                return Resp(200, {'access_token': 'tok'})
            return Resp(404, text='{"error": {"status": "NOT_FOUND", "details": [{"errorCode": "UNREGISTERED"}]}}')
        with mock.patch('odoo.addons.fs_crew.models.push.requests.post', fake):
            self.assertEqual(self.Push.notify_users(self.user, 'x'), 0)
        self.assertFalse(self.Dev.sudo().search([('token', '=', 'tok-dead')]))
        with mock.patch('odoo.addons.fs_crew.models.push.requests.post', side_effect=OSError('down')):
            self.Dev.with_user(self.user).fs_crew_register_device('tok-ok')
            self.assertEqual(self.Push.notify_users(self.user, 'x'), 0)

    def test_reminder_sends_a_push(self):
        self._on()
        self.Dev.with_user(self.user).fs_crew_register_device('tok-R')
        company = self.env.company
        company.fs_crew_reminder_user_id = self.user
        partner = self.env['res.partner'].create({'name': 'Cust'})
        sent = []
        with self._post(sent):
            made = self.env['fs_crew.reminder']._todo(company, partner, 'test', 'k1', 'Follow up: INV/1', 'Call them')
        self.assertTrue(made)
        self.assertTrue(any(u == push_mod.SEND_URL % 'demo-proj' for u, _ in sent))

    def test_test_message_is_admin_only(self):
        with self.assertRaises(AccessError):
            self.Push.with_user(self.user).send_test()

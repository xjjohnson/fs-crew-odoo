import base64
import json
import logging
import time

import requests

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

# Fixed addresses. Nothing in the key file can point the add-on at any other host.
TOKEN_URL = 'https://oauth2.googleapis.com/token'
SEND_URL = 'https://fcm.googleapis.com/v1/projects/%s/messages:send'
SCOPE = 'https://www.googleapis.com/auth/firebase.messaging'
P_KEY = 'fs_crew.fcm_service_account'   # the Firebase key file (JSON); administrators only, never shown again
P_ON = 'fs_crew.push_on'                # 'True' (or '1') when push is switched on
_token_cache = {}                        # project id -> (access token, expires at)


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=')


class FsCrewPushDevice(models.Model):
    """One phone signed in as one person. The address (token) belongs to whoever signed in last on that phone."""
    _name = 'fs_crew.push.device'
    _description = 'FS Crew push device'
    _order = 'id desc'

    user_id = fields.Many2one('res.users', required=True, ondelete='cascade', index=True)
    token = fields.Char(required=True, index=True)
    platform = fields.Char(default='android')
    app = fields.Char(help='Which build of the app, for example johnsons.')
    last_seen = fields.Datetime(default=fields.Datetime.now)

    _token_unique = models.Constraint('UNIQUE(token)', 'This device address is already registered.')

    @api.model
    def fs_crew_register_device(self, token, platform='android', app=''):
        """The phone calls this after sign-in. Safe to repeat. A phone that signs in as someone else moves to them."""
        token = (token or '').strip()
        if not token or len(token) > 4096:
            raise UserError(self.env._('A device address is needed.'))
        vals = {'user_id': self.env.user.id, 'platform': (platform or 'android')[:20], 'app': (app or '')[:40], 'last_seen': fields.Datetime.now()}
        dev = self.sudo().search([('token', '=', token)], limit=1)
        if dev:
            dev.write(vals)
        else:
            dev = self.sudo().create(dict(vals, token=token))
        return {'id': dev.id}

    @api.model
    def fs_crew_unregister_device(self, token):
        """The phone calls this on sign-out. Only the person it belongs to can remove it."""
        self.sudo().search([('token', '=', (token or '').strip()), ('user_id', '=', self.env.user.id)]).unlink()
        return True


class FsCrewPush(models.AbstractModel):
    _name = 'fs_crew.push'
    _description = 'FS Crew push messages'

    # ----------------------------------------------------------- settings
    @api.model
    def _params(self):
        return self.env['ir.config_parameter'].sudo()

    @api.model
    def _key(self):
        """The saved Firebase key as a dict, or None."""
        raw = self._params().get_param(P_KEY)
        try:
            data = json.loads(raw) if raw else None
        except ValueError:
            return None
        return data if isinstance(data, dict) and data.get('project_id') and data.get('private_key') and data.get('client_email') else None

    @api.model
    def _enabled(self):
        return self._params().get_param(P_ON) in ('True', '1') and bool(self._key())

    @api.model
    def _check_key_text(self, text):
        """Plain-words check of a pasted key file. Returns the dict. Never echoes the key."""
        try:
            data = json.loads(text)
        except ValueError:
            raise UserError(self.env._('That is not a Firebase key file. Open the downloaded .json file and paste everything in it.')) from None
        if not isinstance(data, dict) or data.get('type') != 'service_account':
            raise UserError(self.env._('That is not a service account key. In Firebase: Project settings > Service accounts > Generate new private key.'))
        for k in ('project_id', 'private_key', 'client_email'):
            if not data.get(k):
                raise UserError(self.env._('The key file is missing "%s".', k))
        try:
            self._sign(data['private_key'], b'x')
        except Exception:  # noqa: BLE001
            raise UserError(self.env._('The private key in that file cannot be read. Download a fresh key file and try again.')) from None
        return data

    @api.model
    def _sign(self, pem, payload):
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        key = serialization.load_pem_private_key(pem.encode(), password=None)
        return key.sign(payload, padding.PKCS1v15(), hashes.SHA256())

    # ------------------------------------------------------------- sending
    @api.model
    def _access_token(self, key):
        project = key['project_id']
        cached = _token_cache.get(project)
        if cached and cached[1] > time.time() + 60:
            return cached[0]
        now = int(time.time())
        head = _b64(json.dumps({'alg': 'RS256', 'typ': 'JWT'}).encode())
        claims = _b64(json.dumps({'iss': key['client_email'], 'scope': SCOPE, 'aud': TOKEN_URL, 'iat': now, 'exp': now + 3600}).encode())
        signing = head + b'.' + claims
        assertion = (signing + b'.' + _b64(self._sign(key['private_key'], signing))).decode()
        r = requests.post(TOKEN_URL, data={'grant_type': 'urn:ietf:params:oauth:grant-type:jwt-bearer', 'assertion': assertion}, timeout=15)
        if r.status_code != 200:
            raise UserError(self.env._('Google did not accept the key (%s). Check that it is the key for the right Firebase project.', r.status_code))
        body = r.json()
        _token_cache[project] = (body['access_token'], time.time() + int(body.get('expires_in', 3600)))
        return body['access_token']

    @api.model
    def _send_one(self, key, token, title, body, data):
        """Sends to one address. Returns 'ok', 'gone' (the address is dead and should be removed) or 'error'."""
        try:
            access = self._access_token(key)
            msg = {'token': token, 'notification': {'title': title[:200], 'body': body[:1000]},
                   'android': {'priority': 'HIGH'}, 'data': {str(k): str(v) for k, v in (data or {}).items()}}
            r = requests.post(SEND_URL % key['project_id'], json={'message': msg}, headers={'Authorization': 'Bearer ' + access}, timeout=15)
        except Exception as e:  # noqa: BLE001
            _logger.warning('FS Crew push not sent: %s', e)
            return 'error'
        if r.status_code == 200:
            return 'ok'
        text = r.text or ''
        if r.status_code == 404 or 'UNREGISTERED' in text or ('INVALID_ARGUMENT' in text and 'token' in text.lower()):
            return 'gone'
        _logger.warning('FS Crew push refused (%s): %s', r.status_code, text[:200])
        return 'error'

    @api.model
    def notify_users(self, users, title, body='', data=None):
        """Sends a message to every phone of these people. Never raises: a push problem must never break the work
        that asked for it. Returns how many phones it reached. Does nothing unless push is switched on."""
        try:
            if not self._enabled():
                return 0
            key = self._key()
            reached = 0
            for dev in self.env['fs_crew.push.device'].sudo().search([('user_id', 'in', users.ids)]):
                result = self._send_one(key, dev.token, title, body, data)
                if result == 'ok':
                    reached += 1
                elif result == 'gone':
                    dev.unlink()
            return reached
        except Exception:  # noqa: BLE001
            _logger.exception('FS Crew push failed')
            return 0

    @api.model
    def send_test(self):
        """Administrators only: a test message to their own phones. Says plainly what happened."""
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only an Odoo administrator can do this.'))
        if not self._key():
            raise UserError(self.env._('Save the Firebase key first.'))
        if self._params().get_param(P_ON) not in ('True', '1'):
            raise UserError(self.env._('Switch push on first.'))
        if not self.env['fs_crew.push.device'].sudo().search_count([('user_id', '=', self.env.user.id)]):
            raise UserError(self.env._('No phone is signed in as you with push turned on yet.'))
        n = self.notify_users(self.env.user, self.env._('FS Crew test'), self.env._('If you see this, push works.'))
        return n

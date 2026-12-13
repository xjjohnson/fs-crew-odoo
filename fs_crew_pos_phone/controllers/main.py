import time

from odoo import http
from odoo.http import request
from odoo.tools import consteq

TRIES = 5
WINDOW = 60  # seconds
_recent = {}  # (config, device) -> times of recent tries; per worker, enough to stop number guessing


def _too_many(key):
    now = time.time()
    for k in [k for k, v in _recent.items() if not v or now - v[-1] > WINDOW]:
        del _recent[k]
    times = [t for t in _recent.get(key, []) if now - t < WINDOW]
    if len(times) >= TRIES:
        _recent[key] = times
        return True
    times.append(now)
    _recent[key] = times
    return False


class PhoneBox(http.Controller):
    @http.route('/fs_crew_pos_phone/lookup', type='jsonrpc', auth='public', methods=['POST'])
    def lookup(self, config_id, device_uuid, access_token, phone):
        """Public like the display page itself: the display's own access token is the key."""
        try:
            config = request.env['pos.config'].sudo().browse(int(config_id)).exists()
        except (TypeError, ValueError):
            return {'found': False}
        if not config or not isinstance(access_token, str) or not consteq(access_token, config.access_token or ''):
            return {'found': False}
        if not isinstance(phone, str) or not isinstance(device_uuid, str) or len(phone) > 30 or len(device_uuid) > 64:
            return {'found': False}
        if _too_many((config.id, device_uuid)):
            return {'found': False, 'too_many': True}
        return config.fs_crew_phone_lookup(device_uuid, phone)

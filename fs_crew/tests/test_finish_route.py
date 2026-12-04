from unittest import mock

from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'fs_crew')
class TestFinishRoute(HttpCase):

    def _call(self):
        return self.make_jsonrpc_request('/fs_crew/finish', {})

    def test_does_nothing_when_no_update_waits(self):
        self.authenticate('admin', 'admin')
        with mock.patch.object(type(self.env['fs_crew.updater']), '_state_name', lambda self: 'current'), \
                mock.patch.object(type(self.env['fs_crew.updater']), 'finish_update') as fin:
            res = self._call()
        self.assertEqual(res, {'ok': True, 'done': False})
        fin.assert_not_called()

    def test_runs_the_upgrade_when_it_waits(self):
        self.authenticate('admin', 'admin')
        with mock.patch.object(type(self.env['fs_crew.updater']), '_state_name', lambda self: 'finish'), \
                mock.patch.object(type(self.env['fs_crew.updater']), 'finish_update') as fin:
            res = self._call()
        self.assertEqual(res, {'ok': True, 'done': True})
        fin.assert_called_once()

    def test_failure_is_reported_not_raised(self):
        self.authenticate('admin', 'admin')
        with mock.patch.object(type(self.env['fs_crew.updater']), '_state_name', lambda self: 'finish'), \
                mock.patch.object(type(self.env['fs_crew.updater']), 'finish_update', side_effect=ValueError('boom')), \
                mute_logger('odoo.addons.fs_crew.controllers.main'):
            res = self._call()
        self.assertFalse(res['ok'])
        self.assertIn('boom', res['error'])

    def test_restart_page_runs_the_finish_step(self):
        self.authenticate('admin', 'admin')
        page = self.url_open('/fs_crew/restarting').text
        self.assertIn('/fs_crew/finish', page)

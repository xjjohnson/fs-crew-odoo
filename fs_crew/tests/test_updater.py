import hashlib
import io
import json
import os
import shutil
import tempfile
import zipfile
from unittest import mock

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

REAL_ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(REAL_ADDON)
MODULES = [m for m in ('fs_crew', 'fs_crew_fieldservice') if os.path.isdir(os.path.join(REPO, m))]
NEW = '9.9.0'  # a version newer than anything real


def make_zip(version=NEW, mutate=None, top='fs_crew'):
    """A release zip built from the real module folders, with the version changed.
    `mutate` gets the path of the core module folder inside the zip's staging area."""
    import re
    tmp = tempfile.mkdtemp()
    for name in MODULES:
        dst = os.path.join(tmp, top if name == 'fs_crew' else name)
        shutil.copytree(os.path.join(REPO, name), dst, ignore=shutil.ignore_patterns('__pycache__', 'tests'))
        mpath = os.path.join(dst, '__manifest__.py')
        with open(mpath, encoding='utf-8') as f:
            txt = f.read()
        txt = re.sub(r"'version': '[^']+'", "'version': '19.0.%s'" % version, txt)
        with open(mpath, 'w', encoding='utf-8') as f:
            f.write(txt)
    if mutate:
        mutate(os.path.join(tmp, top))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for root, _d, files in os.walk(tmp):
            for fn in files:
                full = os.path.join(root, fn)
                z.write(full, os.path.relpath(full, tmp))
    shutil.rmtree(tmp)
    return buf.getvalue()


@tagged('post_install', '-at_install', 'fs_crew')
class TestUpdater(TransactionCase):

    def setUp(self):
        super().setUp()
        # a private copy of the add-on folder on disk: tests never touch the real one
        self.root = tempfile.mkdtemp()
        self.addons = os.path.join(self.root, 'addons')
        os.makedirs(self.addons)
        for name in MODULES:
            shutil.copytree(os.path.join(REPO, name), os.path.join(self.addons, name), ignore=shutil.ignore_patterns('__pycache__'))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.U = self.env['fs_crew.updater']
        patcher = mock.patch.object(type(self.U), '_addon_dir', lambda s: os.path.join(self.addons, 'fs_crew'))
        patcher.start()
        self.addCleanup(patcher.stop)
        b = mock.patch.object(type(self.U), '_try_backup', lambda s: 'test backup skipped')
        b.start()
        self.addCleanup(b.stop)
        self.running = self.U._running_version()

    def serve(self, zbytes, version=NEW, sha=None):
        sha = sha or hashlib.sha256(zbytes).hexdigest()
        self.U._set_param('fs_crew.latest', json.dumps({'version': version, 'notes': 'n', 'zip_url': 'zip', 'sha_url': 'sha'}))

        def fake_get(slf, url, accept=None, token=None, max_bytes=0):
            return zbytes if url == 'zip' else (sha + '  fs_crew.zip\n').encode()
        p = mock.patch.object(type(self.U), '_http_get', fake_get)
        p.start()
        self.addCleanup(p.stop)

    def disk_version(self):
        return self.U._disk_version()

    # -- checks that must refuse and change nothing
    def assertRefused(self, zbytes, text, **kw):
        self.serve(zbytes, **kw)
        before = self.disk_version()
        with self.assertRaises(UserError) as cm:
            self.U.update_now()
        self.assertIn(text, str(cm.exception.args[0]))
        self.assertEqual(self.disk_version(), before)
        self.assertFalse(os.path.isdir(os.path.join(self.U._updates_dir(), 'previous')), 'nothing may be swapped')

    def test_bad_checksum(self):
        self.assertRefused(make_zip(), 'checksum', sha='0' * 64)

    def test_wrong_folder_name(self):
        self.assertRefused(make_zip(top='other'), 'fs_crew folder')

    def test_not_newer(self):
        self.assertRefused(make_zip(version=self.running), 'not newer', version=NEW)

    def test_python_syntax_error(self):
        def m(d):
            with open(os.path.join(d, 'models', 'bad.py'), 'w') as f:
                f.write('def (:\n')
        self.assertRefused(make_zip(mutate=m), 'syntax error')

    def test_bad_xml(self):
        def m(d):
            with open(os.path.join(d, 'views', 'maintenance_plan_views.xml'), 'w') as f:
                f.write('<odoo><oops></odoo>')
        self.assertRefused(make_zip(mutate=m), 'XML')

    def test_missing_data_file(self):
        def m(d):
            os.remove(os.path.join(d, 'data', 'cron.xml'))
        self.assertRefused(make_zip(mutate=m), 'data/cron.xml')

    def test_missing_dependency(self):
        def m(d):
            p = os.path.join(d, '__manifest__.py')
            t = open(p).read().replace("'depends': ['base', 'mail']", "'depends': ['base', 'mail', 'not_a_real_app']")
            open(p, 'w').write(t)
        self.assertRefused(make_zip(mutate=m), 'not_a_real_app')

    def test_unsafe_path(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('fs_crew/__manifest__.py', '{}')
            z.writestr('fs_crew/../evil.py', 'x')
        self.assertRefused(buf.getvalue(), 'unsafe path')

    # -- the happy path
    def test_update_swap_rollback(self):
        self.serve(make_zip(NEW))
        self.assertEqual(self.U._state_name(), 'available')
        st = self.U.update_now()
        self.assertEqual(self.disk_version(), NEW)
        for name in MODULES:
            with open(os.path.join(self.addons, name, '__manifest__.py')) as f:
                self.assertIn('19.0.' + NEW, f.read(), name)
        self.assertEqual(st['state'], 'restart')
        self.assertTrue(st['can_rollback'])
        prev = os.path.join(self.U._updates_dir(), 'previous', 'fs_crew')
        for name in MODULES:
            with open(os.path.join(self.U._updates_dir(), 'previous', name, '__manifest__.py')) as f:
                self.assertIn('19.0.' + self.running, f.read(), name)
        with self.assertRaises(UserError):
            self.U.update_now()  # already waiting for a restart
        st = self.U.rollback()
        self.assertEqual(self.disk_version(), self.running)
        for name in MODULES:
            with open(os.path.join(self.addons, name, '__manifest__.py')) as f:
                self.assertIn('19.0.' + self.running, f.read(), name)
        self.assertEqual(st['state'], 'current' if not self.U._latest().get('version') else 'available')
        # the new one is kept so "go back" can be undone
        with open(os.path.join(prev, '__manifest__.py')) as f:
            self.assertIn('19.0.' + NEW, f.read())

    def test_new_part_is_copied_but_not_installed(self):
        """An update may bring a module this server does not have installed (and whose apps it may lack)."""
        def add(core):
            new = os.path.join(os.path.dirname(core), 'fs_crew_extra')
            os.makedirs(new)
            open(os.path.join(new, '__init__.py'), 'w').close()
            with open(os.path.join(new, '__manifest__.py'), 'w') as f:
                f.write("{'name': 'Extra', 'version': '19.0.%s', 'depends': ['fs_crew', 'not_installed_here'], 'license': 'LGPL-3', 'data': []}" % NEW)
        self.serve(make_zip(NEW, mutate=add))
        self.U.update_now()
        self.assertTrue(os.path.isfile(os.path.join(self.addons, 'fs_crew_extra', '__manifest__.py')))
        self.assertIn('fs_crew_extra', self.U._modules_not_installed())
        self.assertFalse(os.path.isdir(os.path.join(self.U._updates_dir(), 'previous', 'fs_crew_extra')))

    def test_mixed_versions_refused(self):
        def skew(core):
            other = os.path.join(os.path.dirname(core), 'fs_crew_fieldservice', '__manifest__.py')
            if os.path.exists(other):
                s = open(other).read().replace('19.0.' + NEW, '19.0.8.8.8')
                open(other, 'w').write(s)
        if 'fs_crew_fieldservice' not in MODULES:
            self.skipTest('needs the second module')
        self.assertRefused(make_zip(NEW, mutate=skew), 'share one version')

    def test_failed_swap_puts_old_folder_back(self):
        self.serve(make_zip(NEW))
        real_rename = os.rename
        calls = []

        def flaky(src, dst):
            calls.append((src, dst))
            if src.endswith('staging/fs_crew_fieldservice') or src.endswith('staging/fs_crew'):
                raise OSError('disk full')
            return real_rename(src, dst)
        with mock.patch('os.rename', flaky):
            with self.assertRaises(UserError) as cm:
                self.U.update_now()
        self.assertIn('Nothing was changed', str(cm.exception))
        self.assertEqual(self.disk_version(), self.running)

    def test_failure_on_second_folder_restores_the_first(self):
        if 'fs_crew_fieldservice' not in MODULES:
            self.skipTest('needs the second module')
        live2 = os.path.join(self.addons, 'fs_crew_fieldservice')
        os.makedirs(live2, exist_ok=True)
        open(os.path.join(live2, 'marker.txt'), 'w').write('old')
        self.serve(make_zip(NEW))
        real_rename = os.rename

        def deny(src, dst):
            if src == live2:
                raise PermissionError(13, 'Permission denied')
            return real_rename(src, dst)
        with mock.patch('os.rename', deny):
            with self.assertRaises(UserError) as cm:
                self.U.update_now()
        self.assertIn('chown', str(cm.exception))
        self.assertEqual(self.disk_version(), self.running)
        self.assertTrue(os.path.isfile(os.path.join(live2, 'marker.txt')))
        self.assertFalse(os.path.isdir(os.path.join(self.U._updates_dir(), 'staging')))

    def test_a_folder_odoo_cannot_write_is_caught_first(self):
        live2 = os.path.join(self.addons, 'fs_crew_fieldservice')
        os.makedirs(live2, exist_ok=True)
        real_access = os.access
        with mock.patch('os.access', lambda p, m, *a, **k: False if str(p).startswith(live2) else real_access(p, m, *a, **k)):
            problem = self.U._writable_problem()
        self.assertIn('fs_crew_fieldservice', problem)
        self.assertIn('chown', problem)

    def test_only_admins(self):
        user = self.env['res.users'].create({'name': 'P', 'login': 'p@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        U = self.env['fs_crew.updater'].with_user(user)
        for m in ('check_now', 'update_now', 'rollback', 'finish_update', 'status'):
            with self.assertRaises(AccessError, msg=m):
                getattr(U, m)()
        self.assertEqual(U.banner_state()['state'], 'none')

    def test_self_update_switch(self):
        self.serve(make_zip(NEW))
        self.U._set_param('fs_crew.self_update', '0')
        with self.assertRaises(UserError):
            self.U.update_now()
        self.assertEqual(self.disk_version(), self.running)

    def test_download_host_allowlist(self):
        for url in ('http://github.com/x', 'https://evil.example.com/x', 'file:///etc/passwd'):
            with self.assertRaises(UserError):
                self.U._http_get(url)

    def test_restart_button(self):
        """Admin only; calls Odoo's restart after a short delay so the page gets its answer."""
        calls = []
        delays = []

        class FakeTimer:
            def __init__(self, delay, fn):
                delays.append(delay)
                self.fn = fn

            def start(self):
                self.fn()
        with mock.patch('threading.Timer', FakeTimer), mock.patch.object(type(self.U), '_restart_now', lambda s: calls.append(1)):
            self.assertTrue(self.U.restart_odoo()['restarting'])
            user = self.env['res.users'].create({'name': 'P2', 'login': 'p2@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
            with self.assertRaises(AccessError):
                self.U.with_user(user).restart_odoo()
        self.assertEqual(calls, [1])
        self.assertTrue(delays and delays[0] >= 1, 'a delay lets the page answer first')

    def test_restart_and_fix_lines(self):
        self.assertTrue(self.U._restart_line().startswith(('sudo systemctl restart ', 'docker restart ')))
        self.assertIn(str(self.addons), self.U._fix_line())

    def test_restart_modes(self):
        U = type(self.U)
        cfg = __import__('odoo').tools.config
        # single process: Odoo restarts itself in place
        with mock.patch.dict(cfg.options, {'workers': 0}):
            self.assertEqual(self.U._restart_mode()[0], 'in_place')
            with mock.patch('odoo.service.server.restart') as r:
                self.U._restart_now()
            r.assert_called_once()
        # several workers + a service that restarts itself: exit cleanly (SIGTERM to the master)
        with mock.patch.dict(cfg.options, {'workers': 2}), mock.patch.object(U, '_systemd_restart_policy', lambda s: 'always'):
            self.assertEqual(self.U._restart_mode()[0], 'supervisor')
            with mock.patch('os.kill') as k:
                self.U._restart_now()
            self.assertEqual(k.call_args[0][0], os.getppid())
        # several workers + a service that would NOT come back: refuse, say what to run
        with mock.patch.dict(cfg.options, {'workers': 2}), mock.patch.object(U, '_systemd_restart_policy', lambda s: 'no'):
            mode, note = self.U._restart_mode()
            self.assertEqual(mode, 'blocked')
            self.assertIn('Restart=always', note)
            with self.assertRaises(UserError):
                self.U.restart_odoo()
        # several workers and no way to check: the page says so instead of promising
        with mock.patch.dict(cfg.options, {'workers': 2}), mock.patch.object(U, '_systemd_restart_policy', lambda s: None):
            self.assertEqual(self.U._restart_mode()[0], 'unsure')


@tagged('post_install', '-at_install', 'fs_crew')
class TestFriendlyErrors(TransactionCase):

    def test_button_errors_are_plain_user_errors(self):
        """The browser shows only a plain UserError as a short notice (a subclass is an Oops box)."""
        from odoo.exceptions import UserError
        self.env['ir.config_parameter'].sudo().set_param('fs_crew.self_update', '0')
        with self.assertRaises(UserError) as cm:
            self.env['fs_crew.updater'].update_now()
        self.assertIs(type(cm.exception), UserError)


@tagged('post_install', '-at_install', 'fs_crew')
class TestBackupNote(TransactionCase):

    def test_database_tools_off_is_quiet_and_not_changed(self):
        import odoo
        U = self.env['fs_crew.updater']
        old = odoo.tools.config['list_db']
        try:
            odoo.tools.config['list_db'] = False
            note = U._try_backup()
            self.assertEqual(note, 'No automatic backup made. Make sure your own backup is current.')
            self.assertFalse(odoo.tools.config['list_db'])
        finally:
            odoo.tools.config['list_db'] = old

    def test_skip_setting_means_no_attempt(self):
        U = self.env['fs_crew.updater']
        self.env['ir.config_parameter'].sudo().set_param('fs_crew.skip_backup', 'True')
        with mock.patch('odoo.service.db.dump_db') as dump:
            note = U._try_backup()
        dump.assert_not_called()
        self.assertIn('own backup', note)

    def test_setting_is_off_by_default(self):
        self.assertFalse(self.env['ir.config_parameter'].sudo().get_param('fs_crew.skip_backup'))

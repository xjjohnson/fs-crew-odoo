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


def make_zip(version='0.2.0', mutate=None, top='fs_crew'):
    """A release zip built from the real add-on folder, with the version changed."""
    tmp = tempfile.mkdtemp()
    dst = os.path.join(tmp, top)
    shutil.copytree(REAL_ADDON, dst, ignore=shutil.ignore_patterns('__pycache__', 'tests'))
    mpath = os.path.join(dst, '__manifest__.py')
    with open(mpath, encoding='utf-8') as f:
        txt = f.read()
    import re
    txt = re.sub(r"'version': '[^']+'", "'version': '19.0.%s'" % version, txt)
    txt = txt.replace("'fs_crew/static", "'fs_crew/static")
    with open(mpath, 'w', encoding='utf-8') as f:
        f.write(txt)
    if mutate:
        mutate(dst)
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
        shutil.copytree(REAL_ADDON, os.path.join(self.addons, 'fs_crew'), ignore=shutil.ignore_patterns('__pycache__'))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.U = self.env['fs_crew.updater']
        patcher = mock.patch.object(type(self.U), '_addon_dir', lambda s: os.path.join(self.addons, 'fs_crew'))
        patcher.start()
        self.addCleanup(patcher.stop)
        b = mock.patch.object(type(self.U), '_try_backup', lambda s: 'test backup skipped')
        b.start()
        self.addCleanup(b.stop)
        self.running = self.U._running_version()

    def serve(self, zbytes, version='0.2.0', sha=None):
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
        self.assertRefused(make_zip(top='other'), 'single folder')

    def test_not_newer(self):
        self.assertRefused(make_zip(version=self.running), 'not newer', version='9.9.9')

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
        self.serve(make_zip('0.2.0'))
        self.assertEqual(self.U._state_name(), 'available')
        st = self.U.update_now()
        self.assertEqual(self.disk_version(), '0.2.0')
        self.assertEqual(st['state'], 'restart')
        self.assertTrue(st['can_rollback'])
        prev = os.path.join(self.U._updates_dir(), 'previous', 'fs_crew')
        with open(os.path.join(prev, '__manifest__.py')) as f:
            self.assertIn('19.0.' + self.running, f.read())
        with self.assertRaises(UserError):
            self.U.update_now()  # already waiting for a restart
        st = self.U.rollback()
        self.assertEqual(self.disk_version(), self.running)
        self.assertEqual(st['state'], 'current' if not self.U._latest().get('version') else 'available')
        # the new one is kept so "go back" can be undone
        with open(os.path.join(prev, '__manifest__.py')) as f:
            self.assertIn('19.0.0.2.0', f.read())

    def test_failed_swap_puts_old_folder_back(self):
        self.serve(make_zip('0.2.0'))
        real_rename = os.rename
        calls = []

        def flaky(src, dst):
            calls.append((src, dst))
            if src.endswith('staging/fs_crew'):
                raise OSError('disk full')
            return real_rename(src, dst)
        with mock.patch('os.rename', flaky):
            with self.assertRaises(OSError):
                self.U.update_now()
        self.assertEqual(self.disk_version(), self.running)

    def test_only_admins(self):
        user = self.env['res.users'].create({'name': 'P', 'login': 'p@example.com', 'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        U = self.env['fs_crew.updater'].with_user(user)
        for m in ('check_now', 'update_now', 'rollback', 'finish_update', 'status'):
            with self.assertRaises(AccessError, msg=m):
                getattr(U, m)()
        self.assertEqual(U.banner_state()['state'], 'none')

    def test_self_update_switch(self):
        self.serve(make_zip('0.2.0'))
        self.U._set_param('fs_crew.self_update', '0')
        with self.assertRaises(UserError):
            self.U.update_now()
        self.assertEqual(self.disk_version(), self.running)

    def test_download_host_allowlist(self):
        for url in ('http://github.com/x', 'https://evil.example.com/x', 'file:///etc/passwd'):
            with self.assertRaises(UserError):
                self.U._http_get(url)

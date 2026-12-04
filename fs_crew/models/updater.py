"""The in-add-on updater: check GitHub releases, install one safely, finish it, or go back.

Everything here is for Odoo administrators only. The download address is fixed in
this file (the server's operator can point it elsewhere only through an
environment variable, which tests use). Nothing is changed on disk until every
check on the downloaded release has passed.
"""
import ast
import compileall
import functools
import hashlib
import io
import json
import logging
import os
import re
import shutil
import socket
import sys
import threading
import tempfile
import urllib.parse
import zipfile
from xml.etree import ElementTree

import requests

import odoo
from odoo import api, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

ADDON = 'fs_crew'  # the core module; every module of the family starts with this name
PREFIX = 'fs_crew'
REPO = 'xjjohnson/fs-crew-odoo'
GITHUB_API = 'https://api.github.com'
# Hosts a release may be downloaded from (GitHub's own).
ALLOWED_HOSTS = {'api.github.com', 'github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com'}
MAX_BYTES = 50 * 1024 * 1024
UPDATES_DIR = '.fs_crew_updates'  # beside the add-on folder, never inside Odoo's add-on search

P_LATEST = 'fs_crew.latest'          # json: version, notes, zip_url, sha_url
P_CHECKED = 'fs_crew.last_checked'
P_ERROR = 'fs_crew.check_error'
P_TOKEN = 'fs_crew.github_token'
P_BACKUP = 'fs_crew.last_backup'
P_SELF_UPDATE = 'fs_crew.self_update'  # '0' turns the Update button off (Apps store build)


class UpdateError(UserError):
    """A plain-words reason; nothing was changed."""


def _friendly(func):
    """Odoo's browser shows only the plain UserError as a short notice; a subclass shows up as an
    "Oops! Odoo Server Error" box. So the buttons turn our own errors back into a plain UserError."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except UpdateError as e:
            raise UserError(e.args[0] if e.args else str(e)) from None
    return wrapper


def _ver_tuple(v):
    parts = re.findall(r'\d+', short_version(v))
    return tuple(int(p) for p in parts)


def short_version(v):
    """'19.0.0.1.0' -> '0.1.0'; '0.1.0' stays."""
    v = (v or '').strip().lstrip('v')
    return v[5:] if v.startswith('19.0.') else v


def _manifest_version_on_disk(addon_dir):
    try:
        with open(os.path.join(addon_dir, '__manifest__.py'), encoding='utf-8') as f:
            return short_version(str(ast.literal_eval(f.read()).get('version', '')))
    except Exception:  # noqa: BLE001
        return ''


# What this running Odoo process loaded. Captured at import, so a changed folder on
# disk shows up as "restart needed".
RUNNING_VERSION = _manifest_version_on_disk(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FsCrewUpdater(models.AbstractModel):
    _name = 'fs_crew.updater'
    _description = 'FS Crew updater'

    # ---------------------------------------------------------------- basics
    @api.model
    def _require_admin(self):
        if not self.env.su and not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only an Odoo administrator can update FS Crew.'))

    @api.model
    def _running_version(self):
        return RUNNING_VERSION

    @api.model
    def _addon_dir(self):
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    @api.model
    def _updates_dir(self):
        return os.path.join(os.path.dirname(self._addon_dir()), UPDATES_DIR)

    @api.model
    def _param(self, key, default=''):
        return self.env['ir.config_parameter'].sudo().get_param(key, default)

    @api.model
    def _set_param(self, key, value):
        self.env['ir.config_parameter'].sudo().set_param(key, value)

    @api.model
    def _release_base(self):
        """GitHub's API address. Only the server's own environment may change it (tests do)."""
        return os.environ.get('FS_CREW_RELEASE_BASE') or GITHUB_API

    @api.model
    def _self_update_enabled(self):
        return self._param(P_SELF_UPDATE, '1') != '0'

    @api.model
    def _disk_version(self):
        return _manifest_version_on_disk(self._addon_dir())

    @api.model
    def _db_version(self):
        mod = self.env['ir.module.module'].sudo().search([('name', '=', ADDON)], limit=1)
        return short_version(mod.latest_version or '')

    @api.model
    def _family_modules(self):
        """Installed modules of this family (core first), as ir.module.module records."""
        mods = self.env['ir.module.module'].sudo().search([('state', '=', 'installed'), ('name', '=like', PREFIX + '%')])
        return mods.sorted(key=lambda m: (m.name != ADDON, m.name))

    @api.model
    def _module_dir(self, name):
        return os.path.join(os.path.dirname(self._addon_dir()), name)

    @api.model
    def _modules_needing_upgrade(self):
        """Installed family modules whose files on disk are newer than what the database has."""
        out = self.env['ir.module.module'].sudo()
        for m in self._family_modules():
            disk = _manifest_version_on_disk(self._module_dir(m.name))
            db = short_version(m.latest_version or '')
            if disk and db and _ver_tuple(disk) > _ver_tuple(db):
                out |= m
        return out

    @api.model
    def _modules_info(self):
        """{name: version} of the installed family modules (what the database has)."""
        return {m.name: short_version(m.latest_version or '') for m in self._family_modules()}

    @api.model
    def _modules_not_installed(self):
        """Family modules whose folder is on disk but which are not installed here."""
        parent = os.path.dirname(self._addon_dir())
        try:
            names = [n for n in os.listdir(parent) if n.startswith(PREFIX) and os.path.isfile(os.path.join(parent, n, '__manifest__.py'))]
        except OSError:
            return []
        have = set(self._modules_info())
        return sorted(n for n in names if n not in have)

    @api.model
    def _state_name(self):
        disk, running = self._disk_version(), self._running_version()
        if disk and running and disk != running:
            return 'restart'
        if self._modules_needing_upgrade():
            return 'finish'
        latest = self._latest()
        if latest.get('version') and _ver_tuple(latest['version']) > _ver_tuple(running or '0'):
            return 'available'
        return 'current'

    @api.model
    def _latest(self):
        try:
            return json.loads(self._param(P_LATEST, '{}') or '{}')
        except ValueError:
            return {}

    # ------------------------------------------------------------ environment
    @api.model
    def _writable_problem(self):
        """None when Odoo may swap the folder, else a plain-words reason."""
        addon = self._addon_dir()
        parent = os.path.dirname(addon)
        if os.path.ismount(addon):
            return 'The fs_crew folder is mounted on its own. Mount its parent folder (your whole custom add-ons folder) instead, so Odoo can swap the folder.'
        try:
            os.makedirs(self._updates_dir(), exist_ok=True)
            probe = tempfile.mkdtemp(dir=parent, prefix='.fs_crew_probe_')
            os.rmdir(probe)
        except OSError:
            return 'Odoo is not allowed to write in the folder that holds fs_crew (%s).' % parent
        locked = self._locked_folders(parent)
        if locked:
            return ('Odoo is not allowed to change %s (not owned by the Odoo user, for example copied in by hand as root). '
                    'Run this on the server, then try again: %s' % (', '.join(locked[:3]), self._fix_line()))
        return None

    @api.model
    def _locked_folders(self, parent):
        """FS Crew folders (fs_crew, fs_crew_*) beside the add-on, or anything inside them, that Odoo cannot
        move. Moving a folder needs write access to the folder itself, so a root-owned copy blocks the swap."""
        bad = []
        try:
            names = sorted(n for n in os.listdir(parent) if n == ADDON or n.startswith(ADDON + '_'))
        except OSError:
            return bad
        for name in names:
            top = os.path.join(parent, name)
            if not os.path.isdir(top):
                continue
            for root, dirs, _files in os.walk(top):
                dirs[:] = [d for d in dirs if d != '__pycache__']
                if not os.access(root, os.W_OK | os.X_OK):
                    bad.append(name)
                    break
        return bad

    @api.model
    def _systemd_unit(self):
        """The systemd service this Odoo runs as (from its control group), or 'odoo'."""
        try:
            with open('/proc/self/cgroup', encoding='utf-8') as f:
                for line in f:
                    m = re.search(r'([\w@.\-]+\.service)', line)
                    if m:
                        return m.group(1)[:-len('.service')]
        except OSError:
            pass
        return 'odoo'

    @api.model
    def _restart_line(self):
        """The line to run by hand (the Restart button does the same without it)."""
        if os.path.exists('/.dockerenv'):
            return 'docker restart %s' % socket.gethostname()
        return 'sudo systemctl restart %s' % self._systemd_unit()

    @api.model
    def _fix_line(self):
        """One line that gives the Odoo user ownership of the folder that holds the add-ons."""
        parent = os.path.dirname(self._addon_dir())
        if os.path.exists('/.dockerenv'):
            return 'docker exec -u 0 %s chown -R %s:%s %s' % (socket.gethostname(), os.getuid(), os.getgid(), parent)
        try:
            import grp
            import pwd
            user, group = pwd.getpwuid(os.getuid()).pw_name, grp.getgrgid(os.getgid()).gr_name
        except (ImportError, KeyError):
            user = group = 'odoo'
        return 'sudo chown -R %s:%s %s' % (user, group, parent)

    # ----------------------------------------------------------------- network
    @api.model
    def _http_get(self, url, accept=None, token=None, max_bytes=MAX_BYTES):
        """GET with at most 5 redirects, every hop checked against the allowed hosts, https only
        (plain http only to the operator's own test address)."""
        base_host = urllib.parse.urlparse(self._release_base()).netloc
        headers = {'User-Agent': 'fs-crew-updater', 'Accept': accept or 'application/json'}
        for hop in range(6):
            p = urllib.parse.urlparse(url)
            local_ok = bool(os.environ.get('FS_CREW_RELEASE_BASE')) and p.netloc == base_host
            if not (p.scheme == 'https' and p.hostname in ALLOWED_HOSTS) and not local_ok:
                raise UpdateError(self.env._('Refusing to download from %s.', p.netloc))
            h = dict(headers)
            if token and (p.hostname == 'api.github.com' or local_ok):
                h['Authorization'] = 'Bearer %s' % token  # never sent to the download host
            r = requests.get(url, headers=h, timeout=30, allow_redirects=False, stream=True)
            if r.status_code in (301, 302, 303, 307, 308):
                url = urllib.parse.urljoin(url, r.headers.get('Location', ''))
                continue
            if r.status_code == 404:
                raise UpdateError(self.env._('GitHub says there is no release there (404). If the repository is private, paste an access key in the settings.'))
            if r.status_code != 200:
                raise UpdateError(self.env._('GitHub answered %s.', r.status_code))
            buf = io.BytesIO()
            for chunk in r.iter_content(65536):
                buf.write(chunk)
                if buf.tell() > max_bytes:
                    raise UpdateError(self.env._('The download is larger than allowed.'))
            return buf.getvalue()
        raise UpdateError(self.env._('Too many redirects.'))

    # ------------------------------------------------------------------- check
    @api.model
    def check_now(self):
        self._require_admin()
        token = self._param(P_TOKEN) or None
        try:
            raw = self._http_get('%s/repos/%s/releases/latest' % (self._release_base(), REPO), token=token, max_bytes=2 * 1024 * 1024)
            rel = json.loads(raw)
            tag = short_version(rel.get('tag_name', ''))
            if not tag:
                raise UpdateError(self.env._('The release has no version number.'))
            assets = {a.get('name'): a.get('url') or a.get('browser_download_url') for a in rel.get('assets', [])}
            zip_name = '%s-%s.zip' % (ADDON, tag)
            if zip_name not in assets or zip_name + '.sha256' not in assets:
                raise UpdateError(self.env._('The release does not contain %s and its checksum file.', zip_name))
            self._set_param(P_LATEST, json.dumps({
                'version': tag, 'notes': rel.get('body') or '', 'zip_url': assets[zip_name], 'sha_url': assets[zip_name + '.sha256'],
            }))
            self._set_param(P_ERROR, '')
        except UpdateError as e:
            self._set_param(P_ERROR, str(e.args[0]))
        except (requests.RequestException, ValueError) as e:
            self._set_param(P_ERROR, self.env._('Could not reach GitHub: %s', e))
        self._set_param(P_CHECKED, odoo.fields.Datetime.to_string(odoo.fields.Datetime.now()))
        return self.status()

    @api.model
    def _cron_check(self):
        try:
            self.sudo().check_now()
        except Exception:  # noqa: BLE001
            _logger.exception('FS Crew nightly update check failed')

    # --------------------------------------------------------------- the checks
    @api.model
    def _verify_package(self, zip_bytes, expected_sha, target_dir):
        """Unpacks into target_dir and runs every check on every module in the zip.
        Returns the new version. Raises UpdateError on any failure."""
        got = hashlib.sha256(zip_bytes).hexdigest()
        if got != expected_sha.strip().lower():
            raise UpdateError(self.env._('The download does not match its checksum, so it was not used.'))
        try:
            zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
        except zipfile.BadZipFile:
            raise UpdateError(self.env._('The download is not a valid zip file.'))
        names = zf.namelist()
        tops = {n.split('/')[0] for n in names if n}
        if ADDON not in tops or any(not t.startswith(PREFIX) for t in tops):
            raise UpdateError(self.env._('The zip must contain the %s folder (and only folders starting with %s).', ADDON, PREFIX))
        for n in names:
            if n.startswith('/') or '..' in n.split('/') or '\\' in n:
                raise UpdateError(self.env._('The zip contains an unsafe path (%s).', n))
        if sum(i.file_size for i in zf.infolist()) > 200 * 1024 * 1024:
            raise UpdateError(self.env._('The zip unpacks larger than allowed.'))
        os.makedirs(target_dir, exist_ok=True)
        zf.extractall(target_dir)
        installed = set(self.env['ir.module.module'].sudo().search([('state', '=', 'installed')]).mapped('name'))
        versions = set()
        for mod in sorted(tops):
            new_dir = os.path.join(target_dir, mod)
            mpath = os.path.join(new_dir, '__manifest__.py')
            if not os.path.isfile(mpath) or not os.path.isfile(os.path.join(new_dir, '__init__.py')):
                raise UpdateError(self.env._('%s is missing __manifest__.py or __init__.py.', mod))
            try:
                with open(mpath, encoding='utf-8') as f:
                    manifest = ast.literal_eval(f.read())
            except Exception:  # noqa: BLE001
                raise UpdateError(self.env._('The manifest of %s cannot be read.', mod))
            for key in ('name', 'version', 'depends', 'license'):
                if key not in manifest:
                    raise UpdateError(self.env._('The manifest of %s has no "%s".', mod, key))
            version = short_version(str(manifest['version']))
            if not re.fullmatch(r'\d+\.\d+\.\d+', version):
                raise UpdateError(self.env._('The version of %s ("%s") is not like 1.2.3.', mod, version))
            versions.add(version)
            if not compileall.compile_dir(new_dir, quiet=2, force=True, legacy=False):
                raise UpdateError(self.env._('A Python file in %s has a syntax error.', mod))
            for root, dirs, files in os.walk(new_dir):
                for d in list(dirs):
                    if d == '__pycache__':
                        shutil.rmtree(os.path.join(root, d), ignore_errors=True)
                        dirs.remove(d)
                for fn in files:
                    if fn.endswith('.xml'):
                        try:
                            ElementTree.parse(os.path.join(root, fn))
                        except ElementTree.ParseError as e:
                            raise UpdateError(self.env._('%s is not well formed XML (%s).', fn, e))
            for rel in list(manifest.get('data', [])) + list(manifest.get('demo', [])):
                if not os.path.isfile(os.path.join(new_dir, rel)):
                    raise UpdateError(self.env._('The manifest of %s lists %s but it is not in the release.', mod, rel))
            # only modules installed here need their apps present; a new part that is not installed here is just copied
            if mod in installed or mod == ADDON:
                missing = [d for d in manifest['depends'] if d != 'base' and d not in installed and d not in tops]
                if missing:
                    raise UpdateError(self.env._('This version needs these Odoo apps installed first: %s.', ', '.join(missing)))
        if len(versions) != 1:
            raise UpdateError(self.env._('The modules in the release do not share one version (%s).', ', '.join(sorted(versions))))
        new_version = versions.pop()
        if _ver_tuple(new_version) <= _ver_tuple(self._disk_version() or '0'):
            raise UpdateError(self.env._('Version %s is not newer than the one here (%s).', new_version, self._disk_version()))
        return new_version

    # ------------------------------------------------------------------ backup
    @api.model
    def _try_backup(self):
        """Odoo's own database backup into the server's data folder. Returns a plain sentence.
        Odoo refuses its backup when database tools are switched off (list_db = False, a normal hardening
        setting for a server on the internet). That setting is left alone; the notice says what to do instead."""
        if not odoo.tools.config['list_db']:
            return ('No automatic database backup: Odoo\'s database tools are switched off on this server, which is a good '
                    'security setting and was left alone. Before updating, take your own backup, for example a Proxmox snapshot of the container.')
        try:
            from odoo.service import db as service_db
            dest_dir = os.path.join(odoo.tools.config['data_dir'], 'fs_crew_backups')
            os.makedirs(dest_dir, exist_ok=True)
            dest = os.path.join(dest_dir, '%s-%s.zip' % (self.env.cr.dbname, odoo.fields.Datetime.now().strftime('%Y%m%d-%H%M%S')))
            with open(dest, 'wb') as out:
                service_db.dump_db(self.env.cr.dbname, out, 'zip')
            return 'Database backup saved: %s' % dest
        except Exception as e:  # noqa: BLE001
            _logger.warning('FS Crew backup not made: %s', e)
            return 'No database backup was made (%s). Take your usual backup first.' % e

    # -------------------------------------------------------------------- swap
    @api.model
    @_friendly
    def update_now(self):
        self._require_admin()
        if not self._self_update_enabled():
            raise UpdateError(self.env._('Updating from here is turned off for this install.'))
        problem = self._writable_problem()
        if problem:
            raise UpdateError(self.env._('Cannot update from here: %s', problem))
        if self._state_name() in ('restart', 'finish'):
            raise UpdateError(self.env._('An update is already waiting. Restart Odoo and finish it first.'))
        latest = self._latest()
        if not latest.get('version'):
            self.check_now()
            latest = self._latest()
        if not latest.get('version') or _ver_tuple(latest['version']) <= _ver_tuple(self._running_version() or '0'):
            raise UpdateError(self.env._('There is no newer version.'))
        token = self._param(P_TOKEN) or None
        zip_bytes = self._http_get(latest['zip_url'], accept='application/octet-stream', token=token)
        sha_text = self._http_get(latest['sha_url'], accept='application/octet-stream', token=token, max_bytes=4096).decode('utf-8', 'replace')
        m = re.search(r'\b[0-9a-fA-F]{64}\b', sha_text)
        if not m:
            raise UpdateError(self.env._('The checksum file is not readable.'))
        updates = self._updates_dir()
        staging = os.path.join(updates, 'staging')
        shutil.rmtree(staging, ignore_errors=True)
        try:
            new_version = self._verify_package(zip_bytes, m.group(0), staging)
            backup_note = self._try_backup()
            self._set_param(P_BACKUP, backup_note)
            self._swap_in(staging)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
        _logger.info('FS Crew %s installed on disk; restart needed', new_version)
        return self.status()

    @api.model
    def _swap_in(self, staging):
        """Moves every module's live folder to previous/ and puts the new one in its place.
        If anything fails, everything already moved is put back."""
        parent = os.path.dirname(self._addon_dir())
        previous = os.path.join(self._updates_dir(), 'previous')
        shutil.rmtree(previous, ignore_errors=True)
        os.makedirs(previous)
        mods = sorted(d for d in os.listdir(staging) if os.path.isdir(os.path.join(staging, d)))
        mods.sort(key=lambda n: n != ADDON)  # core first
        done = []  # (name, had_live)
        try:
            for name in mods:
                live = os.path.join(parent, name)
                had = os.path.isdir(live)
                if had:
                    os.rename(live, os.path.join(previous, name))
                done.append((name, had))
                os.rename(os.path.join(staging, name), live)
        except OSError as e:
            for name, had in reversed(done):
                live = os.path.join(parent, name)
                if os.path.isdir(live):
                    shutil.rmtree(live, ignore_errors=True)
                if had:
                    os.rename(os.path.join(previous, name), live)
            _logger.warning('FS Crew update swap failed (%s); everything was put back', e)
            raise UpdateError(self.env._(
                'Odoo could not swap the folders (%(err)s). Nothing was changed: your current version is still in place. '
                'Most likely a folder is owned by another user. Run this on the server, then try again: %(fix)s',
                err=e, fix=self._fix_line())) from e

    @api.model
    @_friendly
    def rollback(self):
        self._require_admin()
        problem = self._writable_problem()
        if problem:
            raise UpdateError(self.env._('Cannot go back from here: %s', problem))
        previous = os.path.join(self._updates_dir(), 'previous')
        if not os.path.isdir(os.path.join(previous, ADDON)):
            raise UpdateError(self.env._('There is no previous version kept.'))
        parent = os.path.dirname(self._addon_dir())
        hold = os.path.join(self._updates_dir(), 'swap')
        shutil.rmtree(hold, ignore_errors=True)
        os.makedirs(hold)
        for name in sorted(os.listdir(previous)):
            live = os.path.join(parent, name)
            if os.path.isdir(live):
                os.rename(live, os.path.join(hold, name))
            os.rename(os.path.join(previous, name), live)
            if os.path.isdir(os.path.join(hold, name)):
                os.rename(os.path.join(hold, name), os.path.join(previous, name))  # so "go back" can be undone
        shutil.rmtree(hold, ignore_errors=True)
        return self.status()

    @api.model
    @_friendly
    def finish_update(self):
        """After the restart: refresh the apps list, then run Odoo's own upgrade for every FS Crew module that needs it, core first."""
        self._require_admin()
        if self._state_name() != 'finish':
            raise UpdateError(self.env._('There is no update waiting to be finished.'))
        self.env['ir.module.module'].sudo().update_list()
        mods = self._modules_needing_upgrade()
        return mods.button_immediate_upgrade()

    @api.model
    def _systemd_restart_policy(self):
        """The service's Restart= setting ('always', 'no', ...), or None when it cannot be read."""
        import subprocess
        try:
            out = subprocess.run(['systemctl', 'show', '-p', 'Restart', '--value', self._systemd_unit()], capture_output=True, text=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return None
        val = (out.stdout or '').strip()
        return val if out.returncode == 0 and val else None

    @api.model
    def _restart_mode(self):
        """How the Restart button works here: ('in_place' | 'supervisor' | 'unsure' | 'blocked', plain-words note).
        in_place: Odoo restarts itself (single-process Odoo). supervisor: Odoo exits cleanly and systemd or Docker
        starts it again, which needs a restart policy (multi-process Odoo has no safe in-place restart)."""
        if not odoo.tools.config['workers']:
            return 'in_place', ''
        policy = self._systemd_restart_policy()
        if policy in ('always', 'on-success'):
            return 'supervisor', ''
        if policy is not None:
            unit = self._systemd_unit()
            fix = ("sudo mkdir -p /etc/systemd/system/%(u)s.service.d && printf '[Service]\\nRestart=always\\n' | "
                   "sudo tee /etc/systemd/system/%(u)s.service.d/restart.conf >/dev/null && sudo systemctl daemon-reload") % {'u': unit}
            return 'blocked', 'Odoo runs with several workers, so it needs the service set to start itself again after it stops. Run this once on the server, then the button works: ' + fix
        if os.path.exists('/.dockerenv'):
            return 'unsure', 'Odoo runs with several workers, so Docker must start the container again after it stops (restart policy "unless-stopped"). I cannot check that from inside the container.'
        return 'unsure', 'Odoo runs with several workers, so the service must start itself again after it stops, and I cannot check that here.'

    @api.model
    def _restart_now(self):
        """Stops or restarts this Odoo; see _restart_mode. Overridden by tests."""
        mode, _note = self._restart_mode()
        if mode == 'in_place':
            from odoo.service import server
            # Odoo starts itself again as "python <args>" looked up on PATH. Put the folder of the Python
            # that is running now first, so a virtualenv install restarts with its own Python, not the system one.
            os.environ['PATH'] = os.path.dirname(sys.executable) + os.pathsep + os.environ.get('PATH', '')
            server.restart()
        else:
            import signal
            os.kill(os.getppid(), signal.SIGTERM)  # a worker's parent is the master: it stops cleanly, the supervisor starts it again

    @api.model
    @_friendly
    def restart_odoo(self):
        """Restarts Odoo a moment after this call returns, so the page gets its answer first."""
        self._require_admin()
        mode, note = self._restart_mode()
        if mode == 'blocked':
            raise UpdateError(note)
        _logger.warning('FS Crew: restart requested by %s (%s)', self.env.user.login, mode)
        threading.Timer(2.0, self._restart_now).start()
        return {'restarting': True, 'mode': mode, 'note': note}

    @api.model
    @_friendly
    def refresh_apps_list(self):
        """So a new FS Crew part that arrived with an update shows up under Apps."""
        self._require_admin()
        self.env['ir.module.module'].sudo().update_list()
        return self.status()

    # ------------------------------------------------------------------ status
    @api.model
    def status(self):
        """Everything the settings page and the banner show."""
        self._require_admin()
        latest = self._latest()
        problem = self._writable_problem()
        return {
            'state': self._state_name(),
            'running': self._running_version(),
            'disk': self._disk_version(),
            'db': self._db_version(),
            'modules': self._modules_info(),
            'not_installed': self._modules_not_installed(),
            'latest': latest.get('version', ''),
            'notes': latest.get('notes', ''),
            'last_checked': self._param(P_CHECKED),
            'check_error': self._param(P_ERROR),
            'writable': problem is None,
            'writable_problem': problem or '',
            'fix_line': self._fix_line() if problem else '',
            'restart_line': self._restart_line(),
            'restart_mode': self._restart_mode()[0],
            'restart_note': self._restart_mode()[1],
            'backup': self._param(P_BACKUP),
            'can_rollback': os.path.isdir(os.path.join(self._updates_dir(), 'previous', ADDON)),
            'self_update': self._self_update_enabled(),
        }

    @api.model
    def banner_state(self):
        """Tiny answer for the banner: the state only, and only for administrators."""
        if not self.env.user.has_group('base.group_system'):
            return {'state': 'none'}
        s = self._state_name()
        return {'state': s, 'latest': self._latest().get('version', ''), 'running': self._running_version()}

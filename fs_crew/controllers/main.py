import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Restarting Odoo</title>
<style>body{font-family:system-ui,sans-serif;max-width:32rem;margin:15vh auto;padding:0 1rem;color:#222}
h1{font-size:1.4rem}#msg{color:#555}.btn{display:inline-block;margin-top:1rem;padding:.5rem 1rem;background:#714B67;color:#fff;border-radius:4px;text-decoration:none}</style></head>
<body><h1>Restarting Odoo&hellip;</h1>
<p id="msg">This takes about a minute. This page opens Odoo again by itself.</p>
<a id="go" class="btn" href="%(back)s" style="display:none">Open Odoo</a>
<script>
const t0 = Date.now(); let sawDown = false;
async function finish() {
  // After a restart the new files are running but the database is still the old one. Finish the upgrade here,
  // so no page ever runs new code on an old database.
  document.getElementById('msg').textContent = 'Odoo is back. Finishing the upgrade (about a minute)...';
  try {
    const r = await fetch('/fs_crew/finish', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({jsonrpc: '2.0', method: 'call', params: {}})});
    const j = await r.json();
    const res = j.result || {};
    if (res.ok === false) {
      document.getElementById('msg').textContent = 'The upgrade did not finish: ' + (res.error || 'unknown reason') + ' Open Settings > FS Crew and press Finish update, or ask for help.';
      document.getElementById('go').style.display = 'inline-block'; return;
    }
  } catch (e) { /* the page can drop while Odoo reloads; the upgrade still runs, so carry on */ }
  location.href = %(back_js)s;
}
async function tick() {
  let up = false;
  try { const r = await fetch('/web/health', {cache: 'no-store'}); up = r.ok; } catch (e) { up = false; }
  if (!up) sawDown = true;
  const s = (Date.now() - t0) / 1000;
  if (up && (sawDown || s > 25)) { finish(); return; }
  if (s > 150) {
    document.getElementById('msg').textContent = 'Odoo is taking longer than usual to come back. If this stays, check the server.';
    document.getElementById('go').style.display = 'inline-block'; return;
  }
  setTimeout(tick, 2000);
}
setTimeout(tick, 2500);
</script></body></html>"""


class FsCrewRestart(http.Controller):

    @http.route('/fs_crew/restarting', type='http', auth='user')
    def restarting(self, **kw):
        if not request.env.user.has_group('base.group_system'):
            return request.not_found()
        import json
        back = '/odoo/action-base_setup.action_general_configuration'
        return request.make_response(PAGE % {'back': back, 'back_js': json.dumps(back)}, headers=[('Content-Type', 'text/html; charset=utf-8')])

    @http.route('/fs_crew/finish', type='jsonrpc', auth='user')
    def finish(self, **kw):
        """Runs the "Finish update" step for the restart page. Does nothing unless an update is waiting."""
        if not request.env.user.has_group('base.group_system'):
            return {'ok': False, 'error': 'Only an Odoo administrator can do this.'}
        updater = request.env['fs_crew.updater']
        if updater._state_name() != 'finish':
            return {'ok': True, 'done': False}
        try:
            updater.finish_update()
        except Exception as e:  # noqa: BLE001
            _logger.exception('FS Crew: finishing the upgrade after the restart failed')
            return {'ok': False, 'error': str(getattr(e, 'args', [e])[0] if getattr(e, 'args', None) else e)}
        return {'ok': True, 'done': True}

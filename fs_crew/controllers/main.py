from odoo import http
from odoo.http import request

PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Restarting Odoo</title>
<style>body{font-family:system-ui,sans-serif;max-width:32rem;margin:15vh auto;padding:0 1rem;color:#222}
h1{font-size:1.4rem}#msg{color:#555}.btn{display:inline-block;margin-top:1rem;padding:.5rem 1rem;background:#714B67;color:#fff;border-radius:4px;text-decoration:none}</style></head>
<body><h1>Restarting Odoo&hellip;</h1>
<p id="msg">This takes about a minute. This page opens Odoo again by itself.</p>
<a id="go" class="btn" href="%(back)s" style="display:none">Open Odoo</a>
<script>
const t0 = Date.now(); let sawDown = false;
async function tick() {
  let up = false;
  try { const r = await fetch('/web/health', {cache: 'no-store'}); up = r.ok; } catch (e) { up = false; }
  if (!up) sawDown = true;
  const s = (Date.now() - t0) / 1000;
  if (up && (sawDown || s > 25)) { location.href = %(back_js)s; return; }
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

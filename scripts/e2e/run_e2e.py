import json, os, signal, subprocess, sys, time, urllib.request, http.cookiejar
ROOT = os.environ.get('ODOO_TEST_ROOT', '/home/claude/odoo-test')
env = dict(os.environ, FS_CREW_RELEASE_BASE='http://127.0.0.1:9099')
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def rpc(url, params):
    req = urllib.request.Request('http://127.0.0.1:8069' + url, json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params}).encode(), {'Content-Type': 'application/json'})
    r = json.load(op.open(req, timeout=300))
    if 'error' in r: raise RuntimeError(r['error']['data']['message'])
    return r['result']

def call(model, method, args=None):
    return rpc('/web/dataset/call_kw', {'model': model, 'method': method, 'args': args or [], 'kwargs': {}})

proc = None
def start():
    global proc
    proc = subprocess.Popen([f'{ROOT}/venv/bin/python', f'{ROOT}/odoo/odoo-bin', '-c', f'{ROOT}/odoo.conf', '-d', 't1', '--log-level=warn', '--workers=0'], env=env, stdout=open(f'{ROOT}/e2e/odoo.log', 'a'), stderr=subprocess.STDOUT)
    for _ in range(120):
        try:
            urllib.request.urlopen('http://127.0.0.1:8069/web/login', timeout=3); break
        except Exception: time.sleep(1)
    rpc('/web/session/authenticate', {'db': 't1', 'login': 'admin', 'password': 'admin'})
def stop():
    proc.send_signal(signal.SIGINT); proc.wait(timeout=60)

step = lambda s: print('\n== ' + s, flush=True)
def show(st): print({k: st[k] for k in ('state', 'running', 'disk', 'db', 'latest', 'writable', 'can_rollback')}, flush=True)

start()
step('1. status call as any user'); print(call('fs_crew.status', 'get_status'))
step('2. settings page numbers before'); st = call('fs_crew.updater', 'status'); show(st); assert st['state'] == 'current' and st['running'] == '0.2.0', st
step('3. check for update'); st = call('fs_crew.updater', 'check_now'); show(st); assert st['state'] == 'available' and st['latest'] == '0.9.0', st; print('notes:', st['notes'])
step('4. Update now'); st = call('fs_crew.updater', 'update_now'); show(st); print(st['backup']); assert st['state'] == 'restart'
print(' restart line:', st['restart_line'])
step('5. rollback BEFORE restart'); st = call('fs_crew.updater', 'rollback'); show(st); assert st['disk'] == '0.2.0' and st['state'] in ('current', 'available')
step('5b. update again'); st = call('fs_crew.updater', 'update_now'); show(st); assert st['state'] == 'restart'
step('6. restart Odoo'); stop(); start()
st = call('fs_crew.updater', 'status'); show(st); assert st['state'] == 'finish', st
step('7. Finish update'); r = call('fs_crew.updater', 'finish_update'); print(r)
# registry reloaded; reconnect
rpc('/web/session/authenticate', {'db': 't1', 'login': 'admin', 'password': 'admin'})
st = call('fs_crew.updater', 'status'); show(st); assert st['state'] == 'current' and st['db'] == '0.9.0', st
fields = call('fs_crew.maintenance.plan', 'fields_get'); assert 'internal_note' in fields; print('new 0.9.0 field is live: internal_note')
assert set(st['modules'].values()) == {'0.9.0'} and len(st['modules']) == 2, st['modules']; print('both modules upgraded:', st['modules'])
step('8. rollback AFTER finishing + restart'); st = call('fs_crew.updater', 'rollback'); show(st); assert st['state'] == 'restart'
stop(); start()
st = call('fs_crew.updater', 'status'); show(st); print('old code running against the newer database:', st['state'])
print(call('fs_crew.status', 'get_status'))
stop()
print('\nE2E OK')

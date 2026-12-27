#!/usr/bin/env python3
"""Media server self-test (installer phase 6, nightly timer, control-page button).

Prints one line per check (PASS / FAIL / INFO) and a SUMMARY line. Never prints secrets.
Exit 0 = everything passed, 1 = something failed.
  sudo python3 /srv/media/installer/lib/selftest.py [--killswitch] [--no-wait]
    --killswitch   also run the VPN kill-switch drill (downloads pause 1-2 minutes)
    --no-wait      don't wait for containers that are still starting (default: wait up to 20 min)
"""
import json, os, re, shutil, ssl, subprocess, sys, time, urllib.error, urllib.request

ROOT = os.environ.get('MEDIA_ROOT', '/srv/media')
HERE = os.path.dirname(os.path.abspath(__file__))
results = []


def env():
    out = {}
    for line in open(f'{ROOT}/.env'):
        if '=' in line and not line.startswith('#'):
            k, v = line.rstrip('\n').split('=', 1); out[k] = v
    return out


E = env()
DL = bool(E.get('VPN_PROVIDER')) or E.get('LAB_NOVPN') == '1'


def check(name, ok, detail=''):
    results.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + name + (f' - {detail}' if detail else ''), flush=True)


def info(msg):
    print('INFO ' + msg, flush=True)


def sh(cmd, timeout=120):
    try:
        return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, '', 'timeout')


def http(url, method='GET', headers=None, body=None, timeout=60, verify=True):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, method=method, headers=headers or {}, data=data)
    if body is not None:
        req.add_header('Content-Type', 'application/json')
    ctx = None if verify else ssl._create_unverified_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            t = r.read()
            return r.status, (json.loads(t) if t[:1] in (b'{', b'[') else t)
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:
        return 0, str(e)[:160]


def running(name):
    return sh(['docker', 'inspect', '-f', '{{.State.Running}}', name]).stdout.strip() == 'true'


# ------------------------------------------------------------------ 1. containers
def containers():
    names = sh(f'cd {ROOT} && docker compose ps -a --format "{{{{.Name}}}}"').stdout.split()
    wait = 0 if '--no-wait' in sys.argv else 120          # byparr's first health check runs ~15 min after start
    st = {}
    for _ in range(max(wait, 1)):
        st = {l.split('\t')[0]: l.split('\t')[1] for l in
              sh("docker ps -a --format '{{.Names}}\t{{.Status}}'").stdout.splitlines() if '\t' in l}
        if not any('health: starting' in st.get(n, '') for n in names):
            break
        if wait:
            time.sleep(10)
    starting = [n for n in names if 'health: starting' in st.get(n, '')]
    bad = [n for n in names if not st.get(n, '').startswith('Up') or '(unhealthy)' in st.get(n, '')]
    check('all containers up and healthy', names and not bad,
          ', '.join(f'{n}: {st.get(n, "missing")}' for n in bad) or f'{len(names)} containers')
    if starting:
        info('still starting (not counted as failures): ' + ', '.join(starting))


# ------------------------------------------------------------------ 2. server basics
def server():
    sync = sh(['timedatectl', 'show', '-p', 'NTPSynchronized', '--value']).stdout.strip() or '?'
    tz = sh(['timedatectl', 'show', '-p', 'Timezone', '--value']).stdout.strip() or '?'
    check('clock synced', sync == 'yes', f'time zone {tz}')
    check('time zone matches the apps', tz == E.get('TZ'), f'server {tz}, apps {E.get("TZ")}')
    for label, path in (('system disk', '/'), ('media folder', E.get('MEDIA_DIR', f'{ROOT}/data'))):
        try:
            u = shutil.disk_usage(path)
            gb = u.free / 1e9
            check(f'{label} has free space', gb >= 10 and u.free / u.total >= 0.05, f'{gb:.0f} GB free of {u.total / 1e9:.0f} GB')
        except OSError as e:
            check(f'{label} has free space', False, str(e))
    if DL and running('sonarr'):
        r = sh(['docker', 'exec', 'sonarr', 'sh', '-c', 'touch /data/.selftest && rm -f /data/.selftest'])
        check('apps can write to the media folder', r.returncode == 0, r.stderr.strip()[:120])


# ------------------------------------------------------------------ 3. apps answer, keys work
def apps():
    st, j = http('http://127.0.0.1:8096/System/Info/Public')
    check('Jellyfin answers', st == 200 and isinstance(j, dict), f'HTTP {st}')
    st, _ = http('http://127.0.0.1:8096/Library/VirtualFolders',
                 headers={'Authorization': f'MediaBrowser Token="{E.get("JELLYFIN_API_KEY", "")}"'})
    check('Jellyfin API key works', st == 200, f'HTTP {st}')
    if not DL:
        return
    st, _ = http('http://127.0.0.1:5055/api/v1/status')
    check('Seerr answers', st == 200, f'HTTP {st}')
    for name, port, ver, key in (('Sonarr', 8989, 'v3', 'SONARR_API_KEY'), ('Radarr', 7878, 'v3', 'RADARR_API_KEY'),
                                 ('Prowlarr', 9696, 'v1', 'PROWLARR_API_KEY')):
        ok = False
        for _ in range(12):                 # apps behind gluetun may still be coming back
            st, _ = http(f'http://127.0.0.1:{port}/api/{ver}/system/status', headers={'X-Api-Key': E.get(key, '')})
            if st == 200:
                ok = True; break
            time.sleep(5)
        check(f'{name} answers (API key works)', ok, f'HTTP {st}')
    st, j = http(f'http://127.0.0.1:8081/api?mode=version&output=json&apikey={E.get("SABNZBD_API_KEY", "")}')
    check('SABnzbd answers (API key works)', st == 200 and isinstance(j, dict) and 'version' in j, f'HTTP {st}')
    st, _ = http('http://127.0.0.1:6767/api/system/status', headers={'X-API-KEY': E.get('BAZARR_API_KEY', '')})
    check('Bazarr answers (API key works)', st == 200, f'HTTP {st}')


# ------------------------------------------------------------------ 4. app-to-app connections
def links():
    if not DL:
        return
    pk = {'X-Api-Key': E.get('PROWLARR_API_KEY', '')}
    st, items = http('http://127.0.0.1:9696/api/v1/applications', headers=pk)
    for it in items if st == 200 and isinstance(items, list) else []:
        s, _ = http('http://127.0.0.1:9696/api/v1/applications/test', 'POST', headers=pk, body=it)
        check(f'Prowlarr -> {it["name"]}', s in (200, 204), f'HTTP {s}')
    st, idx = http('http://127.0.0.1:9696/api/v1/indexer', headers=pk)
    n = len(idx) if st == 200 and isinstance(idx, list) else 0
    (info if n == 0 else lambda m: None)('Prowlarr has no indexers yet, so nothing can be searched (the owner adds them)')
    for app, port, key in (('Sonarr', 8989, 'SONARR_API_KEY'), ('Radarr', 7878, 'RADARR_API_KEY')):
        h = {'X-Api-Key': E.get(key, '')}
        st, items = http(f'http://127.0.0.1:{port}/api/v3/downloadclient', headers=h)
        for it in items if st == 200 and isinstance(items, list) else []:
            s, _ = http(f'http://127.0.0.1:{port}/api/v3/downloadclient/test', 'POST', headers=h, body=it)
            check(f'{app} -> {it["name"]}', s in (200, 204), f'HTTP {s}')
        st, rf = http(f'http://127.0.0.1:{port}/api/v3/rootfolder', headers=h)
        ok = st == 200 and isinstance(rf, list) and rf and all(r.get('accessible', True) for r in rf)
        check(f'{app} media folder reachable', ok, ', '.join(r.get('path', '?') for r in rf) if isinstance(rf, list) else f'HTTP {st}')
    sk = {'X-Api-Key': E.get('SEERR_API_KEY', '')}
    for a in ('radarr', 'sonarr'):
        st, servers = http(f'http://127.0.0.1:5055/api/v1/settings/{a}', headers=sk)
        for srv in (servers or [])[:1] if st == 200 and isinstance(servers, list) else []:
            s, _ = http(f'http://127.0.0.1:5055/api/v1/settings/{a}/test', 'POST', headers=sk,
                        body={k: srv[k] for k in ('hostname', 'port', 'apiKey', 'useSsl', 'baseUrl') if k in srv})
            check(f'Seerr -> {a.capitalize()}', s == 200, f'HTTP {s}')


# ------------------------------------------------------------------ 5. VPN
def vpn():
    if not DL:
        return
    if not E.get('VPN_PROVIDER'):
        info('LAB MODE: the download apps have no VPN (compose.lab-novpn.yaml), VPN checks skipped')
        return
    args = [sys.executable, f'{HERE}/vpn-test.py'] + (['--killswitch'] if '--killswitch' in sys.argv else [])
    r = sh(args, 600)
    for line in r.stdout.splitlines():
        if line.startswith(('PASS ', 'FAIL ')):
            check(line[5:], line.startswith('PASS'))
        elif line.startswith('INFO '):
            print(line, flush=True)
    if r.returncode not in (0, 1):
        check('VPN test ran', False, r.stderr.strip()[:160])
    if '--killswitch' not in sys.argv:
        info('kill-switch drill not run (use --killswitch, or the control page button)')


# ------------------------------------------------------------------ 6. remote access + HTTPS
def remote():
    r = sh(['tailscale', 'status', '--json']) if shutil.which('tailscale') else None
    st = json.loads(r.stdout) if r and r.returncode == 0 else {}
    if st.get('BackendState', 'NoState') in ('NoState', 'NeedsLogin', 'Stopped'):
        if E.get('TS_NAME'):          # it worked before: that is a failure, not a choice
            check('Tailscale connected', False, 'it was set up on this server but is not connected (sudo tailscale up)')
            return
        info('Tailscale not connected: remote access and HTTPS checks skipped')
        return
    me = st.get('Self') or {}
    check('Tailscale connected', me.get('Online', False), me.get('DNSName', '').rstrip('.'))
    exp = me.get('KeyExpiry')
    if exp:
        try:
            days = (time.mktime(time.strptime(exp[:19], '%Y-%m-%dT%H:%M:%S')) - time.time()) / 86400
            if days < 30:
                check('Tailscale key not about to expire', False, f'{days:.0f} days left: disable key expiry in the admin console')
            else:
                info(f'Tailscale key expires in {days:.0f} days (owner: disable key expiry for this server)')
        except ValueError:
            pass
    name = E.get('TS_NAME')
    if not name:
        info('HTTPS not set up (installer phase 4)')
        return
    served = dict(e.split(':') for e in E.get('HTTPS_PORTS', '').split() if ':' in e)
    expected = ['jellyfin', 'mediactl', 'claude-center', 'gatus'] + (
        ['seerr', 'sonarr', 'radarr', 'prowlarr', 'qbittorrent', 'sabnzbd', 'bazarr'] if DL else [])
    missing = [a for a in expected if running(a) and a not in served]
    check('every app has an HTTPS address', not missing, ('missing: ' + ', '.join(missing)) if missing else f'{len(served)} apps')
    for app, hp in served.items():
        url = f'https://{name}' + ('' if hp == '443' else f':{hp}') + '/'
        st, _ = http(url, timeout=20)
        check(f'HTTPS {app}', st in (200, 301, 302, 303, 307, 401), f'{url} -> {st}')
    r = sh(f'echo | openssl s_client -servername {name} -connect {name}:443 2>/dev/null | openssl x509 -noout -enddate', 30)
    m = re.search(r'notAfter=(.+)', r.stdout)
    days = int((time.mktime(time.strptime(m.group(1).strip(), '%b %d %H:%M:%S %Y %Z')) - time.time()) / 86400) if m else -1
    check('HTTPS certificate valid > 14 days', days > 14, f'{days} days left (Tailscale renews it automatically)')


def claude():
    st, _ = http('http://127.0.0.1:3004/')
    check('Claude panel answers (login required)', st == 401, f'HTTP {st}')
    r = sh(['docker', 'exec', 'claude-center', 'ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', 'media', 'sudo -n true'], 30)
    on = sh(['media-bot', 'status']).stdout.startswith('Claude bot access: ON')
    if on:
        check('Claude can work on the server (ssh media + sudo)', r.returncode == 0, r.stderr.strip()[:120])
    else:
        info('Claude bot access is switched OFF (sudo media-bot on to allow it)')


# ------------------------------------------------------------------ 7. control center + Claude access
def control():
    if not running('mediactl'):
        info('control center not installed (phase 5)')
        return
    check('control page runner running', sh(['systemctl', 'is-active', '--quiet', 'mediactl-runner']).returncode == 0)
    st, j = http('http://127.0.0.1:3003/healthz')
    check('control page answers', st == 200 and isinstance(j, dict) and j.get('runner_ok'), f'HTTP {st}')
    if E.get('CLAUDE') != 'no':       # the Claude helper is optional
        claude()

    def red():
        st, eps = http('http://127.0.0.1:3002/api/v1/endpoints/statuses')
        eps = eps if st == 200 and isinstance(eps, list) else None
        return st, eps, {e['name']: e['results'][-1].get('timestamp') for e in eps or []
                         if e.get('results') and not e['results'][-1].get('success')}
    st, eps, bad = red()
    if bad and '--no-wait' not in sys.argv:       # a red result can be a moment's hiccup (restart, boot): wait for the next look
        first, end = bad, time.time() + 150       # monitors look every 1-2 minutes
        while time.time() < end and any(bad.get(n) == t for n, t in first.items()):
            time.sleep(5)
            st, eps, bad = red()
    if eps is not None:
        check('Gatus monitors all green', not bad, ', '.join(bad) or f'{len(eps)} monitors')
    else:
        check('Gatus answers', False, f'HTTP {st}')


if __name__ == '__main__':
    print(f'Media server self-test  {time.strftime("%Y-%m-%d %H:%M %Z")}', flush=True)
    for part in (containers, server, apps, links, vpn, remote, control):
        try:
            part()
        except Exception as e:      # one broken part must not hide the others
            check(f'{part.__name__} checks ran', False, str(e)[:160])
    print(f'SUMMARY {sum(results)}/{len(results)} checks passed', flush=True)
    sys.exit(0 if all(results) else 1)

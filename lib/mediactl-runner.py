#!/usr/bin/env python3
"""mediactl runner (root, systemd: mediactl-runner.service). Part of the media stack installer.

The control page (container 'mediactl', port 3003) has no Docker or root access.
It only reads the status files this runner writes and drops small request files into a queue.
This runner:
  * writes  <root>/control/data/state/{containers,vpn,actions}.json  (containers every 15 s, VPN every 5 min)
  * runs requests from <root>/control/data/queue/, one at a time, but ONLY the fixed actions in ACTIONS below
    (restart only for container names that exist). Output goes to <root>/control/data/runs/<id>.log
Helper mode (used by some actions):  mediactl-runner.py --do jellyfin-scan | seerr-scan | recyclarr | restart NAME
"""
import json, os, re, shutil, subprocess, sys, threading, time

ROOT = os.environ.get('MEDIA_ROOT', '/srv/media')
D = f'{ROOT}/control/data'
Q, R, S = f'{D}/queue', f'{D}/runs', f'{D}/state'
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
C = f'{ROOT}/config'
PY = sys.executable or '/usr/bin/python3'
ME = os.path.abspath(__file__)
KEEP_RUNS = 40
NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$')
ID_RE = re.compile(r'^[0-9a-f]{32}$')
GLUETUN = 'gluetun'


def env():
    """Settings and keys from .env (root only). Values are used, never printed."""
    out = {}
    try:
        for line in open(f'{ROOT}/.env'):
            if '=' in line and not line.startswith('#'):
                k, v = line.rstrip('\n').split('=', 1); out[k] = v
    except OSError:
        pass
    return out


def downloads_enabled():
    e = env()
    return bool(e.get('VPN_PROVIDER')) or e.get('LAB_NOVPN') == '1'


# key: (label, description, confirm text or '', command); download-related ones only when the download apps exist
ACTIONS = {
    'selftest': ('Run self-test', 'Checks everything: apps, keys, app connections, VPN, HTTPS, disk space, monitoring. '
                 'Usually under a minute (up to 20 right after restarts, while health checks settle).',
                 '', [PY, f'{SCRIPTS}/selftest.py']),
    'jellyfin_scan': ('Scan Jellyfin libraries', 'Tells Jellyfin to look for new and changed files in all libraries.',
                      '', [PY, ME, '--do', 'jellyfin-scan']),
}
if downloads_enabled():
    ACTIONS = {
        'vpn_check': ('Check VPN now', 'gluetun healthy, downloads leave via the VPN (not your home IP), exit country.',
                      '', [PY, f'{SCRIPTS}/vpn-test.py', '--state', f'{S}/vpn.json']),
        'vpn_test': ('Test kill switch', 'Cuts the VPN tunnel, proves nothing gets out, then restores gluetun and the apps behind it.',
                     'Downloads pause for about 1-2 minutes while the tunnel is cut and restored. Gatus may send a down/resolved alert pair. Continue?',
                     [PY, f'{SCRIPTS}/vpn-test.py', '--killswitch', '--state', f'{S}/killswitch.json']),
        'decluttarr': ('Run Decluttarr pass', 'Restarts Decluttarr so it checks for failed/stalled downloads immediately, then shows what it did.',
                       '', ['bash', '-c', 'T=$(date -u +%Y-%m-%dT%H:%M:%SZ); docker restart decluttarr >/dev/null && echo "Decluttarr restarted, waiting 90 s for its first pass..." '
                            '&& sleep 90 && (docker logs --since "$T" decluttarr 2>&1 | grep -E "^(INFO|WARNING|ERROR|VERBOSE)" | grep -v -i -e "application started" || echo "(nothing to report)")']),
        'recyclarr': ('Sync quality profiles', 'Recyclarr: re-applies the TRaSH quality profiles and custom formats to Sonarr and Radarr.',
                      '', [PY, ME, '--do', 'recyclarr']),
        **ACTIONS,
        'seerr_scan': ('Sync Seerr with Jellyfin', 'Runs Seerr\'s full Jellyfin scan so requests show as available.',
                       '', [PY, ME, '--do', 'seerr-scan']),
    }
RESTART_LABEL = 'Restart {name}'


def sh(cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, '', 'timeout')


def write_json(path, obj):
    tmp = f'{path}.{threading.get_ident()}.tmp'
    with open(tmp, 'w') as f:
        json.dump(obj, f)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


# ---------------------------------------------------------------- helper actions
def http_json(url, headers, method='GET'):
    import urllib.request
    req = urllib.request.Request(url, method=method, headers=headers, data=b'' if method == 'POST' else None)
    with urllib.request.urlopen(req, timeout=60) as r:
        t = r.read()
        return r.status, (json.loads(t) if t[:1] in (b'{', b'[') else None)


def do_helper(args):
    what = args[0]
    if what == 'recyclarr':
        e = env()
        r = subprocess.run(['docker', 'run', '--rm', '--network', 'media', '-v', f'{C}/recyclarr:/config',
                            '-e', f'SONARR_API_KEY={e.get("SONARR_API_KEY", "")}', '-e', f'RADARR_API_KEY={e.get("RADARR_API_KEY", "")}',
                            'ghcr.io/recyclarr/recyclarr:8.7.1', 'sync'], stdin=subprocess.DEVNULL)
        return r.returncode
    if what == 'jellyfin-scan':
        key = env().get('JELLYFIN_API_KEY', '')
        st, _ = http_json('http://127.0.0.1:8096/Library/Refresh', {'Authorization': f'MediaBrowser Token="{key}"'}, 'POST')
        print(f'Jellyfin library scan started (HTTP {st}). Progress shows in Jellyfin under Dashboard > Scheduled Tasks.')
        return 0 if st in (200, 204) else 1
    if what == 'seerr-scan':
        key = env().get('SEERR_API_KEY') or json.load(open(f'{C}/seerr/settings.json'))['main']['apiKey']
        h = {'X-Api-Key': key}
        st, _ = http_json('http://127.0.0.1:5055/api/v1/settings/jobs/jellyfin-full-scan/run', h, 'POST')
        print(f'Seerr "Jellyfin Full Library Scan" started (HTTP {st}).')
        for _ in range(60):
            time.sleep(5)
            _, jobs = http_json('http://127.0.0.1:5055/api/v1/settings/jobs', h)
            job = next((j for j in jobs or [] if j['id'] == 'jellyfin-full-scan'), {})
            if not job.get('running'):
                print('Seerr scan finished.')
                return 0
        print('Seerr scan is still running (it continues in the background).')
        return 0
    if what == 'restart':
        name = args[1]
        print(f'Restarting {name}...', flush=True)
        r = sh(['docker', 'restart', name], 300)
        print(r.stdout.strip() or r.stderr.strip(), flush=True)
        if r.returncode != 0:
            return 1
        if name == GLUETUN:
            for _ in range(36):
                time.sleep(5)
                if sh(['docker', 'inspect', name, '--format', '{{.State.Health.Status}}']).stdout.strip() == 'healthy':
                    break
            gid = sh(['docker', 'inspect', name, '--format', '{{.Id}}']).stdout.strip()
            deps = [n for n in sh(['docker', 'ps', '-a', '--format', '{{.Names}}']).stdout.split()
                    if sh(['docker', 'inspect', n, '--format', '{{.HostConfig.NetworkMode}}']).stdout.strip() in (f'container:{gid}', f'container:{name}')]
            print(f'gluetun is back; restarting the apps that use its network: {" ".join(deps)}', flush=True)
            if deps:
                sh(['docker', 'restart', *deps], 300)
        for _ in range(24):
            time.sleep(5)
            st = sh(['docker', 'inspect', name, '--format', '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}']).stdout.strip()
            if 'starting' not in st:
                break
        print(f'{name}: {st}')
        return 0 if st.startswith('running') and 'unhealthy' not in st else 1
    print('unknown helper'); return 2


# ---------------------------------------------------------------- status collection
_stats = {}


def collect_containers():
    ids = sh(['docker', 'ps', '-aq']).stdout.split()
    info = json.loads(sh(['docker', 'inspect', *ids]).stdout or '[]') if ids else []
    out = []
    for c in info:
        st = c['State']
        lab = c['Config'].get('Labels') or {}
        name = c['Name'].lstrip('/')
        out.append({
            'name': name, 'service': lab.get('com.docker.compose.service', ''), 'project': lab.get('com.docker.compose.project', ''),
            'state': st.get('Status'), 'health': (st.get('Health') or {}).get('Status'), 'started': st.get('StartedAt'),
            'finished': st.get('FinishedAt'), 'restarts': c.get('RestartCount', 0), 'exit_code': st.get('ExitCode'),
            'image': c['Config'].get('Image', '').split('@')[0], **_stats.get(name, {}),
        })
    with open('/proc/uptime') as f:
        up = float(f.read().split()[0])
    host = {'uptime_s': int(up), 'load': os.getloadavg()[0], 'cpus': os.cpu_count()}
    for key, path in (('disk', '/'), ('nas', env().get('MEDIA_DIR', f'{ROOT}/data'))):   # 'nas' = the media folder
        try:
            u = shutil.disk_usage(path); host[key] = {'free': u.free, 'total': u.total}
        except OSError:
            pass
    try:
        mem = dict(l.split(':') for l in open('/proc/meminfo'))
        host['mem'] = {'total': int(mem['MemTotal'].split()[0]) * 1024, 'available': int(mem['MemAvailable'].split()[0]) * 1024}
    except Exception:
        pass
    write_json(f'{S}/containers.json', {'checked': int(time.time()), 'containers': out, 'host': host})


def collect_stats():
    r = sh(['docker', 'stats', '--no-stream', '--format', '{{json .}}'], 60)
    new = {}
    for line in r.stdout.splitlines():
        try:
            s = json.loads(line)
            new[s['Name']] = {'cpu': s.get('CPUPerc', ''), 'mem': s.get('MemUsage', '').split(' / ')[0], 'mem_pct': s.get('MemPerc', '')}
        except Exception:
            pass
    if new:
        _stats.clear(); _stats.update(new)


busy = threading.Lock()   # actions and the periodic VPN check never overlap (the kill-switch drill would confuse it)


def collector():
    last_stats = last_vpn = 0
    while True:
        try:
            now = time.time()
            if now - last_stats > 30:
                collect_stats(); last_stats = now
            collect_containers()
            if 'vpn_check' in ACTIONS and now - last_vpn > 300 and busy.acquire(blocking=False):
                try:
                    sh([PY, f'{SCRIPTS}/vpn-test.py', '--state', f'{S}/vpn.json'], 120)
                finally:
                    busy.release()
                last_vpn = now
        except Exception as e:
            print(f'collector error: {e}', flush=True)
        time.sleep(15)


# ---------------------------------------------------------------- queue
def read_request(path):
    import stat
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)   # no symlinks, never block on a FIFO
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > 4096:
            return None
        return json.loads(os.read(fd, 4096))
    finally:
        os.close(fd)


def run_request(rid, req):
    action, arg = req.get('action'), req.get('arg')
    rec = {'id': rid, 'action': action, 'arg': None, 'requested': req.get('ts'), 'started': int(time.time()), 'status': 'running'}
    if action == 'restart':
        names = set(sh(['docker', 'ps', '-a', '--format', '{{.Names}}']).stdout.split())
        if not (isinstance(arg, str) and NAME_RE.match(arg) and arg in names):
            rec.update(status='rejected', finished=int(time.time()), label='Restart (unknown container)'); write_json(f'{R}/{rid}.json', rec)
            return
        rec.update(arg=arg, label=RESTART_LABEL.format(name=arg)); cmd = [PY, ME, '--do', 'restart', arg]
    elif action in ACTIONS:
        rec['label'] = ACTIONS[action][0]; cmd = ACTIONS[action][3]
    else:
        rec.update(status='rejected', finished=int(time.time()), label='Unknown action'); write_json(f'{R}/{rid}.json', rec)
        return
    write_json(f'{R}/{rid}.json', rec)
    with open(f'{R}/{rid}.log', 'w') as log:
        os.chmod(f'{R}/{rid}.log', 0o644)
        log.write(f'$ {rec["label"]}  ({time.strftime("%Y-%m-%d %H:%M:%S")})\n'); log.flush()
        try:
            p = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=7200, cwd=ROOT)
            code = p.returncode
        except subprocess.TimeoutExpired:
            code = 124; log.write('\n(timed out after 2 hours)\n')
        log.write(f'\n-- finished with exit code {code}\n')
    rec.update(status='ok' if code == 0 else 'failed', exit=code, finished=int(time.time()))
    write_json(f'{R}/{rid}.json', rec)
    if action in ('vpn_test', 'restart') or action == 'vpn_check':
        collect_containers()


def prune_runs():
    recs = sorted(f for f in os.listdir(R) if f.endswith('.json'))
    recs.sort(key=lambda f: os.path.getmtime(f'{R}/{f}'))
    for f in recs[:-KEEP_RUNS]:
        for ext in ('.json', '.log'):
            try:
                os.unlink(f'{R}/{f[:-5]}{ext}')
            except FileNotFoundError:
                pass


def main():
    for d, mode in ((R, 0o755), (S, 0o755)):
        os.makedirs(d, exist_ok=True); os.chmod(d, mode)
    write_json(f'{S}/actions.json', {k: {'label': v[0], 'description': v[1], 'confirm': v[2]} for k, v in ACTIONS.items()})
    threading.Thread(target=collector, daemon=True).start()
    print('mediactl runner started', flush=True)
    while True:
        try:
            files = sorted(f for f in os.listdir(Q) if f.endswith('.json'))
        except FileNotFoundError:
            files = []
        for f in files:
            path = f'{Q}/{f}'
            rid = f[:-5].split('-')[-1]
            try:
                req = read_request(path) if ID_RE.match(rid) else None
            except (OSError, ValueError):
                req = None
            try:
                os.unlink(path)
            except OSError:
                pass
            if not isinstance(req, dict):
                continue
            with busy:
                try:
                    run_request(rid, req)
                except Exception as e:
                    print(f'run {rid} error: {e}', flush=True)
            prune_runs()
        time.sleep(1)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--do':
        sys.exit(do_helper(sys.argv[2:]))
    main()

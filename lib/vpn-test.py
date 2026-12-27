#!/usr/bin/env python3
"""VPN check for the download apps, with an optional kill-switch drill.
  vpn-test.py                 check: gluetun healthy, downloads leave via a VPN IP (not the home IP), exit country
  vpn-test.py --killswitch    also: cut the tunnel, prove nothing gets out, then restore gluetun + the apps behind it
  --state FILE                also write the result as JSON (used by the control page)
Exit 0 = pass, 1 = fail. Never prints the home IP."""
import json, os, re, subprocess, sys, time

IPRE = re.compile(r'^\d{1,3}(\.\d{1,3}){3}$|^[0-9a-f:]{3,39}$', re.I)
SOURCES = ('https://api.ipify.org', 'https://icanhazip.com', 'https://ifconfig.me/ip')
PROBE = os.environ.get('VPN_PROBE', 'qbittorrent')   # any container that lives in gluetun's network namespace
GLUETUN = os.environ.get('VPN_CONTAINER', 'gluetun')


def sh(cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, '', 'timeout')


def public_ip(container=None, timeout=8):
    """First answer that looks like an IP, or '' if nothing got out."""
    for url in SOURCES:
        cmd = ['curl', '-s', '--max-time', str(timeout), url]
        r = sh((['docker', 'exec', container] if container else []) + cmd, timeout + 10)
        v = r.stdout.strip()
        if r.returncode == 0 and IPRE.match(v):
            return v
    return ''


def health(name):
    return sh(['docker', 'inspect', name, '--format', '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}']).stdout.strip() or 'missing'


def location(exit_ip):
    """Country/city from gluetun's own 'Public IP address is ...' log line (no extra lookups, no rate limits)."""
    r = sh(['docker', 'logs', '--tail', '5000', GLUETUN])
    log = r.stdout + r.stderr
    hits = re.findall(r'Public IP address is (\S+) \(([^)]*)\)', log)
    if not hits:
        return None, None
    ip, where = hits[-1]
    parts = [p.strip() for p in where.split(' - source')[0].split(',')]
    if ip != exit_ip:
        return None, None
    return parts[0] or None, (parts[1] if len(parts) > 1 else None)


def say(ok, msg):
    print(('PASS ' if ok else 'FAIL ') + msg, flush=True)
    return ok


def check():
    g = health(GLUETUN)
    home = public_ip()
    vpn = public_ip(PROBE)
    country, city = location(vpn) if vpn else (None, None)
    res = {'gluetun': g, 'exit_ip': vpn or None, 'country': country, 'city': city,
           'home_ip_known': bool(home), 'differs_from_home': bool(vpn) and vpn != home}
    ok = say(g == 'healthy', f'gluetun container {g}')
    ok &= say(bool(vpn), f'downloads reach the internet ({vpn})' if vpn else 'downloads cannot reach the internet')
    if vpn:
        ok &= say(vpn != home, 'download traffic uses the VPN IP, not the home IP' if vpn != home else 'DOWNLOAD TRAFFIC USES THE HOME IP')
    if country:
        print(f'INFO exit location: {country}' + (f', {city}' if city else ''), flush=True)
    res['ok'] = bool(ok)
    return res, home


def netns_dependents():
    gid = sh(['docker', 'inspect', GLUETUN, '--format', '{{.Id}}']).stdout.strip()
    out = []
    for line in sh(['docker', 'ps', '-a', '--format', '{{.Names}}']).stdout.split():
        mode = sh(['docker', 'inspect', line, '--format', '{{.HostConfig.NetworkMode}}']).stdout.strip()
        if gid and mode in (f'container:{gid}', f'container:{GLUETUN}'):
            out.append(line)
    return out


def restore():
    print('INFO restarting gluetun', flush=True)
    sh(['docker', 'restart', GLUETUN], 180)
    for _ in range(36):
        time.sleep(5)
        if health(GLUETUN) == 'healthy':
            break
    deps = netns_dependents()
    print(f'INFO gluetun {health(GLUETUN)}; restarting the apps behind it: {" ".join(deps)}', flush=True)
    if deps:
        sh(['docker', 'restart', *deps], 300)
    for _ in range(24):                       # give the apps up to 2 min to get back online
        time.sleep(5)
        if public_ip(PROBE):
            break


def tunnel_up():
    """True/False = state of the tunnel interface (missing counts as down), None = could not tell."""
    r = sh(['docker', 'exec', GLUETUN, 'sh', '-c',
            'for i in tun0 wg0; do [ -e /sys/class/net/$i/flags ] && cat /sys/class/net/$i/flags && exit 0; done; echo none'], 15)
    v = r.stdout.strip()
    if r.returncode != 0 or not v:
        return None
    return False if v == 'none' else bool(int(v, 16) & 1)


def attempt(*extra):
    """One connection try by IP address (so a dead DNS can't hide a leak): 'blocked', 'error', or 'out:<exit ip>'."""
    r = sh(['docker', 'exec', PROBE, 'curl', '-s', '--max-time', '2', *extra, 'https://1.1.1.1/cdn-cgi/trace'], 15)
    if r.returncode == 0:
        m = re.search(r'^ip=(\S+)', r.stdout, re.M)
        return 'out:' + (m.group(1) if m else '?')
    return 'blocked' if r.returncode in (7, 28) else 'error'      # 7 = cannot connect, 28 = timeout


def cut_and_probe(home, want=6, cuts=3):
    """Cut the tunnel and try to get out, normally and forced past the tunnel (eth0). Returns (ok, detail).
    gluetun reconnects by itself within seconds to a minute, so a try only counts when the tunnel was down
    before AND after it. Traffic through a reconnected tunnel is not a leak; the home IP always is.
    Too few counted tries is a failure, never a pass. The caller restores the tunnel."""
    blocked = 0
    for _ in range(cuts):
        sh(['docker', 'exec', GLUETUN, 'sh', '-c', 'ip link set tun0 down 2>/dev/null || ip link set wg0 down'])
        for _ in range(want * 2):
            for extra in ((), ('--interface', 'eth0')):
                before, got, after = tunnel_up(), attempt(*extra), tunnel_up()
                if got.startswith('out:'):
                    if home and got == 'out:' + home:
                        return False, 'LEAK: traffic left via the HOME IP'
                    if extra:
                        return False, 'LEAK: traffic got out around the tunnel'
                    if before is False and after is False:
                        return False, 'LEAK: traffic got out with the tunnel down'
                elif got == 'blocked' and before is False and after is False:
                    blocked += 1
            if blocked >= want:
                return True, f'{blocked} of {blocked} tries blocked while the tunnel was down'
            if tunnel_up():
                break                                             # gluetun reconnected: cut again
    return False, f'inconclusive: only {blocked} of {want} needed tries ran with the tunnel down'


def killswitch(home):
    steps = []
    print('INFO cutting the VPN tunnel (downloads pause for 1-2 minutes)', flush=True)
    blocked, detail = cut_and_probe(home)
    say(blocked, f'kill switch: {detail}')
    steps.append({'step': 'no traffic with tunnel down', 'ok': blocked})
    restore()
    vpn2 = public_ip(PROBE)
    back = say(bool(vpn2) and vpn2 != home, 'VPN restored, downloads back on the VPN IP' if vpn2 and vpn2 != home else 'VPN NOT RESTORED')
    steps.append({'step': 'VPN restored afterwards', 'ok': back})
    return blocked and back, steps


def main():
    state = sys.argv[sys.argv.index('--state') + 1] if '--state' in sys.argv else None
    res, home = check()
    if '--killswitch' in sys.argv:
        ks_ok, steps = (False, [{'step': 'pre-check (VPN must be up first)', 'ok': False}]) if not res['ok'] else killswitch(home)
        if not res['ok']:
            print('FAIL kill switch not tested: the VPN check above must pass first', flush=True)
        res = {'ok': bool(ks_ok), 'steps': steps, 'exit_ip': res['exit_ip'], 'country': res['country']}
    res['checked'] = int(time.time())
    print(('RESULT PASS' if res['ok'] else 'RESULT FAIL'), flush=True)
    if state:
        tmp = state + '.tmp'
        with open(tmp, 'w') as f:
            json.dump(res, f)
        os.chmod(tmp, 0o644)
        os.replace(tmp, state)
    sys.exit(0 if res['ok'] else 1)


if __name__ == '__main__':
    main()

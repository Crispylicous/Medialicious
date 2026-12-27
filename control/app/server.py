#!/usr/bin/env python3
"""mediactl web page (container 'mediactl', port 3003). Standard library only.

No Docker socket, no root, read-only filesystem. It can only:
  * read the status files the runner writes  (/data/state, /data/runs)
  * drop a request file into /data/queue     (the runner on the host decides whether to run it)
Login: password hash in /data/auth.json (installer sets it to the admin password; change with  sudo media-passwd)
"""
import hashlib, hmac, http.server, json, os, re, secrets, socketserver, threading, time, uuid
from urllib.parse import urlparse, parse_qs

D, APP = '/data', os.path.dirname(os.path.abspath(__file__))
AUTH = f'{D}/auth.json'
SESSION_AGE = 7 * 86400
STATIC = {'/': ('index.html', 'text/html; charset=utf-8'), '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
          '/style.css': ('style.css', 'text/css; charset=utf-8'), '/links.js': ('links.js', 'text/javascript; charset=utf-8')}
ID_RE = re.compile(r'^[0-9a-f]{32}$')
NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$')

sessions = {}          # token -> (expires, auth.json mtime at login)
fails = []             # timestamps of failed logins (global: this page has one user)
lock = threading.Lock()


def load(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def auth_mtime():
    try:
        return os.stat(AUTH).st_mtime
    except OSError:
        return None


def check_password(pw):
    a = load(AUTH)
    if not a or not isinstance(pw, str) or len(pw) > 200:
        return False
    h = hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(a['salt']), int(a['iterations']))
    return hmac.compare_digest(h.hex(), a['hash'])


class H(http.server.BaseHTTPRequestHandler):
    server_version = 'mediactl'
    sys_version = ''

    def log_message(self, fmt, *args):   # keep logs short; never log bodies
        if not self.path.startswith(('/api/state', '/api/runs/', '/healthz')):
            print(f'{self.address_string()} {self.command} {urlparse(self.path).path} {args[1] if len(args) > 1 else ""}', flush=True)

    # ---------------------------------------------------------- helpers
    def send(self, code, body, ctype='application/json', headers=()):
        data = body if isinstance(body, bytes) else (json.dumps(body) if ctype == 'application/json' else body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def token(self):
        for part in (self.headers.get('Cookie') or '').split(';'):
            k, _, v = part.strip().partition('=')
            if k == 'mctl':
                return v
        return None

    def authed(self):
        t = self.token()
        with lock:
            s = sessions.get(t) if t else None
            if not s:
                return False
            exp, mt = s
            if exp < time.time() or mt != auth_mtime():      # expired, or password changed since login
                sessions.pop(t, None)
                return False
            return True

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n > 4096:
            return None
        try:
            return json.loads(self.rfile.read(n) or b'{}')
        except ValueError:
            return None

    def same_origin(self):
        # CSRF guard on top of the SameSite=Strict cookie: our own page always sends this header,
        # and browsers won't let another site add a custom header without a CORS preflight we never allow.
        return self.headers.get('X-Mediactl') == '1'

    # ---------------------------------------------------------- GET
    def do_GET(self):
        u = urlparse(self.path)
        if u.path in STATIC:
            fn, ctype = STATIC[u.path]
            with open(f'{APP}/{fn}', 'rb') as f:
                return self.send(200, f.read(), ctype)
        if u.path == '/healthz':      # for Gatus: no details, only booleans
            vpn = load(f'{D}/state/vpn.json', {})
            cont = load(f'{D}/state/containers.json', {})
            fresh = time.time() - vpn.get('checked', 0) < 900
            return self.send(200, {'ok': True, 'runner_ok': time.time() - cont.get('checked', 0) < 120,
                                   'claude': any(c.get('name') == 'claude-center' and c.get('state') == 'running' for c in cont.get('containers') or []),
                                   'vpn_ok': bool(vpn.get('ok')) and fresh})
        if not u.path.startswith('/api/'):
            return self.send(404, {'error': 'not found'})
        if u.path == '/api/session':
            return self.send(200, {'authed': self.authed(), 'password_set': auth_mtime() is not None})
        if not self.authed():
            return self.send(401, {'error': 'login required'})
        if u.path == '/api/state':
            runs = []
            for f in sorted(os.listdir(f'{D}/runs'), key=lambda f: -os.path.getmtime(f'{D}/runs/{f}')) if os.path.isdir(f'{D}/runs') else []:
                if f.endswith('.json'):
                    r = load(f'{D}/runs/{f}')
                    if r:
                        runs.append(r)
                if len(runs) >= 15:
                    break
            queued = []
            for f in sorted(os.listdir(f'{D}/queue')) if os.path.isdir(f'{D}/queue') else []:
                q = load(f'{D}/queue/{f}')
                if q:
                    queued.append({'id': f[:-5].split('-')[-1], 'action': q.get('action'), 'arg': q.get('arg'), 'status': 'queued'})
            return self.send(200, {
                'actions': load(f'{D}/state/actions.json', {}),
                'status': load(f'{D}/state/containers.json', {}),
                'vpn': load(f'{D}/state/vpn.json', {}),
                'update': load(f'{D}/state/update.json', {}),
                'killswitch': load(f'{D}/state/killswitch.json', {}),
                'runs': runs, 'queued': queued, 'now': int(time.time()),
            })
        m = re.match(r'^/api/runs/([0-9a-f]{32})$', u.path)
        if m:
            rid = m.group(1)
            rec = load(f'{D}/runs/{rid}.json')
            if not rec:
                queued = any(f.endswith(f'-{rid}.json') for f in os.listdir(f'{D}/queue'))
                return self.send(200, {'run': {'id': rid, 'status': 'queued' if queued else 'unknown'}, 'log': '', 'offset': 0})
            try:
                off = max(0, int(parse_qs(u.query).get('offset', ['0'])[0]))
            except ValueError:
                off = 0
            try:
                with open(f'{D}/runs/{rid}.log', 'rb') as f:
                    f.seek(off)
                    chunk = f.read(256 * 1024)
            except OSError:
                chunk = b''
            return self.send(200, {'run': rec, 'log': chunk.decode('utf-8', 'replace'), 'offset': off + len(chunk)})
        return self.send(404, {'error': 'not found'})

    # ---------------------------------------------------------- POST
    def do_POST(self):
        u = urlparse(self.path)
        if not self.same_origin():
            return self.send(403, {'error': 'bad origin'})
        b = self.body()
        if b is None:
            return self.send(400, {'error': 'bad request'})
        if u.path == '/api/login':
            now = time.time()
            with lock:
                fails[:] = [t for t in fails if now - t < 600]
                if len(fails) >= 10:
                    return self.send(429, {'error': 'Too many attempts. Wait 10 minutes.'})
            if not check_password(b.get('password')):
                with lock:
                    fails.append(now)
                time.sleep(1)
                return self.send(401, {'error': 'Wrong password' if auth_mtime() else 'No password set yet'})
            t = secrets.token_urlsafe(32)
            with lock:
                for k in [k for k, v in sessions.items() if v[0] < now]:
                    sessions.pop(k)
                sessions[t] = (now + SESSION_AGE, auth_mtime())
            return self.send(200, {'ok': True}, headers=[('Set-Cookie', f'mctl={t}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_AGE}')])
        if u.path == '/api/logout':
            with lock:
                sessions.pop(self.token(), None)
            return self.send(200, {'ok': True}, headers=[('Set-Cookie', 'mctl=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')])
        if not self.authed():
            return self.send(401, {'error': 'login required'})
        if u.path == '/api/run':
            action, arg = b.get('action'), b.get('arg')
            actions = load(f'{D}/state/actions.json', {})
            if action == 'restart':
                if not (isinstance(arg, str) and NAME_RE.match(arg)):
                    return self.send(400, {'error': 'bad container name'})
            elif action not in actions:
                return self.send(400, {'error': 'unknown action'})
            else:
                arg = None
            if len(os.listdir(f'{D}/queue')) >= 10:
                return self.send(429, {'error': 'Too many actions waiting'})
            rid = uuid.uuid4().hex
            path = f'{D}/queue/{int(time.time() * 1000)}-{rid}.json'
            with open(path + '.part', 'w') as f:
                json.dump({'action': action, 'arg': arg, 'ts': int(time.time())}, f)
            os.replace(path + '.part', path)
            return self.send(200, {'id': rid})
        return self.send(404, {'error': 'not found'})


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == '__main__':
    print('mediactl web listening on :8080', flush=True)
    Server(('0.0.0.0', 8080), H).serve_forever()

'use strict';
const $ = (id) => document.getElementById(id);
const H = { 'Content-Type': 'application/json', 'X-Mediactl': '1' };
let state = null, current = null, offset = 0, pollRun = null;

const GROUPS = [
  ['Streaming + requests', ['jellyfin', 'seerr']],
  ['VPN + downloads', ['gluetun', 'sonarr', 'radarr', 'prowlarr', 'qbittorrent', 'sabnzbd', 'byparr', 'bazarr']],
  ['Automation + monitoring', ['decluttarr', 'deunhealth', 'gatus', 'mediactl', 'https-fix', 'claude-center']],
];
const WHAT = {
  jellyfin: 'watching', seerr: 'asking for movies and shows', gluetun: 'the VPN', sonarr: 'finds shows', radarr: 'finds movies',
  prowlarr: 'where to search', qbittorrent: 'torrent downloads', sabnzbd: 'Usenet downloads', byparr: 'opens protected search sites', bazarr: 'subtitles',
  decluttarr: 'clears stuck downloads', deunhealth: 'restarts apps that hang', gatus: 'checks and phone alerts', mediactl: 'this page',
  'https-fix': 'helps with https addresses', 'claude-center': 'the AI helper',
};

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'class') e.className = v; else if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (v !== undefined && v !== null) e.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k !== null && k !== undefined) e.append(k instanceof Node ? k : document.createTextNode(String(k)));
  return e;
}
const pill = (cls, text) => el('span', { class: 'pill ' + cls }, el('span', { class: 'dot' }), text);

function dur(sec) {
  if (sec < 0 || !isFinite(sec)) return '-';
  const d = Math.floor(sec / 86400), h = Math.floor(sec % 86400 / 3600), m = Math.floor(sec % 3600 / 60);
  return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : m ? `${m}m` : `${Math.floor(sec)}s`;
}
const ago = (ts) => ts ? dur(Date.now() / 1000 - ts) + ' ago' : 'never';
const gb = (b) => b === undefined ? '-' : (b / 1e9 >= 1000 ? (b / 1e12).toFixed(1) + ' TB' : (b / 1e9).toFixed(0) + ' GB');

async function api(path, body) {
  const r = await fetch(path, body === undefined ? { headers: H } : { method: 'POST', headers: H, body: JSON.stringify(body) });
  if (r.status === 401 && path !== '/api/login') { showLogin(); throw new Error('login'); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j;
}

// ---------------------------------------------------------------- login
async function showLogin() {
  $('app').classList.add('hidden'); $('logout').classList.add('hidden'); $('summary').replaceChildren();
  $('login').classList.remove('hidden');
  const s = await fetch('/api/session', { headers: H }).then((r) => r.json()).catch(() => ({}));
  $('login-note').textContent = s.password_set ? '' : 'No password set yet. On the server run: sudo media-passwd';
  $('password').focus();
}
$('login-form').addEventListener('submit', async (ev) => {
  ev.preventDefault(); $('login-error').textContent = '';
  try { await api('/api/login', { password: $('password').value }); $('password').value = ''; start(); }
  catch (e) { $('login-error').textContent = e.message; }
});
$('logout').addEventListener('click', async () => { await api('/api/logout', {}).catch(() => {}); showLogin(); });

// ---------------------------------------------------------------- render
function containerClass(c) {
  if (c.state !== 'running') return 'bad';
  if (c.health === 'unhealthy') return 'bad';
  if (c.health === 'starting') return 'warn';
  return 'ok';
}
function containerText(c) {
  if (c.state !== 'running') return c.state + (c.exit_code ? ` (exit ${c.exit_code})` : '');
  return c.health ? c.health : 'running';
}

// Same host as this page; https ports when opened through Tailscale. [name, title, what for, port, https port]
const APPS = [
  ['jellyfin', 'Watch', 'Jellyfin: your movies and shows', 8096, 443],
  ['seerr', 'Ask for something', 'Seerr: request a movie or show', 5055, 8443],
  ['gatus', 'Status', 'Is everything working?', 3002, 13002],
  ['claude-center', 'Claude', 'The AI helper', 3004, 13004],
];
const ADMIN = [
  ['prowlarr', 'Prowlarr', 'where to search', 9696, 19696],
  ['radarr', 'Radarr', 'movies', 7878, 17878],
  ['sonarr', 'Sonarr', 'shows', 8989, 18989],
  ['bazarr', 'Bazarr', 'subtitles', 6767, 16767],
  ['qbittorrent', 'qBittorrent', 'torrent downloads', 8080, 18080],
  ['sabnzbd', 'SABnzbd', 'Usenet downloads', 8081, 18081],
];
let linked = '';
function renderLinks(names) {
  const key = [...names].sort().join();
  if (key === linked) return;            // unchanged: leave it alone, so a click never misses
  linked = key;
  const https = location.protocol === 'https:';
  const href = (p, s) => https ? `https://${location.hostname}${s === 443 ? '' : ':' + s}/` : `http://${location.hostname}:${p}/`;
  const tile = ([n, title, what, p, s]) => el('a', { class: 'app-link', href: href(p, s), target: '_blank', rel: 'noopener' }, el('strong', {}, title), el('span', {}, what));
  $('links').replaceChildren(...APPS.filter((a) => names.has(a[0])).map(tile));
  const adm = ADMIN.filter((a) => names.has(a[0]));
  $('links-admin').replaceChildren(...adm.map(tile));
  $('more-links').classList.toggle('hidden', !adm.length);
}

function render() {
  const s = state, now = s.now, cs = (s.status && s.status.containers) || [], host = (s.status && s.status.host) || {};
  const bad = cs.filter((c) => containerClass(c) === 'bad'), healthy = cs.filter((c) => containerClass(c) === 'ok');
  const vpn = s.vpn || {}, vpnFresh = vpn.checked && now - vpn.checked < 900, vOk = vpn.ok && vpnFresh;
  const stale = !s.status || !s.status.checked || now - s.status.checked > 120;

  $('summary').replaceChildren(
    pill(bad.length ? 'bad' : healthy.length === cs.length ? 'ok' : 'warn', `${healthy.length}/${cs.length} apps OK`),
    ...(s.actions && s.actions.vpn_check ? [!vpn.checked ? pill('warn', 'VPN: checking') : pill(vOk ? 'ok' : 'bad', vOk ? `VPN ${vpn.country || 'connected'}` : 'VPN problem')] : []),
    pill('', `server up ${dur(host.uptime_s)}`),
    ...(stale ? [pill('bad', 'status runner not reporting')] : []),
  );

  renderLinks(new Set(cs.map((c) => c.name)));
  const up = (s.update || {}).newer;
  $('update').classList.toggle('hidden', !up);
  if (up) $('update').replaceChildren(`Version ${up} is available. To install it, run this on the server: `, el('code', {}, 'sudo media-update'));

  // VPN card
  $('vpn-status').replaceChildren(el('span', { class: 'dot ' + (vpn.checked ? (vOk ? 'ok' : 'bad') : '') }),
    !vpn.checked ? 'Not checked yet' : vOk ? 'Connected' : !vpnFresh ? 'Status is stale' : 'Problem');
  const rows = [
    ['Exit location', [vpn.country, vpn.city].filter(Boolean).join(', ') || '-'],
    ['Exit IP', vpn.exit_ip || '-'],
    ['Home IP hidden', vpn.exit_ip ? (vpn.differs_from_home ? 'yes' : 'NO') : '-'],
    ['VPN app', vpn.gluetun || '-'],
    ['Checked', ago(vpn.checked) + ' (every 5 min)'],
  ];
  $('vpn-details').replaceChildren(...rows.flatMap(([k, v]) => [el('dt', {}, k), el('dd', {}, v)]));
  const ks = s.killswitch || {};
  $('ks-status').replaceChildren(
    el('div', {}, el('strong', {}, 'Kill switch: '), ks.checked ? pill(ks.ok ? 'ok' : 'bad', ks.ok ? 'passed' : 'FAILED') : 'not tested yet',
      ks.checked ? el('span', { class: 'muted' }, ' ' + ago(ks.checked)) : null),
  );

  // actions
  const busy = new Set([...(s.queued || []), ...(s.runs || []).filter((r) => r.status === 'running')].map((r) => r.action));
  const acts = s.actions || {};
  const skip = new Set(['vpn_check', 'vpn_test']);
  if (!$('actions').childElementCount) {
    for (const [key, a] of Object.entries(acts)) {
      if (skip.has(key)) continue;
      $('actions').append(el('div', { class: 'action' }, el('strong', {}, a.label), el('p', {}, a.description),
        el('button', { 'data-action': key, class: a.confirm ? 'warn' : '', onclick: () => run(key) }, 'Run')));
    }
  }
  document.querySelectorAll('button[data-action]').forEach((b) => { b.disabled = busy.has(b.dataset.action); });

  // recent runs
  const all = [...(s.queued || []).map((q) => ({ ...q, label: (acts[q.action] || {}).label || `Restart ${q.arg}` })), ...(s.runs || [])];
  $('runs').replaceChildren(...all.slice(0, 15).map((r) => {
    const cls = r.status === 'ok' ? 'ok' : r.status === 'running' || r.status === 'queued' ? 'warn' : 'bad';
    const p = pill(cls, `${r.label || r.action} · ${r.status === 'queued' ? 'queued' : r.status === 'running' ? 'running' : ago(r.finished || r.started)}`);
    p.addEventListener('click', () => view(r.id, r.label || r.action));
    return p;
  }));

  // containers
  $('host').textContent = `load ${host.load !== undefined ? host.load.toFixed(2) : '-'} on ${host.cpus || '?'} CPUs · RAM ${host.mem ? gb(host.mem.total - host.mem.available) + ' / ' + gb(host.mem.total) : '-'} · disk ${gb(host.disk && host.disk.free)} free · media folder ${gb(host.nas && host.nas.free)} free`;
  const byName = Object.fromEntries(cs.map((c) => [c.name, c]));
  const used = new Set(), body = [];
  const groups = GROUPS.map(([g, names]) => [g, names.filter((n) => byName[n])]);
  groups.push(['Other', cs.map((c) => c.name).filter((n) => !GROUPS.some(([, ns]) => ns.includes(n)))]);
  for (const [g, names] of groups) {
    if (!names.length) continue;
    body.push(el('tr', { class: 'group' }, el('td', { colspan: 8 }, g)));
    for (const n of names) {
      const c = byName[n]; used.add(n);
      const up = c.state === 'running' && c.started ? dur(now - Date.parse(c.started) / 1000) : '-';
      const ver = (c.image || '').split('/').pop();
      body.push(el('tr', {},
        el('td', {}, c.name, WHAT[c.name] ? el('div', { class: 'what' }, WHAT[c.name]) : null),
        el('td', {}, pill(containerClass(c), containerText(c))),
        el('td', { class: 'num' }, up),
        el('td', { class: 'muted' }, ver),
        el('td', { class: 'num' }, c.cpu || '-'),
        el('td', { class: 'num' }, c.mem || '-'),
        el('td', { class: 'num' }, c.restarts || 0),
        el('td', {}, c.name === 'mediactl' ? '' : el('button', { class: 'small', onclick: () => restart(c.name) }, 'Restart')),
      ));
    }
  }
  $('containers').replaceChildren(...body);
}

// ---------------------------------------------------------------- actions + output
async function run(action) {
  const a = (state.actions || {})[action] || {};
  if (a.confirm && !confirm(a.confirm)) return;
  try { const r = await api('/api/run', { action }); view(r.id, a.label || action); refresh(); }
  catch (e) { alert(e.message); }
}
async function restart(name) {
  const extra = name === 'gluetun' ? '\n\nThe download apps that share its network are restarted too (about 1-2 minutes).' :
    name === 'jellyfin' ? '\n\nAnyone watching right now is interrupted for a moment.' : '';
  if (!confirm(`Restart ${name}?${extra}`)) return;
  try { const r = await api('/api/run', { action: 'restart', arg: name }); view(r.id, `Restart ${name}`); refresh(); }
  catch (e) { alert(e.message); }
}

function colorize(text) {
  return text.split('\n').map((line, i, arr) => {
    const cls = /^(PASS|RESULT PASS)/.test(line) ? 'pass' : /^(FAIL|RESULT FAIL|ERROR)/.test(line) ? 'fail' : null;
    const span = cls ? el('span', { class: cls }, line) : document.createTextNode(line);
    return i < arr.length - 1 ? [span, '\n'] : [span];
  }).flat();
}

function view(id, label) {
  current = id; offset = 0; $('output').replaceChildren(); $('output-title').textContent = label || '';
  clearTimeout(pollRun); poll();
}
async function poll() {
  if (!current) return;
  const id = current;
  try {
    const r = await api(`/api/runs/${id}?offset=${offset}`);
    if (id !== current) return;
    const out = $('output'), atBottom = out.scrollTop + out.clientHeight >= out.scrollHeight - 30;
    if (r.log) { out.append(...colorize(r.log)); offset = r.offset; }
    if (atBottom) out.scrollTop = out.scrollHeight;
    const st = r.run.status;
    $('output-title').textContent = `${r.run.label || $('output-title').textContent.split(' · ')[0]} · ${st}`;
    if (st === 'queued' || st === 'running' || st === 'unknown') pollRun = setTimeout(poll, 1500);
    else refresh();
  } catch (e) { if (e.message !== 'login') pollRun = setTimeout(poll, 3000); }
}

async function refresh() {
  try { state = await api('/api/state'); render(); } catch (e) { /* shown via login or next poll */ }
}
let timer = null;
async function start() {
  $('login').classList.add('hidden'); $('app').classList.remove('hidden'); $('logout').classList.remove('hidden');
  await refresh();
  clearInterval(timer); timer = setInterval(refresh, 10000);
}

document.querySelectorAll('#vpn-card button[data-action]').forEach((b) => b.addEventListener('click', () => run(b.dataset.action)));
fetch('/api/session', { headers: H }).then((r) => r.json()).then((s) => (s.authed ? start() : showLogin())).catch(showLogin);

// no download apps -> no VPN card
setInterval(() => { if (state && state.actions && !state.actions.vpn_check) { const v = document.getElementById('vpn-card'); if (v) v.classList.add('hidden'); } }, 1000);

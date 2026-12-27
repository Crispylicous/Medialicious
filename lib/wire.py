#!/usr/bin/env python3
"""Phase 3 of the media stack installer: wire the apps together through their APIs.

Every step checks first and only adds what is missing, so it is safe to re-run.
Reads settings and secrets from /srv/media/.env (run as root). Never prints a secret.
Usage: python3 wire.py [--root /srv/media]
"""
import http.cookiejar, json, os, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = sys.argv[sys.argv.index("--root") + 1] if "--root" in sys.argv else "/srv/media"
ENVF = f"{ROOT}/.env"
G, Y, R, N = ("\033[32m", "\033[33m", "\033[31m", "\033[0m") if sys.stdout.isatty() else ("", "", "", "")
FAILS = []


def ok(m): print(f"  {G}ok{N}  {m}", flush=True)
def warn(m): print(f"  {Y}!!{N}  {m}", flush=True); FAILS.append(m)
def step(m): print(f"\n\033[1m==> {m}\033[0m" if G else f"\n==> {m}", flush=True)


def read_env():
    env = {}
    with open(ENVF) as f:
        for line in f:
            if "=" in line and not line.startswith("#"):
                k, v = line.rstrip("\n").split("=", 1)
                env[k] = v
    return env


def env_set(key, value):
    """Replace or add KEY=value in .env, atomically, keeping mode 600."""
    lines, found = [], False
    with open(ENVF) as f:
        for line in f:
            if line.split("=", 1)[0] == key:
                lines.append(f"{key}={value}\n"); found = True
            else:
                lines.append(line)
    if not found:
        lines.append(f"{key}={value}\n")
    tmp = ENVF + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.writelines(lines)
    os.replace(tmp, ENVF)
    E[key] = value


class Api:
    """Tiny JSON client with optional cookie session."""
    def __init__(self, base, headers=None):
        self.base, self.headers = base.rstrip("/"), dict(headers or {})
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def call(self, method, path, body=None, form=None, params=None, expect=(200, 201, 202, 204), timeout=60):
        url = self.base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        h = dict(self.headers)
        data = None
        if body is not None:
            data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
        elif form is not None:
            data = urllib.parse.urlencode(form).encode(); h["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with self.opener.open(req, timeout=timeout) as r:
                raw = r.read(); code = r.status
        except urllib.error.HTTPError as e:
            raw, code = e.read(), e.code
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            raise RuntimeError(f"{method} {path}: {e}")
        if code not in expect:
            msg = raw[:300].decode(errors="replace")
            try:      # *arr validation errors: a list of {errorMessage, detailedDescription}
                j = json.loads(raw)
                if isinstance(j, list) and j and isinstance(j[0], dict):
                    msg = "; ".join(e.get("detailedDescription") or e.get("errorMessage", "") for e in j)
                elif isinstance(j, dict) and j.get("message"):
                    msg = j["message"]
            except ValueError:
                pass
            raise RuntimeError(f"{method} {path}: HTTP {code}: {' '.join(msg.split())[:240]}")
        try:
            return json.loads(raw) if raw else None
        except ValueError:
            return raw.decode(errors="replace")

    def get(self, p, **kw): return self.call("GET", p, **kw)
    def post(self, p, body=None, **kw): return self.call("POST", p, body=body, **kw)
    def put(self, p, body=None, **kw): return self.call("PUT", p, body=body, **kw)


def wait_up(name, fn, tries=60):
    for _ in range(tries):
        try:
            fn(); return True
        except Exception:
            time.sleep(5)
    warn(f"{name} did not answer"); return False


def guarded(title):
    """Run a step; on error record it and carry on with the next step."""
    def deco(f):
        def run(*a, **kw):
            try:
                return f(*a, **kw)
            except Exception as e:
                warn(f"{title}: {e}")
        return run
    return deco


def set_fields(item, values):
    """Set provider 'fields' (Sonarr/Radarr/Prowlarr schema style) by name; return names not found."""
    names = {f["name"]: f for f in item["fields"]}
    missing = []
    for k, v in values.items():
        if k in names:
            names[k]["value"] = v
        else:
            missing.append(k)
    return missing


# ------------------------------------------------------------------------------------------- Jellyfin
JF_AUTH = 'MediaBrowser Client="media-installer", Device="installer", DeviceId="media-installer", Version="1.0"'


@guarded("jellyfin")
def jellyfin():
    step("Jellyfin: first-run setup, libraries, API key")
    jf = Api("http://127.0.0.1:8096", {"Authorization": JF_AUTH})
    wait_up("jellyfin", lambda: jf.get("/System/Info/Public"))
    info = jf.get("/System/Info/Public")
    if not info.get("StartupWizardCompleted"):
        jf.post("/Startup/Configuration", {"UICulture": "en-US", "MetadataCountryCode": "US", "PreferredMetadataLanguage": "en"})
        jf.get("/Startup/User")                          # creates the initial user
        jf.post("/Startup/User", {"Name": E["ADMIN_USER"], "Password": E["ADMIN_PASSWORD"]})
        jf.post("/Startup/RemoteAccess", {"EnableRemoteAccess": True, "EnableAutomaticPortMapping": False})
        jf.post("/Startup/Complete")
        ok("setup wizard done, admin user created")
    else:
        ok("setup wizard already done")
    auth = jf.post("/Users/AuthenticateByName", {"Username": E["ADMIN_USER"], "Pw": E["ADMIN_PASSWORD"]})
    tok = Api("http://127.0.0.1:8096", {"Authorization": f'{JF_AUTH}, Token="{auth["AccessToken"]}"'})
    ok("admin login works")
    conf = tok.get("/System/Configuration")
    if not conf.get("ServerName"):                       # otherwise apps and TVs show the container's random ID as the name
        conf["ServerName"] = "Medialicious"
        tok.post("/System/Configuration", conf)
        ok("server name set (change it in Jellyfin: Dashboard, General)")
    have = {v["Name"] for v in tok.get("/Library/VirtualFolders")}
    for name, ctype, path in (("Movies", "movies", "/data/movies"), ("Shows", "tvshows", "/data/tv")):
        if name in have:
            ok(f"library {name} exists")
        else:
            tok.post("/Library/VirtualFolders", {"LibraryOptions": {}},
                     params={"name": name, "collectionType": ctype, "paths": path, "refreshLibrary": "false"})
            ok(f"library {name} -> {path}")
    keys = tok.get("/Auth/Keys")["Items"]
    mine = [k for k in keys if k.get("AppName") == "media-installer"]
    if not mine:
        tok.post("/Auth/Keys", params={"app": "media-installer"})
        mine = [k for k in tok.get("/Auth/Keys")["Items"] if k.get("AppName") == "media-installer"]
    if E.get("JELLYFIN_API_KEY") != mine[0]["AccessToken"]:
        env_set("JELLYFIN_API_KEY", mine[0]["AccessToken"])
    ok("API key for the other apps saved in .env (JELLYFIN_API_KEY)")
    tok.call("POST", f"/Sessions/Logout", expect=(200, 204))


# ------------------------------------------------------------------------------------------- *arr apps
def arr(name):
    port, ver, key = {"sonarr": (8989, "v3", "SONARR_API_KEY"), "radarr": (7878, "v3", "RADARR_API_KEY"),
                      "prowlarr": (9696, "v1", "PROWLARR_API_KEY")}[name]
    return Api(f"http://127.0.0.1:{port}/api/{ver}", {"X-Api-Key": E[key]})


@guarded("app logins")
def arr_logins():
    step("Sonarr / Radarr / Prowlarr: login")
    for name in ("sonarr", "radarr", "prowlarr"):
        a = arr(name)
        wait_up(name, lambda: a.get("/system/status"))
        host = a.get("/config/host")
        if host.get("username") == E["ADMIN_USER"] and host.get("authenticationMethod") == "forms":
            ok(f"{name}: login already set"); continue
        host.update({"authenticationMethod": "forms", "authenticationRequired": "enabled",
                     "username": E["ADMIN_USER"], "password": E["ADMIN_PASSWORD"], "passwordConfirmation": E["ADMIN_PASSWORD"]})
        a.put(f"/config/host/{host['id']}", host)
        ok(f"{name}: login {E['ADMIN_USER']} / (admin password)")


@guarded("sabnzbd categories")
def sab_categories():
    step("SABnzbd: categories")
    import subprocess
    sab = Api("http://127.0.0.1:8081")
    base = {"apikey": E["SABNZBD_API_KEY"], "output": "json"}

    def have():
        cats = sab.get("/api", params={**base, "mode": "get_config", "section": "categories"})
        return {c["name"] for c in (cats.get("config") or {}).get("categories", [])}

    want = {"sonarr", "radarr"}
    if want <= have():
        ok("categories sonarr, radarr exist"); return
    # SABnzbd's API can't create the first category when the ini has no [categories] section,
    # so add the section to the file while SABnzbd is stopped.
    ini = f"{ROOT}/config/sabnzbd/sabnzbd.ini"
    with open(ini) as f:
        text = f.read()
    if "[categories]" not in text:
        def docker(*args):
            r = subprocess.run(["docker", *args], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(f"docker {' '.join(args)}: {r.stderr.strip()[:200]}")
        docker("stop", "sabnzbd")              # SABnzbd rewrites its ini on exit, so edit only while stopped
        with open(ini, "a") as f:
            f.write("\n" + SAB_CATEGORIES)
        docker("start", "sabnzbd")
        wait_up("sabnzbd", lambda: sab.get("/api", params={**base, "mode": "version"}))
    for c in sorted(want - have()):
        sab.get("/api", params={**base, "mode": "set_config", "section": "categories", "keyword": c, "dir": c})
    missing = want - have()
    if missing:
        warn(f"sabnzbd categories still missing: {missing}")
    else:
        ok("categories sonarr, radarr -> complete/<category>")


SAB_CATEGORIES = """[categories]
[[*]]
name = *
order = 0
pp = 3
script = None
dir = ""
newzbin = ""
priority = 0
[[sonarr]]
name = sonarr
order = 1
pp = ""
script = Default
dir = sonarr
newzbin = ""
priority = -100
[[radarr]]
name = radarr
order = 2
pp = ""
script = Default
dir = radarr
newzbin = ""
priority = -100
"""


@guarded("sonarr/radarr")
def arr_media(name):
    tv = name == "sonarr"
    step(f"{name.capitalize()}: media folder, download clients, renaming")
    a = arr(name)
    folder = "/data/tv" if tv else "/data/movies"
    if folder in {r["path"].rstrip("/") for r in a.get("/rootfolder")}:
        ok(f"root folder {folder} exists")
    else:
        a.post("/rootfolder", {"path": folder}); ok(f"root folder {folder}")
    have = {c["name"] for c in a.get("/downloadclient")}
    schema = {s["implementation"]: s for s in a.get("/downloadclient/schema")}
    cat = "tvCategory" if tv else "movieCategory"
    for impl, label, fields in (
        ("QBittorrent", "qBittorrent", {"host": "gluetun", "port": 8080, "username": "admin", "password": E["QBIT_PASSWORD"], cat: name}),
        ("Sabnzbd", "SABnzbd", {"host": "gluetun", "port": 8081, "apiKey": E["SABNZBD_API_KEY"], cat: name}),
    ):
        if label in have:
            ok(f"download client {label} exists"); continue
        item = dict(schema[impl]); item.update({"name": label, "enable": True, "priority": 1})
        miss = set_fields(item, fields)
        if miss:
            warn(f"{label}: schema has no fields {miss}")
        a.post("/downloadclient", item)
        ok(f"download client {label} (gluetun:{fields['port']}, category {name}) - connection tested")
    naming = a.get("/config/naming")
    flag = "renameEpisodes" if tv else "renameMovies"
    if not naming.get(flag):
        naming[flag] = True; a.put(f"/config/naming/{naming.get('id', 1)}", naming); ok("renaming on")
    else:
        ok("renaming already on")


@guarded("prowlarr")
def prowlarr():
    step("Prowlarr: connect Sonarr/Radarr, Cloudflare solver")
    p = arr("prowlarr")
    apps = {x["name"] for x in p.get("/applications")}
    schema = {s["implementation"]: s for s in p.get("/applications/schema")}
    for impl, ip, port, key in (("Sonarr", "172.31.240.10", 8989, "SONARR_API_KEY"), ("Radarr", "172.31.240.11", 7878, "RADARR_API_KEY")):
        if impl in apps:
            ok(f"{impl} already connected"); continue
        item = dict(schema[impl]); item.update({"name": impl, "syncLevel": "fullSync"})
        # Prowlarr lives inside the VPN network: it reaches the apps by their fixed IPs on the media network
        set_fields(item, {"prowlarrUrl": "http://172.31.240.2:9696", "baseUrl": f"http://{ip}:{port}", "apiKey": E[key]})
        p.post("/applications", item)
        ok(f"{impl} connected (indexers you add in Prowlarr sync to it automatically)")
    tags = {t["label"]: t["id"] for t in p.get("/tag")}
    if "flaresolverr" not in tags:
        tags["flaresolverr"] = p.post("/tag", {"label": "flaresolverr"})["id"]
    if any(x["implementation"] == "FlareSolverr" for x in p.get("/indexerProxy")):
        ok("Cloudflare solver (byparr) already added")
    else:
        item = dict(next(s for s in p.get("/indexerProxy/schema") if s["implementation"] == "FlareSolverr"))
        item.update({"name": "byparr", "tags": [tags["flaresolverr"]]})
        set_fields(item, {"host": "http://localhost:8191/", "requestTimeout": 60})
        p.post("/indexerProxy", item, params={"forceSave": "true"})   # byparr can take ~10 min to be ready
        ok("Cloudflare solver byparr added (tag 'flaresolverr': put it on indexers that need it)")


@guarded("recyclarr")
def recyclarr():
    step("Recyclarr: TRaSH quality profiles (WEB-1080p for shows, HD Bluray + WEB for movies)")
    import subprocess
    d = f"{ROOT}/config/recyclarr"; os.makedirs(d, exist_ok=True)
    os.chown(d, int(E.get("PUID", 1000)), int(E.get("PGID", 1000)))   # recyclarr writes its cache here
    cfg = f"{d}/recyclarr.yml"
    if not os.path.exists(cfg):          # no secrets inside: keys come from environment variables
        fd = os.open(cfg, os.O_WRONLY | os.O_CREAT, 0o644)
        with os.fdopen(fd, "w") as f:
            f.write(f"""# Recyclarr: TRaSH Guides quality profiles. Run: docker run --rm --network media -v {d}:/config ghcr.io/recyclarr/recyclarr:8.7.1 sync
sonarr:
  sonarr:
    base_url: http://sonarr:8989
    api_key: !env_var SONARR_API_KEY
    delete_old_custom_formats: true
    quality_definition: {{ type: series }}
    quality_profiles:
      - trash_id: 72dae194fc92bf828f32cde7744e51a1   # WEB-1080p
        reset_unmatched_scores: {{ enabled: true }}
    custom_format_groups:
      add:
        - trash_id: 158188097a58d7687dee647e04af0da3
        - trash_id: 74aff4168620ed49dcc67e92b2c2a5b4
        - trash_id: 85fae4a2294965b75710ef2989c850eb
        - trash_id: 59c3af66780d08332fdc64e68297098f
radarr:
  radarr:
    base_url: http://radarr:7878
    api_key: !env_var RADARR_API_KEY
    delete_old_custom_formats: true
    quality_definition: {{ type: movie }}
    quality_profiles:
      - trash_id: d1d67249d3890e49bc12e275d989a7e9   # HD Bluray + WEB
        reset_unmatched_scores: {{ enabled: true }}
    custom_format_groups:
      add:
        - trash_id: f8bf8eab4617f12dfdbd16303d8da245
        - trash_id: a3ac6af01d78e4f21fcb75f601ac96df
""")
        ok(f"wrote {cfg}")
    r = None
    for attempt in (1, 2):      # GitHub (where the TRaSH data lives) sometimes fails once
        r = subprocess.run(["docker", "run", "--rm", "--network", "media", "-v", f"{d}:/config",
                            "-e", f"SONARR_API_KEY={E['SONARR_API_KEY']}", "-e", f"RADARR_API_KEY={E['RADARR_API_KEY']}",
                            "ghcr.io/recyclarr/recyclarr:8.7.1", "sync"], capture_output=True, text=True, timeout=900)
        if r.returncode == 0:
            break
        time.sleep(20)
    if r.returncode == 0:
        ok("profiles and custom formats synced")
    else:
        tail = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()][-5:]
        warn("recyclarr sync failed: " + " | ".join(tail))


def profile_id(a, wanted):
    profs = a.get("/qualityprofile")
    for p in profs:
        if p["name"] == wanted:
            return p["id"], p["name"]
    warn(f"quality profile '{wanted}' not found, using '{profs[0]['name']}'")
    return profs[0]["id"], profs[0]["name"]


@guarded("seerr")
def seerr():
    step("Seerr: Jellyfin login, libraries, Sonarr/Radarr")
    s = Api("http://127.0.0.1:5055/api/v1")
    wait_up("seerr", lambda: s.get("/status"))
    public = s.get("/settings/public")
    if not public.get("initialized"):
        try:
            s.post("/auth/jellyfin", {"username": E["ADMIN_USER"], "password": E["ADMIN_PASSWORD"], "hostname": "jellyfin",
                                      "port": 8096, "useSsl": False, "urlBase": "", "email": f"{E['ADMIN_USER']}@localhost",
                                      "serverType": 2})
        except RuntimeError:    # a half-finished earlier run already set the Jellyfin server: plain sign-in
            s.post("/auth/jellyfin", {"username": E["ADMIN_USER"], "password": E["ADMIN_PASSWORD"]})
        ok("signed in with the Jellyfin admin (becomes Seerr's admin)")
    else:
        s.post("/auth/jellyfin", {"username": E["ADMIN_USER"], "password": E["ADMIN_PASSWORD"]})
        ok("already set up; signed in")
    libs = s.post("/settings/jellyfin/library/sync") or []
    for l in libs:
        if not l.get("enabled"):
            s.put(f"/settings/jellyfin/library/{l['id']}", {"enabled": True})
    if libs:
        ok(f"libraries enabled: {', '.join(l['name'] for l in libs)}")
    else:
        warn("Seerr found no Jellyfin libraries")
    radarr_have = s.get("/settings/radarr"); sonarr_have = s.get("/settings/sonarr")
    if radarr_have:
        ok("Radarr already connected")
    else:
        pid, pname = profile_id(arr("radarr"), "HD Bluray + WEB")
        s.post("/settings/radarr", {"name": "Radarr", "hostname": "radarr", "port": 7878, "apiKey": E["RADARR_API_KEY"],
                                    "useSsl": False, "baseUrl": "", "activeProfileId": pid, "activeProfileName": pname,
                                    "activeDirectory": "/data/movies", "is4k": False, "minimumAvailability": "released",
                                    "tags": [], "isDefault": True, "externalUrl": "", "syncEnabled": False, "preventSearch": False})
        ok(f"Radarr connected (profile {pname}, /data/movies)")
    if sonarr_have:
        ok("Sonarr already connected")
    else:
        pid, pname = profile_id(arr("sonarr"), "WEB-1080p")
        s.post("/settings/sonarr", {"name": "Sonarr", "hostname": "sonarr", "port": 8989, "apiKey": E["SONARR_API_KEY"],
                                    "useSsl": False, "baseUrl": "", "activeProfileId": pid, "activeProfileName": pname,
                                    "activeDirectory": "/data/tv", "activeAnimeProfileId": pid, "activeAnimeProfileName": pname,
                                    "activeAnimeDirectory": "/data/tv", "tags": [], "animeTags": [], "is4k": False,
                                    "isDefault": True, "enableSeasonFolders": True, "externalUrl": "", "syncEnabled": False,
                                    "preventSearch": False, "seriesType": "standard", "animeSeriesType": "anime",
                                    "monitorNewItems": "all"})
        ok(f"Sonarr connected (profile {pname}, /data/tv)")
    if not s.get("/settings/public").get("initialized"):
        s.post("/settings/initialize"); ok("setup marked complete")
    key = s.get("/settings/main").get("apiKey")
    if key and E.get("SEERR_API_KEY") != key:
        env_set("SEERR_API_KEY", key)
    ok("API key saved in .env (SEERR_API_KEY)")


@guarded("bazarr")
def bazarr():
    step("Bazarr: login, Sonarr/Radarr, English subtitles")
    b = Api("http://127.0.0.1:6767/api", {"X-API-KEY": E["BAZARR_API_KEY"]})
    wait_up("bazarr", lambda: b.get("/system/status"))
    profile = [{"profileId": 1, "name": "English", "cutoff": None, "mustContain": [], "mustNotContain": [],
                "originalFormat": False, "tag": None,
                "items": [{"id": 1, "language": "en", "audio_exclude": "False", "audio_only_include": "False",
                           "hi": "False", "forced": "False"}]}]
    form = [
        ("settings-general-use_sonarr", "true"), ("settings-general-use_radarr", "true"),
        ("settings-sonarr-ip", "sonarr"), ("settings-sonarr-port", "8989"), ("settings-sonarr-apikey", E["SONARR_API_KEY"]),
        ("settings-sonarr-base_url", "/"), ("settings-sonarr-ssl", "false"),
        ("settings-radarr-ip", "radarr"), ("settings-radarr-port", "7878"), ("settings-radarr-apikey", E["RADARR_API_KEY"]),
        ("settings-radarr-base_url", "/"), ("settings-radarr-ssl", "false"),
        ("languages-enabled", "en"), ("languages-profiles", json.dumps(profile)),
        ("settings-general-serie_default_enabled", "true"), ("settings-general-serie_default_profile", "1"),
        ("settings-general-movie_default_enabled", "true"), ("settings-general-movie_default_profile", "1"),
    ]
    st = b.get("/system/settings")
    if st.get("auth", {}).get("username") != E["ADMIN_USER"]:
        form += [("settings-auth-type", "form"), ("settings-auth-username", E["ADMIN_USER"]),
                 ("settings-auth-password", E["ADMIN_PASSWORD"])]
    b.call("POST", "/system/settings", form=form)
    st = b.get("/system/settings")
    good = (st["general"].get("use_sonarr") and st["general"].get("use_radarr") and st["sonarr"].get("ip") == "sonarr"
            and st.get("auth", {}).get("type") == "form")
    (ok if good else warn)("Sonarr/Radarr connected, English profile as default, login on" if good
                          else "bazarr settings did not stick")


@guarded("decluttarr")
def decluttarr_config():
    step("Decluttarr: config")
    d = f"{ROOT}/config/decluttarr"; os.makedirs(d, exist_ok=True)
    cfg = f"{d}/config.yaml"
    if os.path.exists(cfg):
        ok("config exists (kept)"); return
    with open(cfg, "w") as f:
        f.write("""# Decluttarr: removes broken/stuck downloads, blocklists them and re-searches.
# Docs: https://github.com/ManiMatter/decluttarr  Secrets come from .env via !ENV.
general:
  log_level: INFO
  test_run: false
  timer: 10                 # minutes between checks
job_defaults:
  max_strikes: 3            # must be stuck 3 checks in a row (~30 min) before removal
  min_days_between_searches: 7
  max_concurrent_searches: 3
jobs:
  remove_failed_downloads:
  remove_failed_imports:
  remove_stalled:
  remove_metadata_missing:
  remove_missing_files:
  remove_orphans:
  remove_bad_files:
  # off on purpose: remove_slow (old torrents are slow but finish), remove_unmonitored (manual downloads)
instances:
  sonarr:
    - base_url: "http://sonarr:8989"
      api_key: !ENV SONARR_API_KEY
  radarr:
    - base_url: "http://radarr:7878"
      api_key: !ENV RADARR_API_KEY
download_clients:
  qbittorrent:
    - base_url: "http://gluetun:8080"
      username: admin
      password: !ENV QBIT_PASSWORD
      name: "qBittorrent"
  sabnzbd:
    - base_url: "http://gluetun:8081"
      api_key: !ENV SABNZBD_API_KEY
""")
    os.chmod(cfg, 0o644)
    ok(f"wrote {cfg}")


@guarded("https addresses")
def https_addresses(name):
    """Phase 4: tell the apps their new https://<name>.ts.net addresses."""
    step("Telling the apps their HTTPS addresses")
    sab = Api("http://127.0.0.1:8081")
    base = {"apikey": E["SABNZBD_API_KEY"], "output": "json"}
    import re, subprocess
    host_re = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?")

    def current():
        raw = sab.get("/api", params={**base, "mode": "get_config", "section": "misc"})["config"]["misc"].get("host_whitelist", [])
        return raw if isinstance(raw, list) else [h.strip() for h in str(raw).split(",") if h.strip()]

    items = current()
    # SABnzbd returns this setting as a LIST. Older installer versions wrote str(list) back, which nested quotes
    # and backslashes a little more on every run and left SABnzbd unable to save its ini. Recover the real
    # host names from whatever is there, then write a clean list.
    want = []
    for h in host_re.findall(" ".join(map(str, items))) + [name]:
        if h not in want:
            want.append(h)
    clean = all(host_re.fullmatch(str(h)) for h in items)
    if items == want:
        pass
    elif clean:
        sab.get("/api", params={**base, "mode": "set_config", "section": "misc", "keyword": "host_whitelist", "value": ", ".join(want)})
    else:
        # broken: SABnzbd can't save, so fix the line in its ini while it is stopped
        ini = f"{ROOT}/config/sabnzbd/sabnzbd.ini"
        def docker(*args):
            r = subprocess.run(["docker", *args], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(f"docker {' '.join(args)}: {r.stderr.strip()[:200]}")
        docker("stop", "sabnzbd")
        with open(ini) as f:
            text = f.read()
        text = re.sub(r"(?m)^host_whitelist = .*$", lambda m: "host_whitelist = " + ", ".join(want), text)
        with open(ini, "w") as f:
            f.write(text)
        docker("start", "sabnzbd")
        wait_up("sabnzbd", lambda: sab.get("/api", params={**base, "mode": "version"}))
        ok(f"SABnzbd's damaged host list repaired ({len(want)} names kept)")
    now = current()
    if name in now and all(host_re.fullmatch(str(h)) for h in now):
        ok(f"SABnzbd accepts the name {name}")
    else:
        warn(f"SABnzbd host list is still not right ({len(now)} entries)")
    s = Api("http://127.0.0.1:5055/api/v1")
    s.post("/auth/jellyfin", {"username": E["ADMIN_USER"], "password": E["ADMIN_PASSWORD"]})
    app_url = f"https://{name}:8443"
    # send only the field being changed: Seerr rejects read-only fields (apiKey, ...) in the body
    if s.get("/settings/main").get("applicationUrl") != app_url:
        s.post("/settings/main", {"applicationUrl": app_url})
    if s.get("/settings/jellyfin").get("externalHostname") != f"https://{name}":
        s.post("/settings/jellyfin", {"externalHostname": f"https://{name}"})
    ok(f"Seerr: its address is {app_url}, Jellyfin links go to https://{name}")


E = read_env()

if __name__ == "__main__":
    if "--https-name" in sys.argv:
        https_addresses(sys.argv[sys.argv.index("--https-name") + 1])
        sys.exit(1 if FAILS else 0)
    downloads = bool(E.get("VPN_PROVIDER")) or E.get("LAB_NOVPN") == "1"
    jellyfin()
    if downloads:
        arr_logins()
        sab_categories()
        arr_media("sonarr")
        arr_media("radarr")
        prowlarr()
        recyclarr()
        seerr()
        bazarr()
        decluttarr_config()
    print()
    if FAILS:
        print(f"  {R}{len(FAILS)} problem(s){N}:")
        for f in FAILS:
            print(f"    - {f}")
        sys.exit(1)
    print(f"  {G}all wiring steps ok{N}")

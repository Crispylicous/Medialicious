#!/usr/bin/env python3
"""Checks the VPN answers for install.sh. Secrets come in on stdin or the keyboard, never as arguments, and are
only ever written to stdout (which install.sh captures); messages for the person go to stderr.
  provider TEXT             -> canonical provider name ("Proton VPN" -> protonvpn)
  place PROVIDER TEXT       -> canonical country/region name, or suggestions on stderr
  paste PROVIDER            read a pasted WireGuard file (or just the private key) from the keyboard, hidden
  conf PROVIDER  <file      same, from stdin
      both print KEY=VALUE lines: key addr psk pub ip port   (exit 3 = nothing entered)
  addr       <text          -> cleaned-up IPv4 address with /prefix"""
import base64, difflib, ipaddress, json, os, re, select, socket, sys, time

PLACES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vpn-places.json')))
NAMES = sorted(p for p in PLACES if not p.startswith('_'))
NEEDS_PSK = ('airvpn', 'windscribe')          # gluetun / the provider refuse to connect without the preshared key
HAS_DEFAULT_ADDR = ('nordvpn', 'protonvpn')   # same address for everyone, gluetun knows it
ALIAS = {'mulvad': 'mullvad', 'proton': 'protonvpn', 'nord': 'nordvpn', 'air': 'airvpn', 'fastest': 'fastestvpn',
         'custom': 'custom', 'other': 'custom', 'own': 'custom'}
SAME = [{'uk', 'united kingdom', 'great britain', 'britain', 'england'}, {'us', 'usa', 'united states', 'america', 'united states of america'},
        {'czechia', 'czech republic'}, {'turkey', 'türkiye'}, {'netherlands', 'the netherlands', 'holland'}]


class Bad(Exception):
    pass


def provider(text):
    t = re.sub(r'[^a-z0-9]', '', text.lower())
    for c in (t, t.removesuffix('vpn'), t + 'vpn'):
        if c in NAMES:
            return c
        if c in ALIAS:
            return ALIAS[c]
    near = difflib.get_close_matches(t, NAMES, 1, 0.75)
    raise Bad((f"'{text}' is not in the list. Did you mean {near[0]}?" if near else f"'{text}' is not in the list.") +
              f"\n  Known: {', '.join(NAMES)}.\n  Any other VPN that gives you a WireGuard file works too: type  other")


def place(prov, text):
    names, t = PLACES[prov]['places'], ' '.join(text.lower().split())
    same = next((s for s in SAME if t in s), {t})
    for n in names:
        if n.lower() in same:
            return n
    part = [n for n in names if len(t) > 1 and any(n.lower().startswith(s + ' ') for s in same)] or \
           [n for n in names if len(t) > 2 and t in n.lower()] or difflib.get_close_matches(text.title(), names, 4, 0.6)
    if len(part) == 1 and t in part[0].lower():
        return part[0]
    raise Bad(f"{prov} has no servers in '{text}'." + (f" Did you mean: {', '.join(part[:8])}?" if part else
              f" Some it does have: {', '.join(names[:: max(1, len(names) // 10)][:10])}."))


def wgkey(v, what):
    try:
        if re.fullmatch(r'[A-Za-z0-9+/]{43}=', v) and len(base64.b64decode(v)) == 32:
            return v
    except ValueError:
        pass
    raise Bad(f"That {what} doesn't look right: it should be 44 letters, digits, + or /, ending in '=' (this one has {len(v)} characters).")


def addr(text):
    for part in re.split(r'[,\s]+', text.strip()):
        try:
            i = ipaddress.ip_interface(part)
        except ValueError:
            continue
        if i.version == 4:                    # IPv6 is left out: it stops gluetun when Docker has no IPv6
            return i.with_prefixlen
    raise Bad("That isn't a WireGuard address. It looks like 10.64.12.34/32 (the 'Address' line in the provider's file).")


def parse(prov, text):
    text = text.replace('\r', '\n').strip()
    if not text:
        sys.exit(3)
    f = {}
    for line in text.splitlines():
        m = re.match(r'\s*([A-Za-z]+)\s*=\s*(.+?)\s*$', line)
        if m and not line.lstrip().startswith('#') and not re.fullmatch(r'\s*[A-Za-z0-9+/]{43}=\s*', line):
            k = m.group(1).lower()
            f[k] = f[k] + ',' + m.group(2) if k == 'address' and k in f else f.get(k, m.group(2))
    if not f:                                 # just the key
        f = {'privatekey': text.split()[0]}
        if prov == 'custom' or prov in NEEDS_PSK:
            wgkey(f['privatekey'], 'private key')
            raise Bad("This VPN needs the whole WireGuard file, not only the private key.")
    if 'privatekey' not in f:
        raise Bad("There is no 'PrivateKey = ...' line in that. Copy the whole WireGuard file, from [Interface] to the end.")
    out = {'key': wgkey(f['privatekey'], 'private key')}
    if 'address' in f:
        out['addr'] = addr(f['address'])
    if 'presharedkey' in f:
        out['psk'] = wgkey(f['presharedkey'], 'preshared key')
    elif prov in NEEDS_PSK:
        raise Bad(f"{prov} files have a 'PresharedKey = ...' line and it is missing here. Copy the whole file.")
    if prov == 'custom':
        if 'addr' not in out:
            raise Bad("There is no 'Address = ...' line in that. Copy the whole WireGuard file.")
        if 'publickey' not in f or 'endpoint' not in f:
            raise Bad("The [Peer] part (PublicKey and Endpoint) is missing. Copy the whole WireGuard file.")
        out['pub'] = wgkey(f['publickey'], 'public key')
        host, _, port = f['endpoint'].rpartition(':')
        if not host or not port.isdigit() or not 0 < int(port) < 65536:
            raise Bad("The 'Endpoint' line should look like  vpn.example.com:51820")
        try:                                  # gluetun wants an IP address here
            out['ip'] = socket.getaddrinfo(host, None, socket.AF_INET)[0][4][0]
        except OSError:
            raise Bad(f"The VPN server '{host}' can't be found from here (no IPv4 address).")
        out['port'] = port
    return ''.join(f'{k}={v}\n' for k, v in out.items())


def read_paste():
    """Read from the keyboard without showing it. A single key ends with Enter; a pasted file ends by itself."""
    import termios
    fd = os.open('/dev/tty', os.O_RDWR)
    old = termios.tcgetattr(fd)
    new = termios.tcgetattr(fd)
    new[3] &= ~(termios.ECHO | termios.ICANON)
    termios.tcsetattr(fd, termios.TCSANOW, new)
    buf = b''
    try:
        while True:
            quiet = not select.select([fd], [], [], 0.7)[0]
            t = buf.decode(errors='replace').replace('\r', '\n')
            if quiet:
                isfile = '[' in t or re.search(r'(?i)(privatekey|address|publickey)\s*=', t)
                whole = re.search(r'(?im)^\s*privatekey\s*=', t) and re.search(r'(?im)^\s*endpoint\s*=\s*\S+:\d+', t)
                if whole or (not isfile and t.endswith('\n')) or (isfile and t.endswith('\n\n')):
                    return t
                continue
            c = os.read(fd, 65536)
            if not c or c == b'\x04':
                return t
            for b in c:                       # backspace, for people who type
                buf = buf[:-1] if b in (8, 127) else buf + bytes([b])
    finally:
        termios.tcsetattr(fd, termios.TCSAFLUSH, old)      # also drops anything left over from the paste
        os.close(fd)


def main(a):
    try:
        if a[0] == 'provider':
            print(provider(a[1]))
        elif a[0] == 'place':
            print(place(a[1], a[2]))
        elif a[0] == 'addr':
            print(addr(sys.stdin.read()))
        elif a[0] in ('conf', 'paste'):
            print(parse(a[1], read_paste() if a[0] == 'paste' else sys.stdin.read()), end='')
        else:
            sys.exit(__doc__)
    except Bad as e:
        print(f'  {e}', file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1:])

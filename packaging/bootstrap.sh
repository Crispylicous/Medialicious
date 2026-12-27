#!/usr/bin/env bash
# Medialicious media server installer - bootstrap @@VERSION@@
#   sudo bash -c "$(curl -fsSL @@BASE_URL@@/install.sh)"
#   curl -fsSL @@BASE_URL@@/install.sh | sudo bash -s -- --yes      (no questions, use defaults / MS_* settings)
# Downloads the installer bundle for this exact version, checks its SHA-256, and runs it.
# Everything is wrapped in main(), so bash has read this whole script before anything runs (safe with curl | bash).
set -euo pipefail
TMPDIR_MS=""
cleanup() { [ -n "$TMPDIR_MS" ] && rm -rf "$TMPDIR_MS"; return 0; }

main() {
  local version="@@VERSION@@" sha="@@SHA256@@"
  local base="${MS_BASE_URL:-@@BASE_URL@@}"
  local name="media-stack-$version"
  if [ "$(id -u)" != 0 ]; then
    echo "Please run it with sudo:  sudo bash -c \"\$(curl -fsSL $base/install.sh)\"" >&2; exit 1
  fi
  # The newer sudo in Ubuntu 26.04 (sudo-rs) freezes a script that comes through a pipe as soon as one of its programs reads the
  # keyboard. The other form of the command works everywhere, so say that instead of hanging at the first question.
  if [ ! -t 0 ] && [[ " $* " != *" --yes "* ]] && [ -n "${SUDO_USER:-}" ] && (exec </dev/tty) 2>/dev/null \
     && sudo --version 2>/dev/null | grep -qi 'sudo-rs'; then
    echo "On this system, please start it this way instead (nothing was changed):" >&2
    echo >&2; echo "  sudo bash -c \"\$(curl -fsSL $base/install.sh)\"" >&2; echo >&2
    exit 1
  fi
  for c in curl tar sha256sum; do
    command -v "$c" >/dev/null || { echo "missing '$c' (install it, then run this again)" >&2; exit 1; }
  done
  local tmp; tmp=$(mktemp -d /tmp/media-stack.XXXXXX)
  TMPDIR_MS=$tmp; trap cleanup EXIT
  echo "Downloading Medialicious $version ..."
  curl -fsSL --retry 3 "$base/$name.tar.gz" -o "$tmp/$name.tar.gz" || { echo "download failed: $base/$name.tar.gz" >&2; exit 1; }
  if ! echo "$sha  $tmp/$name.tar.gz" | sha256sum -c --status; then
    echo "The download doesn't match its checksum, so it was NOT run. Try again later; if it keeps happening," >&2
    echo "the file on the server is not the one this installer expects." >&2
    exit 1
  fi
  echo "Checksum OK."
  tar -xzf "$tmp/$name.tar.gz" -C "$tmp"
  # questions are read from the keyboard (/dev/tty), so they work even though this script came through a pipe
  # (/dev/tty can exist but not be openable when there is no terminal, e.g. in scripts: test by opening it)
  local in=/dev/null; if (exec </dev/tty) 2>/dev/null; then in=/dev/tty; fi
  MS_BASE_URL=$base bash "$tmp/$name/install.sh" "$@" <"$in"
}

main "$@"

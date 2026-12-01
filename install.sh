#!/bin/sh
# ux installer - the unkernel app explorer
#
#   curl -fsSL https://raw.githubusercontent.com/davidgeller/unkernel-fun/main/install.sh | sh
#
# Installs python3 (with curses + TLS certs) if missing, puts `ux` in
# /usr/local/bin (plus an `apps` alias) and launches it.
#   UX_URL=<url>     download ux from somewhere else
#   UX_NO_LAUNCH=1   don't start ux when done
set -e

UX_URL="${UX_URL:-https://raw.githubusercontent.com/davidgeller/unkernel-fun/main/ux}"
BIN_DIR="${BIN_DIR:-/usr/local/bin}"

say()  { printf '\033[36m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[31mxx\033[0m %s\n' "$*" >&2; exit 1; }

if [ "$(id -u)" -eq 0 ]; then SUDO=""
elif command -v sudo >/dev/null 2>&1; then SUDO="sudo"
else die "need root or sudo"; fi

have_python() {
  command -v python3 >/dev/null 2>&1 && python3 -c 'import curses, ssl' >/dev/null 2>&1
}

if ! have_python; then
  if command -v apk >/dev/null 2>&1; then
    say "installing python3 (apk)"
    $SUDO apk add --no-cache python3 ncurses-terminfo-base ca-certificates >/dev/null
  elif command -v apt-get >/dev/null 2>&1; then
    say "installing python3 (apt)"
    $SUDO apt-get install -y -qq python3 ca-certificates ncurses-base >/dev/null 2>&1 || {
      $SUDO apt-get update -qq && $SUDO apt-get install -y -qq python3 ca-certificates ncurses-base >/dev/null; }
  else
    die "no apk or apt-get found - boot the Alpine or Debian distro"
  fi
  have_python || die "python3 with curses is still missing"
fi

say "downloading ux"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
if command -v curl >/dev/null 2>&1; then curl -fsSL "$UX_URL" -o "$TMP"
else wget -qO "$TMP" "$UX_URL"; fi
head -n 1 "$TMP" | grep -q python3 || die "download from $UX_URL doesn't look like ux"
python3 -c "import sys; compile(open(sys.argv[1]).read(), 'ux', 'exec')" "$TMP" || die "downloaded ux failed to compile"

$SUDO mkdir -p "$BIN_DIR"
$SUDO install -m 755 "$TMP" "$BIN_DIR/ux"
$SUDO ln -sf ux "$BIN_DIR/apps"

say "installed: type  ux  (or apps) to open the catalog, ux --help for the tools"

if [ -z "$UX_NO_LAUNCH" ] && (: </dev/tty) 2>/dev/null; then
  exec "$BIN_DIR/ux" </dev/tty >/dev/tty 2>&1
fi

#!/usr/bin/env bash
# Installer for screensavers (terminal screensaver collection).
#
#   curl -fsSL https://raw.githubusercontent.com/YOUR_GITHUB_USER/screensavers/main/install.sh | sudo bash
#
# Run as root (sudo)  -> installs to /usr/local/bin
# Run as a normal user -> installs to ~/.local/bin (no sudo needed)
#
# Options (pass after `bash -s --` when piping):
#   --uninstall     remove screensavers
#   --prefix DIR    install under DIR/bin instead
#
# Environment overrides: SCREENSAVERS_REPO, SCREENSAVERS_BRANCH, SCREENSAVERS_URL
set -euo pipefail

REPO="${SCREENSAVERS_REPO:-erkfuntime-lang/terminal-screensavers}"
BRANCH="${SCREENSAVERS_BRANCH:-main}"
URL="${SCREENSAVERS_URL:-https://raw.githubusercontent.com/${REPO}/${BRANCH}/screensavers.py}"
NAME="screensavers"
ALIAS="saver"
UNINSTALL=0
PREFIX="${PREFIX:-}"

while [ $# -gt 0 ]; do
  case "$1" in
    --uninstall) UNINSTALL=1 ;;
    --prefix) shift; PREFIX="${1:?--prefix needs a directory}" ;;
    -h|--help) sed -n '2,15p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

if [ -z "$PREFIX" ]; then
  if [ "$(id -u)" -eq 0 ]; then PREFIX=/usr/local; else PREFIX="$HOME/.local"; fi
fi
BIN="$PREFIX/bin"

say() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

if [ "$UNINSTALL" -eq 1 ]; then
  rm -f "$BIN/$NAME"
  [ -L "$BIN/$ALIAS" ] && [ "$(readlink "$BIN/$ALIAS")" = "$NAME" ] && rm -f "$BIN/$ALIAS"
  say "Removed $NAME from $BIN"
  exit 0
fi

# --- Python 3 with curses ---------------------------------------------------
have_curses() { command -v python3 >/dev/null 2>&1 && python3 -c 'import curses' >/dev/null 2>&1; }
if ! have_curses; then
  if [ "$(id -u)" -eq 0 ] && command -v apt-get >/dev/null 2>&1; then
    say "Installing python3 (needed for curses)..."
    apt-get update -qq && apt-get install -y python3
  fi
  have_curses || die "python3 with the curses module is required. On Debian/Ubuntu/WSL: sudo apt install python3"
fi

# --- Get the script ---------------------------------------------------------
HERE="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
if [ -n "$HERE" ] && [ -f "$HERE/screensavers.py" ]; then
  say "Installing from local checkout ($HERE)"
  cp "$HERE/screensavers.py" "$TMP"
else
  say "Downloading $URL"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$URL" -o "$TMP" || die "download failed (check the repo name / branch)"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$TMP" "$URL" || die "download failed (check the repo name / branch)"
  else
    die "need curl or wget"
  fi
fi
head -n1 "$TMP" | grep -q '^#!.*python' || die "downloaded file doesn't look like screensavers.py"

# --- Install ----------------------------------------------------------------
install -d "$BIN"
install -m 0755 "$TMP" "$BIN/$NAME"
if [ ! -e "$BIN/$ALIAS" ] || [ -L "$BIN/$ALIAS" ]; then
  ln -sf "$NAME" "$BIN/$ALIAS"
fi
say "Installed: $BIN/$NAME (also available as '$ALIAS')"

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "note: $BIN is not on your PATH. Add this to ~/.bashrc:"
     echo "      export PATH=\"$BIN:\$PATH\"" ;;
esac
echo
echo "Run it with:  $NAME        (menu)"
echo "              $NAME -r     (random)     $NAME -c 20  (cycle all)"

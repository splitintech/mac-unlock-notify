#!/bin/zsh
# Install mac-unlock-notify for the current macOS user.
set -euo pipefail

REPO_DIR="${0:A:h}"
LABEL="com.mac-unlock-notify"
ZSH_BIN="/bin/zsh"
LIBEXEC_DIR="$HOME/.local/libexec/mac-unlock-notify"
BIN_DIR="$HOME/.local/bin"
CONFIG_DIR="$HOME/.config/mac-unlock-notify"
ENV_FILE="$CONFIG_DIR/env"
PLIST="$HOME/Library/LaunchAgents/${LABEL}.plist"
LOG_FILE="$HOME/Library/Logs/mac-unlock-notify.log"
TEMPLATE="$REPO_DIR/share/com.mac-unlock-notify.plist.template"
WATCHER_SRC="$REPO_DIR/bin/mac-unlock-notify"
READER_SRC="$REPO_DIR/bin/read-lock-state.py"

webhook=""
destination_kind=""
skip_test=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [--webhook URL | --local-receiver URL] [--skip-test]

Installs a LaunchAgent that Slack-notifies your phone when this Mac unlocks.

  --webhook URL   Slack incoming webhook (otherwise you will be prompted)
  --local-receiver URL   Use an HTTP receiver on this Mac for testing
  --skip-test     Do not send a Slack test after install
  --help          Show this help
EOF
}

require_macos() {
  if [[ "$(uname -s)" != "Darwin" ]]; then
    print -r -- "error: this installer only runs on macOS." >&2
    exit 1
  fi
}

looks_like_webhook() {
  [[ "$1" == https://hooks.slack.com/services/* ]]
}

looks_like_local_receiver() {
  /usr/bin/python3 - "$1" <<'PY'
from urllib.parse import urlsplit
import sys

try:
    url = urlsplit(sys.argv[1])
    valid = (url.scheme == "http" and url.hostname in {"127.0.0.1", "::1"}
             and url.username is None and url.password is None and bool(url.port)
             and not url.fragment and not any(c.isspace() for c in sys.argv[1]))
except ValueError:
    valid = False
sys.exit(0 if valid else 1)
PY
}

prompt_webhook() {
  local entered
  print -r -- "Paste your Slack incoming webhook URL (input hidden):"
  read -rs entered
  print
  if ! looks_like_webhook "$entered"; then
    print -r -- "error: URL must start with https://hooks.slack.com/services/" >&2
    exit 1
  fi
  webhook="$entered"
}

write_env() {
  mkdir -p "$CONFIG_DIR"
  chmod 700 "$CONFIG_DIR"
  umask 077
  print -r -- "SLACK_WEBHOOK=${(q)webhook}" > "$ENV_FILE"
  chmod 600 "$ENV_FILE"
}

install_watcher() {
  mkdir -p "$LIBEXEC_DIR" "$BIN_DIR" "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
  /bin/cp "$WATCHER_SRC" "$LIBEXEC_DIR/mac-unlock-notify"
  /bin/cp "$READER_SRC" "$LIBEXEC_DIR/read-lock-state.py"
  chmod 755 "$LIBEXEC_DIR/mac-unlock-notify"
  ln -sfn "$LIBEXEC_DIR/mac-unlock-notify" "$BIN_DIR/mac-unlock-notify"
}

render_plist() {
  /usr/bin/python3 - "$TEMPLATE" "$PLIST" "$LABEL" "$ZSH_BIN" "$LIBEXEC_DIR/mac-unlock-notify" "$LOG_FILE" <<'PY'
import os
import plistlib
from pathlib import Path
import sys
import tempfile

template, destination, label, shell, watcher, log = sys.argv[1:]
with open(template, "rb") as source:
    agent = plistlib.load(source)
agent.update(Label=label, ProgramArguments=[shell, watcher, "--watch"],
             StandardOutPath=log, StandardErrorPath=log)
with tempfile.NamedTemporaryFile(dir=Path(destination).parent, delete=False) as output:
    plistlib.dump(agent, output)
os.chmod(output.name, 0o644)
os.replace(output.name, destination)
PY
}

load_agent() {
  local uid domain
  uid="$(id -u)"
  domain="gui/${uid}"
  launchctl bootout "${domain}/${LABEL}" >/dev/null 2>&1 || true
  launchctl enable "${domain}/${LABEL}" 2>/dev/null || true
  if launchctl bootstrap "$domain" "$PLIST" 2>/dev/null; then
    print -r -- "loaded LaunchAgent via launchctl bootstrap"
    return 0
  fi
  launchctl unload "$PLIST" >/dev/null 2>&1 || true
  launchctl load -w "$PLIST"
  print -r -- "loaded LaunchAgent via launchctl load"
}

ensure_path_hint() {
  if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    print -r -- "note: add $BIN_DIR to PATH to run mac-unlock-notify from any terminal"
    print -r -- "      echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.zshrc"
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --webhook|--local-receiver)
      if [[ $# -lt 2 || -n "$destination_kind" ]]; then
        print -r -- "error: choose one delivery destination and supply its URL" >&2
        exit 1
      fi
      destination_kind="$1"
      webhook="$2"
      shift 2
      ;;
    --skip-test)
      skip_test=1
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      print -r -- "unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

require_macos

if [[ ! -f "$WATCHER_SRC" || ! -f "$READER_SRC" || ! -f "$TEMPLATE" ]]; then
  print -r -- "error: run install.sh from a complete clone of this repo." >&2
  exit 1
fi

if [[ -z "$webhook" && -f "$ENV_FILE" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
  webhook="${SLACK_WEBHOOK:-}"
fi

if [[ "$destination_kind" == --local-receiver ]]; then
  if ! looks_like_local_receiver "$webhook"; then
    print -r -- "error: use an HTTP loopback URL with an explicit port" >&2
    exit 1
  fi
elif [[ -z "$webhook" ]]; then
  if [[ ! -t 0 ]]; then
    print -r -- "error: pass --webhook URL when stdin is not a terminal." >&2
    exit 1
  fi
  prompt_webhook
elif ! looks_like_webhook "$webhook" && ! { [[ -z "$destination_kind" ]] && looks_like_local_receiver "$webhook"; }; then
  print -r -- "error: URL must start with https://hooks.slack.com/services/" >&2
  exit 1
fi

write_env
install_watcher
render_plist
load_agent

print -r -- "installed $LABEL"
print -r -- "  watcher: $LIBEXEC_DIR/mac-unlock-notify"
print -r -- "  config:  $ENV_FILE"
print -r -- "  plist:   $PLIST"
print -r -- "  log:     $LOG_FILE"
ensure_path_hint

if (( skip_test == 0 )); then
  print -r -- "sending one delivery test to the configured receiver…"
  "$LIBEXEC_DIR/mac-unlock-notify" --test
  if looks_like_webhook "$webhook"; then
    print -r -- "if your iPhone did not banner, set Slack → Notifications → Immediately, even if I'm active"
  fi
fi

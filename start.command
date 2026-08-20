#!/usr/bin/env bash
#
# Double-click this file to open your job dashboard.
#
# It starts the small local web server if it is not already running, rebuilds
# the dashboard from the latest tracker data, and opens it in your browser.
# Running it twice does not start a second server.
#
set -euo pipefail

# Work from the folder this file lives in, which is what double-clicking needs.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_ROOT"

VENV_PYTHON=".venv/bin/python3"
PID_FILE=".server.pid"
LOG_FILE="${TMPDIR:-/tmp}/job-search-kit-server.log"
SECONDS_TO_WAIT_FOR_SERVER=10

say()  { printf '%s\n' "$*"; }
fail() { printf '\nCould not start: %s\n' "$*" >&2; read -r -p "Press Return to close this window." _ || true; exit 1; }

if [ ! -x "$VENV_PYTHON" ]; then
    fail "the Python environment is missing. Open Terminal in this folder and run: bash install.sh"
fi

# Where the server listens. app/config.py is the single source of truth, and it
# honours the JOBKIT_HOST and JOBKIT_PORT environment variables.
DASHBOARD_URL="$("$VENV_PYTHON" -c 'from app import config; print(config.API_BASE)')"
HEALTH_URL="$DASHBOARD_URL/api/health"

# Two conditions, because either one alone lies. A live PID can belong to a
# process that has already stopped serving, or to whatever the operating system
# gave that number next; a health check alone would accept some other program
# sitting on the port.
server_is_running() {
    [ -f "$PID_FILE" ] || return 1
    local pid
    pid="$(cat "$PID_FILE" 2>/dev/null || true)"
    [ -n "$pid" ] || return 1
    kill -0 "$pid" 2>/dev/null || return 1
    curl -fsS -m 2 -o /dev/null "$HEALTH_URL" 2>/dev/null
}

if server_is_running; then
    say "The dashboard server is already running."
else
    # Left behind by an abrupt shutdown, or by a process that is alive but no
    # longer answering. Either way the file is worthless, so start fresh.
    rm -f "$PID_FILE"
    say "Starting the dashboard server. Its log is at:"
    say "  $LOG_FILE"
    nohup "$VENV_PYTHON" app/server.py >>"$LOG_FILE" 2>&1 &

    waited=0
    until server_is_running; do
        if [ "$waited" -ge "$SECONDS_TO_WAIT_FOR_SERVER" ]; then
            fail "the server did not come up within ${SECONDS_TO_WAIT_FOR_SERVER}s. The last lines of $LOG_FILE say why."
        fi
        sleep 1
        waited=$((waited + 1))
    done
    say "Server up."
fi

say "Rebuilding the dashboard from your tracker."
"$VENV_PYTHON" app/dashboard.py || fail "the dashboard could not be rebuilt. See the message above."

say "Opening $DASHBOARD_URL"
open "$DASHBOARD_URL"

say ""
say "You can close this window. The server keeps running in the background."
say "To stop it, run:  kill \$(cat \"$REPO_ROOT/$PID_FILE\")"

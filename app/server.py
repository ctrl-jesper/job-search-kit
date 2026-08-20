"""Local web server for the job-search-kit dashboard.

Serves the generated dashboard.html and the small JSON API its JavaScript
calls. Binds loopback only, so nothing outside this machine can reach it.
Standard library only, no framework.

Routes, all of them things dashboard.html actually calls:

    GET    /                      dashboard.html
    GET    /dashboard             dashboard.html
    GET    /api/health            {ok, records, next_entry_number, ...}
    GET    /api/tracker           the tracker database
    GET    /api/tracker/stats     pipeline analytics
    GET    /api/dismissed         jobs the user disregarded during scan review
    GET    /outputs/<path>        the generated CV and cover-letter files
    POST   /api/track-job         add a job to the tracker
    POST   /api/dismiss-job       disregard a scan result
    POST   /api/undismiss-job     restore a disregarded scan result
    POST   /api/tracker/swap-rank swap the priority of two entries
    POST   /api/tracker/set-rank  set the priority of one entry
    POST   /api/start-cv-session  open a terminal running the agent CLI
    POST   /api/start-scan        open a terminal running the scan
    PATCH  /api/tracker/<n>       update one record

Run it:

    python3 app/server.py
    python3 app/server.py --port 8765

Everything it needs comes from app/config.py. Logs go to stderr; start.command
redirects them into a file in the system temp directory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if __package__ in (None, ""):
    # Lets `python3 app/server.py` work from the repo root, not only
    # `python3 -m app.server`.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config
from app import tracker_core as tc
from app import tracker_stats as ts

# Only loopback names may be bound. A job tracker holds personal data and has
# no authentication, so it must never be reachable from the network.
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "::1")

# Written on startup so start.command can tell whether a server is already up.
PID_PATH = config.ROOT / ".server.pid"

# Relative paths, resolved against config.ROOT at call time.
VENV_ACTIVATE = Path(".venv") / "bin" / "activate"
SCANNER_SCRIPT = Path("app") / "scanner.py"
DASHBOARD_SCRIPT = Path("app") / "dashboard.py"

PATCH_PATH_RE = re.compile(r"^/api/tracker/(\d+)$")

OUTPUT_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument"
        ".wordprocessingml.document"
    ),
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}
FALLBACK_CONTENT_TYPE = "application/octet-stream"

# What the dashboard's two Author buttons ask the agent to do. Both drive the
# apply workflow, which is the only CV workflow that exists; the quick variant
# just tells the agent to keep the question round short.
#
# These arrive as a command-line argument, not as something the user typed at
# the agent's prompt, so a slash command like "/apply" would be read as literal
# text rather than expanded. Name the prompt file instead.
CV_SESSION_INSTRUCTIONS = {
    "apply": (
        "Read AGENTS.md, then open codex/prompts/apply.md and follow it for "
        "tracker entry {entry}. The job advert is at {url}. Follow "
        "codex/methodology.md in full."
    ),
    "cv-freeform": (
        "Read AGENTS.md, then open codex/prompts/apply.md and follow it for "
        "tracker entry {entry}, in quick mode. The job advert is at {url}. "
        "Follow codex/methodology.md in full. Draft the CV and the cover "
        "letter in one pass, and ask only the questions that change the output."
    ),
}

SCAN_REVIEW_INSTRUCTION = (
    "Read AGENTS.md, then open codex/prompts/scan-review.md and follow it over "
    "the results in data/latest_scan.json. The scan has already finished."
)


class TerminalLaunchUnsupported(Exception):
    """Raised when we cannot open a terminal window for the user.

    Carries the exact command they should run by hand instead, so the
    dashboard can show it rather than a dead end.
    """

    def __init__(self, command: str):
        super().__init__(command)
        self.command = command


# ------------------------------------------------------- terminal launch ----

def _repo_shell_prefix() -> str:
    """`cd` into the repo and activate the virtual environment, if there is one."""
    parts = [f"cd {shlex.quote(str(config.ROOT))}"]
    activate = config.ROOT / VENV_ACTIVATE
    if activate.exists():
        parts.append(f"source {shlex.quote(str(activate))}")
    return " && ".join(parts)


def _agent_command(instruction: str) -> str:
    """The shell command that hands one instruction to the user's agent CLI."""
    return f"{shlex.quote(config.AGENT_CLI)} {shlex.quote(instruction)}"


def _open_terminal(shell_command: str) -> None:
    """Open a new Terminal window on macOS and run one shell command in it.

    On anything else we have no reliable way to open a window the user can
    talk to, so we hand the command back for them to paste.
    """
    if sys.platform != "darwin":
        raise TerminalLaunchUnsupported(shell_command)
    # AppleScript string escaping: backslashes first, then double quotes.
    payload = shell_command.replace("\\", "\\\\").replace('"', '\\"')
    script = (
        f'tell application "Terminal" to do script "{payload}"\n'
        f'tell application "Terminal" to activate'
    )
    try:
        subprocess.Popen(["osascript", "-e", script])
    except OSError as e:
        raise tc.TrackerError(
            f"Could not open a Terminal window ({e}). Run this from the repo "
            f"root instead: {shell_command}",
            status_code=500,
        )


def start_cv_session(entry_number: int, mode: str) -> dict:
    """Open a terminal where the agent drafts the CV and cover letter for one entry."""
    instruction_template = CV_SESSION_INSTRUCTIONS.get(mode)
    if instruction_template is None:
        supported = ", ".join(sorted(CV_SESSION_INSTRUCTIONS))
        raise tc.TrackerError(
            f"Unknown session mode '{mode}'. Supported modes: {supported}.",
            status_code=400,
        )

    db = tc.load()
    record = tc.find_by_entry(db, entry_number)
    if record is None:
        raise tc.TrackerError(
            f"Tracker entry #{entry_number} not found.", status_code=404
        )
    apply_url = record.get("apply_url")
    if not apply_url:
        raise tc.TrackerError(
            f"Tracker entry #{entry_number} has no apply_url, so the agent would "
            f"have no job advert to work from. Add the URL first.",
            status_code=400,
        )

    instruction = instruction_template.format(entry=entry_number, url=apply_url)
    shell_command = f"{_repo_shell_prefix()} && {_agent_command(instruction)}"
    _open_terminal(shell_command)
    return {
        "ok": True,
        "entry_number": entry_number,
        "mode": mode,
        "role": record.get("role"),
        "company": record.get("company"),
        "url": apply_url,
        "instruction": instruction,
    }


def start_scan_session() -> dict:
    """Open a terminal that scans the configured sources, then triages the results.

    The scan itself is deterministic Python, so it runs directly rather than
    through the agent. The dashboard is rebuilt as soon as the scan lands, and
    only then does the agent take over for /scan-review, which is the part that
    needs judgment.
    """
    scanner = config.ROOT / SCANNER_SCRIPT
    if not scanner.exists():
        raise tc.TrackerError(
            f"The scanner is missing at {SCANNER_SCRIPT}. Reinstall the kit or "
            f"restore that file before scanning.",
            status_code=500,
        )

    shell_command = " && ".join([
        _repo_shell_prefix(),
        f"python3 {shlex.quote(str(SCANNER_SCRIPT))}",
        f"python3 {shlex.quote(str(DASHBOARD_SCRIPT))}",
        _agent_command(SCAN_REVIEW_INSTRUCTION),
    ])
    _open_terminal(shell_command)
    return {
        "ok": True,
        "instruction": SCAN_REVIEW_INSTRUCTION,
    }


# ---------------------------------------------------------------- routing ----

class Handler(BaseHTTPRequestHandler):
    server_version = "JobSearchKit/1.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.log_date_time_string(), fmt % args))

    # ---------------------------------------------------------- responses --

    def _write_json(self, status: int, body: dict) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _write_file(self, path: Path, content_type: str) -> None:
        if not path.is_file():
            self._write_json(404, {"ok": False, "reason": f"file not found: {path.name}"})
            return
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _write_tracker_error(self, error: tc.TrackerError) -> None:
        payload = {"ok": False, "reason": error.message}
        payload.update(error.extra)
        self._write_json(error.status_code, payload)

    def _write_launch_unsupported(self, error: TerminalLaunchUnsupported) -> None:
        """Not an error the user caused, so say what to run instead."""
        self._write_json(501, {
            "ok": False,
            "reason": (
                f"Opening a terminal automatically only works on macOS "
                f"(this machine reports '{sys.platform}'). Run this from the "
                f"repo root instead: {error.command}"
            ),
            "command": error.command,
            "platform": sys.platform,
        })

    def _read_body_json(self) -> dict:
        """Parse the request body, or {} when there is none."""
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        if not raw.strip():
            return {}
        return json.loads(raw)

    # ---------------------------------------------------------------- GET --

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path

        if path in ("/", "/dashboard"):
            if not config.DASHBOARD_PATH.is_file():
                self._write_json(404, {
                    "ok": False,
                    "reason": (
                        "No dashboard has been generated yet. Run "
                        "`python3 app/dashboard.py` and reload."
                    ),
                })
                return
            self._write_file(config.DASHBOARD_PATH, "text/html; charset=utf-8")
            return

        if path == "/api/health":
            self._serve_health()
            return

        if path == "/api/tracker":
            try:
                self._write_json(200, tc.load())
            except tc.TrackerError as e:
                self._write_tracker_error(e)
            return

        if path == "/api/tracker/stats":
            try:
                self._write_json(200, ts.compute_stats(tc.load()))
            except tc.TrackerError as e:
                self._write_tracker_error(e)
            return

        if path == "/api/dismissed":
            try:
                self._write_json(200, tc.load_dismissed_payload())
            except tc.TrackerError as e:
                self._write_tracker_error(e)
            return

        if path.startswith("/outputs/"):
            self._serve_output_file(path)
            return

        self._write_json(404, {"ok": False, "reason": f"no route for GET {path}"})

    def _serve_health(self) -> None:
        try:
            db = tc.load()
        except tc.TrackerError as e:
            self._write_tracker_error(e)
            return
        self._write_json(200, {
            "ok": True,
            "records": len(db.get("records", [])),
            "next_entry_number": db.get("next_entry_number"),
            "updated_at": db.get("meta", {}).get("updated_at"),
            "agent_cli": config.AGENT_CLI,
        })

    def _serve_output_file(self, request_path: str) -> None:
        """Serve one generated CV or cover letter from the outputs folder."""
        relative = urllib.parse.unquote(request_path)[len("/outputs/"):]
        outputs_root = config.OUTPUTS_DIR.resolve()
        candidate = (outputs_root / relative).resolve()
        try:
            candidate.relative_to(outputs_root)
        except ValueError:
            self._write_json(403, {
                "ok": False,
                "reason": f"refusing to serve {relative}: it points outside outputs/",
            })
            return
        content_type = OUTPUT_CONTENT_TYPES.get(
            candidate.suffix.lower(), FALLBACK_CONTENT_TYPE
        )
        self._write_file(candidate, content_type)

    # --------------------------------------------------------------- POST --

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path

        try:
            body = self._read_body_json()
        except json.JSONDecodeError as e:
            self._write_json(400, {"ok": False, "reason": f"invalid json body: {e}"})
            return
        except UnicodeDecodeError as e:
            self._write_json(400, {"ok": False, "reason": f"body is not UTF-8: {e}"})
            return

        routes = {
            "/api/track-job": self._post_track_job,
            "/api/dismiss-job": self._post_dismiss_job,
            "/api/undismiss-job": self._post_undismiss_job,
            "/api/tracker/swap-rank": self._post_swap_rank,
            "/api/tracker/set-rank": self._post_set_rank,
            "/api/start-cv-session": self._post_start_cv_session,
            "/api/start-scan": self._post_start_scan,
        }
        handler = routes.get(path)
        if handler is None:
            self._write_json(404, {"ok": False, "reason": f"no route for POST {path}"})
            return
        try:
            handler(body)
        except tc.TrackerError as e:
            self._write_tracker_error(e)
        except TerminalLaunchUnsupported as e:
            self._write_launch_unsupported(e)

    def _post_track_job(self, body: dict) -> None:
        """Add a job to the tracker.

        The dashboard's Track button sends a scan_id. A job typed in by hand
        (or added by the agent) sends url plus role, which is the same path
        `app/track_job_cli.py --manual` takes.
        """
        scan_id = body.get("scan_id")
        url = body.get("url")
        if scan_id:
            self._write_json(200, tc.track_scan_job(scan_id))
            return
        if url and body.get("role"):
            self._write_json(200, tc.track_manual_job(
                role=body.get("role"),
                company=body.get("company"),
                url=url,
                tier=body.get("tier"),
                deadline=body.get("deadline"),
                location=body.get("location"),
                note=body.get("note"),
            ))
            return
        if url:
            # A bare URL means "find it in the latest scan for me".
            self._write_json(200, tc.track_by_url(url))
            return
        self._write_json(400, {
            "ok": False,
            "reason": (
                "track-job needs either scan_id (a job from the latest scan) or "
                "url, optionally with role and company for a manual add."
            ),
        })

    def _post_dismiss_job(self, body: dict) -> None:
        scan_id = body.get("scan_id")
        if not scan_id:
            self._write_json(400, {"ok": False, "reason": "dismiss-job needs scan_id"})
            return
        self._write_json(200, tc.dismiss_job(scan_id))

    def _post_undismiss_job(self, body: dict) -> None:
        url = body.get("url")
        if not url:
            self._write_json(400, {"ok": False, "reason": "undismiss-job needs url"})
            return
        self._write_json(200, tc.undismiss_job(url))

    def _post_swap_rank(self, body: dict) -> None:
        entry_a = body.get("entry_a")
        entry_b = body.get("entry_b")
        if not isinstance(entry_a, int) or not isinstance(entry_b, int):
            self._write_json(400, {
                "ok": False,
                "reason": "swap-rank needs entry_a and entry_b as whole numbers",
            })
            return
        self._write_json(200, tc.swap_ranks(entry_a, entry_b))

    def _post_set_rank(self, body: dict) -> None:
        entry_number = body.get("entry_number")
        rank = body.get("rank")
        if not isinstance(entry_number, int) or not isinstance(rank, int):
            self._write_json(400, {
                "ok": False,
                "reason": "set-rank needs entry_number and rank as whole numbers",
            })
            return
        self._write_json(200, tc.set_rank(entry_number, rank))

    def _post_start_cv_session(self, body: dict) -> None:
        entry_number = body.get("entry_number")
        mode = body.get("mode")
        if not isinstance(entry_number, int):
            self._write_json(400, {
                "ok": False,
                "reason": "start-cv-session needs entry_number as a whole number",
            })
            return
        self._write_json(200, start_cv_session(entry_number, mode))

    def _post_start_scan(self, body: dict) -> None:
        self._write_json(200, start_scan_session())

    # -------------------------------------------------------------- PATCH --

    def do_PATCH(self):
        path = urllib.parse.urlparse(self.path).path
        match = PATCH_PATH_RE.match(path)
        if match is None:
            self._write_json(404, {"ok": False, "reason": f"no route for PATCH {path}"})
            return
        entry_number = int(match.group(1))
        try:
            body = self._read_body_json()
        except json.JSONDecodeError as e:
            self._write_json(400, {"ok": False, "reason": f"invalid json body: {e}"})
            return
        try:
            record = tc.patch_entry(entry_number, body)
            self._write_json(200, {"ok": True, "record": record})
        except tc.TrackerError as e:
            self._write_tracker_error(e)

    # ------------------------------------------------------------ OPTIONS --

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", config.API_BASE)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


# ------------------------------------------------------------------- main ----

def write_pid_file() -> None:
    PID_PATH.write_text(f"{os.getpid()}\n", encoding="utf-8")


def remove_pid_file() -> None:
    try:
        PID_PATH.unlink()
    except FileNotFoundError:
        pass


def _stop_on_sigterm(signum, frame) -> None:
    """start.command stops the server with SIGTERM.

    Turning that into the same shutdown as Ctrl-C means the PID file always
    gets cleaned up, so the next launch does not think a server is still up.
    """
    raise KeyboardInterrupt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default=config.HOST)
    parser.add_argument("--port", type=int, default=config.PORT)
    args = parser.parse_args()

    if args.host not in LOOPBACK_HOSTS:
        print(
            f"Refusing to bind {args.host}: this server has no authentication and "
            f"holds personal data, so it serves loopback only "
            f"({', '.join(LOOPBACK_HOSTS)}).",
            file=sys.stderr,
        )
        return 2

    config.ensure_runtime_dirs()

    try:
        httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as e:
        print(
            f"Could not start on {args.host}:{args.port} ({e}). Another copy of "
            f"the server is probably already running. Close it, or set "
            f"JOBKIT_PORT to a free port.",
            file=sys.stderr,
        )
        return 1

    write_pid_file()
    signal.signal(signal.SIGTERM, _stop_on_sigterm)

    base = f"http://{args.host}:{args.port}"
    print(f"Job search kit is serving {base}/", file=sys.stderr)
    print(f"  Dashboard: {base}/", file=sys.stderr)
    print(f"  Health:    {base}/api/health", file=sys.stderr)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Stopping.", file=sys.stderr)
    finally:
        httpd.server_close()
        remove_pid_file()
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Tests for the track_job_cli dismiss and undismiss modes.

Paths are redirected to a temp directory by TempTracker, borrowed from
test_tracker_core, so nothing here touches the real tracker, the real scan,
or the real dismissed archive. No network is involved: dismissal reads the
scan file and writes the dismissed file, nothing else.

Run with pytest, or directly:
    python app/tests/test_track_job_cli.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    # Lets this file run as `python app/tests/test_track_job_cli.py`.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app import config
from app import track_job_cli as cli
from app.tests.test_tracker_core import TempTracker

SCAN_JOB = {
    "id": "example-bank-4242",
    "company": "Example Bank",
    "title": "Compliance Lead",
    "location": "Copenhagen, Denmark",
    "region": "Denmark",
    "source_type": "bank",
    "url": "https://boards.greenhouse.io/example/jobs/4242",
    "score": 18.0,
}


def _write_scan(jobs: list[dict]) -> None:
    config.SCAN_PATH.write_text(
        json.dumps({"scan_timestamp": "2026-01-01T00:00:00Z", "jobs": jobs}),
        encoding="utf-8",
    )


def _run(argv: list[str]) -> int:
    """Call the CLI's main() with a patched argv, as a shell would."""
    saved = sys.argv
    sys.argv = ["track_job_cli.py", *argv]
    try:
        return cli.main()
    finally:
        sys.argv = saved


def _read_dismissed() -> list[dict]:
    if not config.DISMISSED_PATH.exists():
        return []
    return json.loads(config.DISMISSED_PATH.read_text(encoding="utf-8"))["dismissed"]


# ------------------------------------------------------------- happy path ----

def test_dismiss_stores_the_whole_scan_record():
    """The dashboard renders dismissed rows from the same fields as live ones."""
    with TempTracker():
        _write_scan([SCAN_JOB])

        assert _run(["--dismiss", SCAN_JOB["id"]]) == 0

        dismissed = _read_dismissed()
        assert len(dismissed) == 1
        entry = dismissed[0]
        # A bare {url, date, reason} stub would render as a blank row.
        assert entry["url"] == SCAN_JOB["url"]
        assert entry["title"] == "Compliance Lead"
        assert entry["company"] == "Example Bank"
        assert entry["location"] == "Copenhagen, Denmark"
        assert entry["dismissed_at"]


def test_undismiss_removes_the_url_again():
    with TempTracker():
        _write_scan([SCAN_JOB])
        assert _run(["--dismiss", SCAN_JOB["id"]]) == 0

        assert _run(["--undismiss", SCAN_JOB["url"]]) == 0
        assert _read_dismissed() == []


# ----------------------------------------------------------- failure paths ----

def test_dismiss_unknown_scan_id_exits_2_and_writes_nothing():
    with TempTracker():
        _write_scan([SCAN_JOB])

        assert _run(["--dismiss", "no-such-job-9999"]) == 2
        assert _read_dismissed() == []


def test_dismiss_rejects_a_url_in_place_of_a_scan_id():
    with TempTracker():
        _write_scan([SCAN_JOB])

        assert _run(["--dismiss", SCAN_JOB["url"]]) == 2
        assert _read_dismissed() == []


def test_dismiss_without_a_scan_file_exits_3():
    with TempTracker():
        assert not config.SCAN_PATH.exists()

        assert _run(["--dismiss", SCAN_JOB["id"]]) == 3
        assert _read_dismissed() == []


def test_undismiss_unknown_url_exits_2():
    with TempTracker():
        _write_scan([SCAN_JOB])

        assert _run(["--undismiss", "https://example.test/never-dismissed"]) == 2


def _run_all() -> int:
    tests = [
        value for name, value in sorted(globals().items())
        if name.startswith("test_") and callable(value)
    ]
    failures = 0
    for test in tests:
        try:
            test()
            print(f"PASS {test.__name__}")
        except Exception as error:  # noqa: BLE001 - the runner reports every failure
            failures += 1
            print(f"FAIL {test.__name__}: {type(error).__name__}: {error}")
    print(f"\n{len(tests) - failures}/{len(tests)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(_run_all())

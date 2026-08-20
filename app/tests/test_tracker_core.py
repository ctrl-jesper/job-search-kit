"""Tests for tracker_core against a throwaway data directory.

Every test redirects the paths on app.config to a temp directory, so nothing
here touches the real tracker. tracker_core reads config attributes at call
time, which is what makes that redirection work.

Run with pytest, or directly:
    python app/tests/test_tracker_core.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    # Lets this file run as `python app/tests/test_tracker_core.py`.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app import config
from app import tracker_core as tc

# Fields config exposes as paths that tracker_core (or ensure_runtime_dirs)
# may write to. Every one is redirected so a test never writes to the repo.
_REDIRECTED_PATHS = (
    "ROOT", "DATA_DIR", "OUTPUTS_DIR", "CV_INPUT_DIR",
    "TRACKER_PATH", "TRACKER_SEED_PATH", "SCAN_PATH",
    "DISMISSED_PATH", "HISTORY_DIR", "JDS_DIR",
)


class TempTracker:
    """Context manager giving a temp repo layout with a seeded tracker file."""

    def __init__(self, records: list[dict] | None = None):
        self.records = records if records is not None else []
        self._tempdir: tempfile.TemporaryDirectory | None = None
        self._saved: dict[str, Path] = {}

    def __enter__(self) -> "TempTracker":
        self._tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self._tempdir.name)
        data = self.root / "data"

        self._saved = {name: getattr(config, name) for name in _REDIRECTED_PATHS}
        config.ROOT = self.root
        config.DATA_DIR = data
        config.OUTPUTS_DIR = self.root / "outputs"
        config.CV_INPUT_DIR = self.root / "my-cvs"
        config.TRACKER_PATH = data / "tracker.json"
        config.TRACKER_SEED_PATH = data / "tracker.seed.json"
        config.SCAN_PATH = data / "latest_scan.json"
        config.DISMISSED_PATH = data / "dismissed.json"
        config.HISTORY_DIR = data / "history"
        config.JDS_DIR = data / "jds"

        data.mkdir(parents=True, exist_ok=True)
        next_number = max(
            (r["entry_number"] for r in self.records), default=0
        ) + 1
        config.TRACKER_PATH.write_text(
            json.dumps({"records": self.records, "next_entry_number": next_number}),
            encoding="utf-8",
        )
        return self

    def __exit__(self, *exc_info) -> None:
        for name, value in self._saved.items():
            setattr(config, name, value)
        assert self._tempdir is not None
        self._tempdir.cleanup()

    def read_db(self) -> dict:
        return json.loads(config.TRACKER_PATH.read_text(encoding="utf-8"))


def _seed_record(entry_number: int = 1, status: str = "Pipeline") -> dict:
    return {
        "entry_number": entry_number,
        "status": status,
        "role": "Test Role",
        "company": "TestCo",
        "rank": None,
        "last_updated": "2000-01-01",
        "stage_entered_at": tc.now_iso(),
        "cv_folder": None,
        "cv_docx": None,
        "cv_pdf": None,
        "cl_docx": None,
        "cl_pdf": None,
        "apply_url": "https://example.test/jobs/111",
        "note": None,
        "jd_file": None,
        "jd_fetched_at": None,
        "jd_status": None,
        "contact_name": None,
        "contact_title": None,
        "contact_email": None,
        "contact_phone": None,
        "contact_source": None,
        "history": [],
    }


# ------------------------------------------------------------ adding jobs ----

def test_add_manual_entry_writes_full_record():
    with TempTracker() as t:
        response = tc.track_manual_job(
            role="Compliance Lead",
            company="Example Bank",
            url="https://boards.greenhouse.io/example/jobs/4242",
            tier="A",
            note="Referred by a former colleague",
        )

        assert response["ok"] is True
        assert response["entry_number"] == 1
        assert response["status"] == "Pipeline"
        assert response["apply_label"] == "Greenhouse"

        record = t.read_db()["records"][0]
        assert record["role"] == "Compliance Lead"
        assert record["company"] == "Example Bank"
        assert record["tier"] == "A"
        assert record["note"] == "Referred by a former colleague"
        # Every field the dashboard reads must exist, even when empty.
        for field in ("cv_folder", "cv_docx", "cv_pdf", "cl_docx", "cl_pdf",
                      "contact_name", "contact_email", "jd_file", "jd_status"):
            assert field in record, f"missing record field: {field}"
        assert record["history"][0]["event"] == "added_manually"
        # Rank is assigned because Pipeline is a rankable stage.
        assert record["rank"] == 1
        assert t.read_db()["next_entry_number"] == 2


def test_add_manual_entry_rejects_missing_role():
    with TempTracker():
        try:
            tc.track_manual_job(role="", company="Example Bank", url="https://x.test/1")
        except tc.TrackerError as error:
            assert error.status_code == 400
            assert "role required" in error.message
        else:
            raise AssertionError("expected TrackerError when role is empty")


def test_duplicate_url_is_rejected_with_existing_entry():
    url = "https://boards.greenhouse.io/example/jobs/4242"
    with TempTracker():
        tc.track_manual_job(role="Compliance Lead", company="Example Bank", url=url)
        try:
            tc.track_manual_job(role="Compliance Lead", company="Example Bank", url=url)
        except tc.TrackerError as error:
            assert error.status_code == 409
            assert error.message == "duplicate"
            assert error.extra["entry_number"] == 1
        else:
            raise AssertionError("expected TrackerError for a duplicate URL")


def test_duplicate_detected_across_url_variants():
    """The same advert with tracking parameters must not be added twice."""
    with TempTracker():
        tc.track_manual_job(
            role="Compliance Lead",
            company="Example Bank",
            url="https://boards.greenhouse.io/example/jobs/4242",
        )
        try:
            tc.track_manual_job(
                role="Compliance Lead",
                company="Example Bank",
                url="https://boards.greenhouse.io/example/jobs/4242?utm_source=news",
            )
        except tc.TrackerError as error:
            assert error.status_code == 409
        else:
            raise AssertionError("expected TrackerError for a URL variant duplicate")


# ---------------------------------------------------------- patch_entry ----

def test_patch_entry_status_change_logs_history_event():
    with TempTracker(records=[_seed_record()]):
        record = tc.patch_entry(1, {"status": "Submitted", "note": "Applied today"})

        assert record["status"] == "Submitted"
        assert record["note"] == "Applied today"
        assert record["last_updated"] == tc.today_local()

        events = [h for h in record["history"] if h["event"] == "status_changed"]
        assert len(events) == 1
        assert events[0]["from"] == "Pipeline"
        assert events[0]["to"] == "Submitted"
        assert events[0]["at"].endswith("Z")
        # Submitted is not a rankable stage, so the rank is cleared.
        assert record["rank"] is None


def test_patch_entry_persists_to_disk():
    with TempTracker(records=[_seed_record()]) as t:
        tc.patch_entry(1, {"status": "Review", "cv_folder": "outputs/TestCo - Test Role"})
        on_disk = t.read_db()["records"][0]
        assert on_disk["status"] == "Review"
        assert on_disk["cv_folder"] == "outputs/TestCo - Test Role"


def test_patch_entry_rejects_invalid_status():
    with TempTracker(records=[_seed_record()]) as t:
        try:
            tc.patch_entry(1, {"status": "Ghosted"})
        except tc.TrackerError as error:
            assert error.status_code == 400
            assert "Ghosted" in error.message
        else:
            raise AssertionError("expected TrackerError for a status outside the enum")
        # The rejected write must leave the record untouched.
        assert t.read_db()["records"][0]["status"] == "Pipeline"


def test_patch_entry_rejects_unknown_entry():
    with TempTracker(records=[_seed_record()]):
        try:
            tc.patch_entry(999, {"status": "Submitted"})
        except tc.TrackerError as error:
            assert error.status_code == 404
            assert "999" in error.message
        else:
            raise AssertionError("expected TrackerError for an unknown entry number")


# --------------------------------------------------------- enrich_entry ----

def test_enrich_entry_stores_jd_and_contact():
    with TempTracker(records=[_seed_record()]) as t:
        jd_source = t.root / "jd_input.md"
        jd_source.write_text("# Senior Role\nApply by Friday", encoding="utf-8")

        record = tc.enrich_entry(
            1,
            jd_src=str(jd_source),
            contact_name="A. Recruiter",
            contact_title="Talent Partner",
            contact_email="careers@example.test",
            contact_source="job_description",
        )

        stored = config.JDS_DIR / "1.md"
        assert stored.exists()
        assert stored.read_text(encoding="utf-8") == "# Senior Role\nApply by Friday"
        assert record["jd_file"] == "data/jds/1.md"
        assert record["jd_status"] == "ok"
        assert record["jd_fetched_at"] is not None
        assert record["contact_email"] == "careers@example.test"
        assert any(h["event"] == "enriched" for h in record["history"])
        # Enrichment is metadata capture, so progress date stays where it was.
        assert record["last_updated"] == "2000-01-01"


def test_enrich_entry_rejects_invalid_jd_status():
    with TempTracker(records=[_seed_record()]):
        try:
            tc.enrich_entry(1, jd_status="bogus")
        except tc.TrackerError as error:
            assert error.status_code == 400
        else:
            raise AssertionError("expected TrackerError for an invalid jd_status")


def test_enrich_entry_rejects_missing_jd_file():
    with TempTracker(records=[_seed_record()]) as t:
        try:
            tc.enrich_entry(1, jd_src=str(t.root / "does_not_exist.md"))
        except tc.TrackerError as error:
            assert error.status_code == 400
            assert "does_not_exist.md" in error.message
        else:
            raise AssertionError("expected TrackerError for a missing jd_src file")


# --------------------------------------------------------- first run ----

def test_first_run_creates_tracker_from_seed():
    with TempTracker() as t:
        config.TRACKER_PATH.unlink()
        config.TRACKER_SEED_PATH.write_text(
            json.dumps({"records": [], "next_entry_number": 1}), encoding="utf-8"
        )
        db = tc.load()
        assert db["records"] == []
        assert config.TRACKER_PATH.exists()
        assert t.read_db()["next_entry_number"] == 1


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

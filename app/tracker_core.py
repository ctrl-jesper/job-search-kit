"""Shared logic for the job tracker JSON database.

Imported by the HTTP server and by track_job_cli.py so behaviour is identical
whichever entry point you use. The JSON file at config.TRACKER_PATH is the only
store; there is no markdown mirror.

Every path comes from app/config.py and is read at call time (never copied into
a module-level constant), so tests can point the whole module at a temp
directory by monkeypatching config.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

if __package__ in (None, ""):
    # Lets `python app/tracker_core.py` and `python app/track_job_cli.py` work
    # from the repo root, not only `import app.tracker_core`.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config

# The status model lives in config so the dashboard and the CLI cannot drift.
STATUS_ENUM = config.STATUS_ENUM

# Rank is a manual priority ordering, and only meaningful while a role is still
# something you might work on. Everything else shows no rank.
RANKABLE_STATUSES = {"Pipeline", "Review", "Reviewed"}

# Written on every record so downstream filters have a value to group by. A
# scanner may supply its own list; otherwise the record is simply "Other".
DEFAULT_INDUSTRIES = ["Other"]

VALID_JD_STATUS = {"ok", "partial", "failed"}

# One lock for the tracker file, one for the dismissed archive. They are
# separate files, so a dismiss never has to wait for a tracker write.
_TRACKER_LOCK = threading.Lock()
_DISMISSED_LOCK = threading.Lock()


class TrackerError(Exception):
    """A known, reportable tracker failure. Carries an HTTP-friendly status code."""

    def __init__(self, message: str, status_code: int = 400, extra: dict | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.extra = extra or {}


# ------------------------------------------------------------------ time ----

def now_iso() -> str:
    """UTC timestamp for history events."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_local() -> str:
    """Local calendar date for the human-facing `last_updated` field."""
    return datetime.now().strftime("%Y-%m-%d")


# ------------------------------------------------------------ read/write ----

def load() -> dict:
    """Read the tracker database, creating it from the seed on first run."""
    config.ensure_runtime_dirs()
    path = config.TRACKER_PATH
    if not path.exists():
        raise TrackerError(
            f"Tracker database not found at {path} and no seed file at "
            f"{config.TRACKER_SEED_PATH} to create it from.",
            status_code=500,
        )
    with path.open("r", encoding="utf-8") as f:
        db = json.load(f)
    db.setdefault("records", [])
    return db


def save(db: dict) -> None:
    """Write the tracker database atomically so a crash cannot truncate it."""
    db.setdefault("meta", {})["updated_at"] = now_iso()
    path = config.TRACKER_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def load_scan() -> dict:
    """Read the most recent scanner output."""
    path = config.SCAN_PATH
    if not path.exists():
        raise TrackerError(
            f"No scan results at {path}. Run a job scan first.", status_code=500
        )
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _next_entry_number(db: dict) -> int:
    """The number the next record should get.

    Falls back to one past the highest existing entry_number so a hand-edited
    tracker file without the counter still allocates a free number.
    """
    counter = db.get("next_entry_number")
    if isinstance(counter, int) and counter > 0:
        return counter
    existing = [
        r.get("entry_number") for r in db.get("records", [])
        if isinstance(r.get("entry_number"), int)
    ]
    return max(existing) + 1 if existing else 1


def _repo_relative(path: Path) -> str:
    """Store paths relative to the repo root so the tracker file stays portable.

    Falls back to the absolute path if the file sits outside the repo, which
    happens when a test or a custom data directory is in use.
    """
    try:
        return str(path.relative_to(config.ROOT))
    except ValueError:
        return str(path)


# --------------------------------------------------------------- lookups ----

_JOB_ID_PATTERNS = [
    re.compile(r"gh_jid=(\d+)"),                              # Greenhouse
    re.compile(r"/jobs/(\d+)"),                               # Greenhouse path form
    re.compile(r"/job/(\d+)"),                                # common numeric path form
    re.compile(r"/positions?/(\d+)"),                         # generic numeric ID
    re.compile(                                               # Lever / Ashby UUID
        r"/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
        re.IGNORECASE,
    ),
    re.compile(r"jobId=([\w-]+)"),                            # query-string form
]


def _job_id_tokens(url: str) -> list[str]:
    """Extract candidate job-ID tokens from a URL, for matching the same advert
    posted under slightly different URLs (tracking parameters, locale prefixes)."""
    if not url:
        return []
    tokens = []
    for pattern in _JOB_ID_PATTERNS:
        match = pattern.search(url)
        if match:
            tokens.append(match.group(1).lower())
    return tokens


def find_by_scan_url(db: dict, url: str) -> dict | None:
    """Find a tracker record by exact URL, then by shared job-ID token."""
    if not url:
        return None
    for record in db["records"]:
        if record.get("apply_url") == url:
            return record
    tokens = _job_id_tokens(url)
    if not tokens:
        return None
    for record in db["records"]:
        record_tokens = _job_id_tokens(record.get("apply_url") or "")
        if record_tokens and any(t in record_tokens for t in tokens):
            return record
    return None


def find_scan_job_by_url(scan: dict, url: str) -> dict | None:
    """Find a scan result by exact URL, then by shared job-ID token."""
    if not url:
        return None
    for job in scan.get("jobs", []):
        if job.get("url") == url:
            return job
    tokens = _job_id_tokens(url)
    if not tokens:
        return None
    for job in scan.get("jobs", []):
        job_tokens = _job_id_tokens(job.get("url") or "")
        if job_tokens and any(t in job_tokens for t in tokens):
            return job
    return None


def find_by_entry(db: dict, entry_number: int) -> dict | None:
    for record in db["records"]:
        if record.get("entry_number") == entry_number:
            return record
    return None


# ----------------------------------------------------------- apply label ----

_HOST_LABELS: list[tuple[str, str]] = [
    ("linkedin.com", "LinkedIn"),
    ("greenhouse.io", "Greenhouse"),
    ("job-boards.greenhouse.io", "Greenhouse"),
    ("boards.greenhouse.io", "Greenhouse"),
    ("jobs.lever.co", "Lever"),
    ("lever.co", "Lever"),
    ("ashbyhq.com", "Ashby"),
    ("jobs.ashbyhq.com", "Ashby"),
    ("myworkdayjobs.com", "Workday"),
    ("workday.com", "Workday"),
    ("oraclecloud.com", "Oracle"),
    ("taleo.net", "Taleo"),
    ("teamtailor.com", "Teamtailor"),
    ("personio.de", "Personio"),
    ("smartrecruiters.com", "SmartRecruiters"),
    ("successfactors.com", "SuccessFactors"),
    ("easycruit.com", "EasyCruit"),
]


def derive_apply_label(url: str | None, company: str | None = None) -> str:
    """Short human label for the apply link, e.g. LinkedIn, Greenhouse, Acme Careers."""
    if not url:
        return f"{company} Careers" if company else "Apply"
    host = (urlparse(url).hostname or "").lower()
    for needle, label in _HOST_LABELS:
        if needle in host:
            return label
    if company:
        return f"{company} Careers"
    return host or "Apply"


# --------------------------------------------------------- record create ----

def _new_record(
    entry_number: int,
    role: str,
    company: str | None,
    apply_url: str | None,
    tier: str | None,
    deadline: str | None,
    note: str | None,
    scan_id: str | None,
    industries: list[str] | None,
    first_event: dict,
) -> dict:
    """Build a tracker record with every field the dashboard expects present."""
    created_at = now_iso()
    return {
        "entry_number": entry_number,
        "status": "Pipeline",
        "role": role,
        "company": company,
        "tier": tier,
        "deadline": deadline,
        "last_updated": today_local(),
        "gpt": None,
        "score": None,
        "rank": None,
        "cv_folder": None,
        "cv_docx": None,
        "cv_pdf": None,
        "cl_docx": None,
        "cl_pdf": None,
        "apply_label": derive_apply_label(apply_url, company),
        "apply_url": apply_url,
        "next_step": None,
        "note": note,
        "scan_id": scan_id,
        "added_at": created_at,
        "stage_entered_at": created_at,
        "jd_file": None,
        "jd_fetched_at": None,
        "jd_status": None,
        "contact_name": None,
        "contact_title": None,
        "contact_email": None,
        "contact_phone": None,
        "contact_source": None,
        "industries": industries or list(DEFAULT_INDUSTRIES),
        "history": [first_event],
    }


def add_scan_job(db: dict, scan_job: dict) -> dict:
    """Append a record built from a scan result. Mutates db, returns the record.

    The caller checks for duplicates first.
    """
    entry_number = _next_entry_number(db)
    deadline = scan_job.get("deadline")
    if deadline in (None, "", "Rolling"):
        deadline = None

    record = _new_record(
        entry_number=entry_number,
        role=scan_job.get("title", ""),
        company=scan_job.get("company"),
        apply_url=scan_job.get("url"),
        tier=None,
        deadline=deadline,
        note=None,
        scan_id=scan_job.get("id"),
        industries=scan_job.get("industries"),
        first_event={
            "at": now_iso(),
            "event": "added_from_scan",
            "scan_id": scan_job.get("id"),
            "source": scan_job.get("source"),
        },
    )
    db["records"].append(record)
    db["next_entry_number"] = entry_number + 1
    return record


def add_manual_job(
    db: dict,
    role: str,
    company: str | None,
    url: str,
    tier: str | None = None,
    deadline: str | None = None,
    location: str | None = None,
    note: str | None = None,
) -> dict:
    """Append a record built from hand-entered fields. Mutates db, returns the record."""
    entry_number = _next_entry_number(db)
    record = _new_record(
        entry_number=entry_number,
        role=role,
        company=company,
        apply_url=url,
        tier=tier,
        deadline=deadline,
        note=note,
        scan_id=None,
        industries=None,
        first_event={
            "at": now_iso(),
            "event": "added_manually",
            "location": location,
        },
    )
    db["records"].append(record)
    db["next_entry_number"] = entry_number + 1
    return record


def _duplicate_error(existing: dict) -> TrackerError:
    return TrackerError(
        "duplicate",
        status_code=409,
        extra={
            "entry_number": existing["entry_number"],
            "status": existing["status"],
            "role": existing.get("role"),
            "company": existing.get("company"),
        },
    )


def _added_response(record: dict) -> dict:
    return {
        "ok": True,
        "entry_number": record["entry_number"],
        "apply_label": record["apply_label"],
        "role": record["role"],
        "company": record["company"],
        "status": record["status"],
    }


def track_manual_job(
    role: str,
    company: str | None,
    url: str,
    tier: str | None = None,
    deadline: str | None = None,
    location: str | None = None,
    note: str | None = None,
) -> dict:
    """Add a hand-entered job end to end, under the tracker lock."""
    if not url:
        raise TrackerError("url required for manual add", status_code=400)
    if not role:
        raise TrackerError("role required for manual add", status_code=400)
    with _TRACKER_LOCK:
        db = load()
        duplicate = find_by_scan_url(db, url)
        if duplicate is not None:
            raise _duplicate_error(duplicate)
        record = add_manual_job(
            db, role=role, company=company, url=url,
            tier=tier, deadline=deadline, location=location, note=note,
        )
        ensure_contiguous_ranks(db)
        save(db)
        return _added_response(record)


def track_by_url(url: str) -> dict:
    """Resolve a URL against the latest scan and track it, or report a miss."""
    if not url:
        raise TrackerError("url required", status_code=400)
    scan = load_scan()
    match = find_scan_job_by_url(scan, url)
    if match is None:
        raise TrackerError("url_not_in_scan", status_code=404, extra={"url": url})
    return track_scan_job(match["id"])


def track_scan_job(scan_id: str) -> dict:
    """Add a scan result to the tracker end to end, under the tracker lock."""
    if not scan_id:
        raise TrackerError("scan_id required", status_code=400)
    with _TRACKER_LOCK:
        scan = load_scan()
        scan_job = next(
            (j for j in scan.get("jobs", []) if j.get("id") == scan_id), None
        )
        if scan_job is None:
            raise TrackerError(
                f"scan_id '{scan_id}' not found in {config.SCAN_PATH}",
                status_code=404,
            )
        db = load()
        duplicate = find_by_scan_url(db, scan_job.get("url"))
        if duplicate is not None:
            raise _duplicate_error(duplicate)
        record = add_scan_job(db, scan_job)
        ensure_contiguous_ranks(db)
        save(db)
        return _added_response(record)


# --------------------------------------------------------- record update ----

# Fields the dashboard and the application workflow may set directly. Anything
# not listed here is either derived or set through a dedicated function.
PATCHABLE_FIELDS = (
    "note", "tier", "next_step", "score", "deadline",
    "cv_docx", "cv_pdf", "cl_docx", "cl_pdf", "cv_folder",
    "apply_label", "apply_url", "gpt", "industries", "todo",
)


def patch_entry(entry_number: int, payload: dict) -> dict:
    """Update one or more mutable fields on a record. Returns the updated record.

    This is the canonical mutation: a status change here is what writes the
    `status_changed` history event the analytics read.
    """
    with _TRACKER_LOCK:
        db = load()
        record = find_by_entry(db, entry_number)
        if record is None:
            raise TrackerError(f"Entry #{entry_number} not found.", status_code=404)

        changed = False
        status_changed = False

        if "status" in payload:
            new_status = payload["status"]
            if new_status not in STATUS_ENUM:
                raise TrackerError(
                    f"Invalid status '{new_status}' for entry #{entry_number}. "
                    f"Must be one of {STATUS_ENUM}.",
                    status_code=400,
                )
            if new_status != record.get("status"):
                record.setdefault("history", []).append({
                    "at": now_iso(),
                    "event": "status_changed",
                    "from": record.get("status"),
                    "to": new_status,
                })
                record["status"] = new_status
                record["stage_entered_at"] = now_iso()
                changed = True
                status_changed = True

        for field in PATCHABLE_FIELDS:
            if field in payload:
                new_value = payload[field]
                if new_value == "":
                    new_value = None
                if record.get(field) != new_value:
                    record[field] = new_value
                    changed = True

        if status_changed:
            # Rank only applies to Pipeline/Review/Reviewed, so a record leaving
            # those stages drops to no rank and the rest re-compact.
            ensure_contiguous_ranks(db)

        if changed:
            record["last_updated"] = payload.get("last_updated") or today_local()
            save(db)
        return record


def enrich_entry(
    entry_number: int,
    jd_src: str | None = None,
    jd_status: str | None = None,
    contact_name: str | None = None,
    contact_title: str | None = None,
    contact_email: str | None = None,
    contact_phone: str | None = None,
    contact_source: str | None = None,
) -> dict:
    """Attach job-description text and contact details to an existing record.

    `jd_src` is a path to a temp file holding the JD text; it is copied to
    <jds dir>/<entry>.md and recorded in jd_file, jd_fetched_at, and jd_status.
    """
    if jd_status is not None and jd_status not in VALID_JD_STATUS:
        raise TrackerError(
            f"Invalid jd_status '{jd_status}' for entry #{entry_number}. "
            f"Must be one of {sorted(VALID_JD_STATUS)}.",
            status_code=400,
        )
    with _TRACKER_LOCK:
        db = load()
        record = find_by_entry(db, entry_number)
        if record is None:
            raise TrackerError(f"Entry #{entry_number} not found.", status_code=404)

        changed = False

        if jd_src:
            source_file = Path(jd_src)
            if not source_file.exists():
                raise TrackerError(
                    f"jd_src file not found: {jd_src}", status_code=400
                )
            text = source_file.read_text(encoding="utf-8")
            config.JDS_DIR.mkdir(parents=True, exist_ok=True)
            destination = config.JDS_DIR / f"{entry_number}.md"
            destination.write_text(text, encoding="utf-8")
            record["jd_file"] = _repo_relative(destination)
            record["jd_fetched_at"] = now_iso()
            record["jd_status"] = jd_status or "ok"
            changed = True
        elif jd_status is not None:
            record["jd_status"] = jd_status
            changed = True

        for field, value in (
            ("contact_name", contact_name),
            ("contact_title", contact_title),
            ("contact_email", contact_email),
            ("contact_phone", contact_phone),
            ("contact_source", contact_source),
        ):
            if value is not None:
                cleaned = value or None
                if record.get(field) != cleaned:
                    record[field] = cleaned
                    changed = True

        if changed:
            # Enrichment is background metadata capture, not progress, so it
            # deliberately leaves last_updated alone.
            record.setdefault("history", []).append({
                "at": now_iso(),
                "event": "enriched",
                "jd_status": record.get("jd_status"),
                "contact_source": record.get("contact_source"),
            })
            save(db)
        return record


# ------------------------------------------------------ dismissed archive ----

def _load_dismissed() -> dict:
    path = config.DISMISSED_PATH
    if not path.exists():
        return {"dismissed": []}
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("dismissed", [])
    return data


def _save_dismissed(data: dict) -> None:
    path = config.DISMISSED_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def load_dismissed_payload() -> dict:
    """The full dismissed archive, for serving over the API."""
    with _DISMISSED_LOCK:
        return _load_dismissed()


def dismissed_url_set() -> set[str]:
    """URLs already dismissed, so the scanner can filter them out."""
    data = _load_dismissed()
    return {e.get("url") for e in data.get("dismissed", []) if e.get("url")}


def dismiss_job(scan_id: str) -> dict:
    """Move a scan result into the dismissed archive."""
    if not scan_id:
        raise TrackerError("scan_id required", status_code=400)

    scan = load_scan()
    job = next((j for j in scan.get("jobs", []) if j.get("id") == scan_id), None)
    if job is None:
        raise TrackerError(
            f"scan_id '{scan_id}' not found in {config.SCAN_PATH}", status_code=404
        )

    # If it is already tracked the user has chosen to pursue it; do not shadow
    # that decision with a dismissal.
    existing = find_by_scan_url(load(), job.get("url"))
    if existing is not None:
        raise TrackerError(
            "already_tracked",
            status_code=409,
            extra={
                "entry_number": existing["entry_number"],
                "status": existing["status"],
                "role": existing.get("role"),
                "company": existing.get("company"),
            },
        )

    with _DISMISSED_LOCK:
        data = _load_dismissed()
        for entry in data["dismissed"]:
            if entry.get("url") == job.get("url"):
                return {"ok": True, "already_dismissed": True, "entry": entry}
        record = dict(job)
        record["dismissed_at"] = now_iso()
        data["dismissed"].append(record)
        _save_dismissed(data)
        return {"ok": True, "entry": record, "total_dismissed": len(data["dismissed"])}


def undismiss_job(url: str) -> dict:
    """Remove a URL from the dismissed archive so it shows up in scans again."""
    if not url:
        raise TrackerError("url required", status_code=400)
    with _DISMISSED_LOCK:
        data = _load_dismissed()
        before = len(data["dismissed"])
        data["dismissed"] = [e for e in data["dismissed"] if e.get("url") != url]
        after = len(data["dismissed"])
        if before == after:
            raise TrackerError(
                f"URL not in the dismissed list: {url}",
                status_code=404,
                extra={"url": url},
            )
        _save_dismissed(data)
        return {"ok": True, "removed": True, "total_dismissed": after}


# --------------------------------------------------- rank (manual order) ----

def ensure_contiguous_ranks(db: dict) -> bool:
    """Give every rankable record a unique rank 1..N and clear the rest.

    Order is existing rank ascending (unranked last), then entry_number.
    Returns True if anything changed, so the caller knows to save.
    """
    records = db.get("records", [])
    unranked_sort_key = float("inf")
    rankable = [r for r in records if r.get("status") in RANKABLE_STATUSES]
    non_rankable = [r for r in records if r.get("status") not in RANKABLE_STATUSES]

    changed = False
    ordered = sorted(
        rankable,
        key=lambda r: (
            r["rank"] if isinstance(r.get("rank"), int) else unranked_sort_key,
            r.get("entry_number", 0),
        ),
    )
    for position, record in enumerate(ordered, start=1):
        if record.get("rank") != position:
            record["rank"] = position
            changed = True
    for record in non_rankable:
        if record.get("rank") is not None:
            record["rank"] = None
            changed = True
    return changed


def swap_ranks(entry_a: int, entry_b: int) -> dict:
    """Swap the rank of two records. Normalises first so a swap is well defined."""
    with _TRACKER_LOCK:
        db = load()
        record_a = find_by_entry(db, entry_a)
        record_b = find_by_entry(db, entry_b)
        if record_a is None:
            raise TrackerError(f"Entry #{entry_a} not found.", status_code=404)
        if record_b is None:
            raise TrackerError(f"Entry #{entry_b} not found.", status_code=404)
        if entry_a == entry_b:
            raise TrackerError(
                f"Cannot swap entry #{entry_a} with itself.", status_code=400
            )
        if (record_a.get("status") not in RANKABLE_STATUSES
                or record_b.get("status") not in RANKABLE_STATUSES):
            raise TrackerError(
                f"Both entries must be in {sorted(RANKABLE_STATUSES)} to be ranked; "
                f"#{entry_a} is {record_a.get('status')} and "
                f"#{entry_b} is {record_b.get('status')}.",
                status_code=400,
            )
        ensure_contiguous_ranks(db)
        record_a["rank"], record_b["rank"] = record_b["rank"], record_a["rank"]
        at = now_iso()
        record_a.setdefault("history", []).append(
            {"at": at, "event": "rank_swapped", "with": entry_b, "new_rank": record_a["rank"]}
        )
        record_b.setdefault("history", []).append(
            {"at": at, "event": "rank_swapped", "with": entry_a, "new_rank": record_b["rank"]}
        )
        save(db)
        return {
            "ok": True,
            "a": {"entry_number": entry_a, "rank": record_a["rank"]},
            "b": {"entry_number": entry_b, "rank": record_b["rank"]},
        }


def set_rank(entry_number: int, target_rank: int) -> dict:
    """Move a rankable record to an explicit position and renumber the rest."""
    with _TRACKER_LOCK:
        db = load()
        record = find_by_entry(db, entry_number)
        if record is None:
            raise TrackerError(f"Entry #{entry_number} not found.", status_code=404)
        if record.get("status") not in RANKABLE_STATUSES:
            raise TrackerError(
                f"Only {sorted(RANKABLE_STATUSES)} entries can be ranked; "
                f"#{entry_number} is {record.get('status')}.",
                status_code=400,
            )
        if not isinstance(target_rank, int) or target_rank < 1:
            raise TrackerError(
                f"rank must be a positive integer, got {target_rank!r}.",
                status_code=400,
            )

        ensure_contiguous_ranks(db)
        rankable = sorted(
            [r for r in db["records"] if r.get("status") in RANKABLE_STATUSES],
            key=lambda r: r["rank"],
        )
        target = min(target_rank, len(rankable))
        rankable = [r for r in rankable if r["entry_number"] != entry_number]
        rankable.insert(target - 1, record)
        for position, ranked in enumerate(rankable, start=1):
            ranked["rank"] = position
        record.setdefault("history", []).append(
            {"at": now_iso(), "event": "rank_set", "new_rank": record["rank"]}
        )
        save(db)
        return {
            "ok": True,
            "entry_number": entry_number,
            "rank": record["rank"],
            "count": len(rankable),
        }


def normalize_ranks() -> dict:
    """Re-compact ranks across the whole tracker and persist."""
    with _TRACKER_LOCK:
        db = load()
        changed = ensure_contiguous_ranks(db)
        if changed:
            save(db)
        return {"ok": True, "records": len(db.get("records", [])), "changed": changed}

"""Time-in-stage analytics computed from the tracker's history arrays.

Each record's timeline is derived from its `history`:
  - The first event (added_from_scan / added_manually) starts the record in
    Pipeline.
  - Each `status_changed` event adds a transition.
  - For each stage we keep the FIRST time the record entered it, so moving a
    record backwards does not reset the clock.

Run directly to print the full statistics as JSON:
    python app/tracker_stats.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    # Lets this file run as `python app/tracker_stats.py` from the repo root.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import tracker_core as tc

STAGE_ORDER = ["Pipeline", "Review", "Reviewed", "Submitted", "Interview"]
TERMINAL_STAGES = ["Closed", "Lost"]

# The intended forward path. Durations are measured between these pairs only.
HAPPY_PATH_TRANSITIONS = [
    ("Pipeline", "Review"),
    ("Review", "Reviewed"),
    ("Reviewed", "Submitted"),
    ("Submitted", "Interview"),
]

# How long a record may sit in a stage before it is flagged as stalled.
AGING_THRESHOLDS_DAYS = {
    "Pipeline": 14,
    "Review": 3,
    "Reviewed": 2,
    "Submitted": 21,
    "Interview": 14,
}

SECONDS_PER_DAY = 86400


def parse_iso(timestamp: str | None) -> datetime | None:
    """Parse a tracker timestamp, returning None rather than raising on junk."""
    if not timestamp:
        return None
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def days_between(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds() / SECONDS_PER_DAY


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolated percentile. Returns 0.0 for an empty list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * (pct / 100.0)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def build_timeline(record: dict) -> list[tuple[datetime, str]]:
    """Ordered (timestamp, status) pairs for one record."""
    history = record.get("history") or []
    if not history:
        at = parse_iso(record.get("stage_entered_at") or record.get("added_at"))
        return [(at, record.get("status"))] if at else []

    first_at = parse_iso(history[0].get("at"))
    if first_at is None:
        return []

    # Every record starts in Pipeline when it is added.
    timeline: list[tuple[datetime, str]] = [(first_at, "Pipeline")]

    for event in history:
        if event.get("event") == "status_changed":
            at = parse_iso(event.get("at"))
            to_status = event.get("to")
            if at and to_status:
                timeline.append((at, to_status))
    return timeline


def first_entered_per_stage(
    timeline: list[tuple[datetime, str]],
) -> dict[str, datetime]:
    seen: dict[str, datetime] = {}
    for at, status in timeline:
        if status and status not in seen:
            seen[status] = at
    return seen


def compute_stage_durations(records: list[dict]) -> dict:
    """Median and quartile days taken for each forward transition."""
    out: dict[str, dict] = {}
    for source, destination in HAPPY_PATH_TRANSITIONS:
        durations: list[float] = []
        for record in records:
            entered = first_entered_per_stage(build_timeline(record))
            if (source in entered and destination in entered
                    and entered[destination] >= entered[source]):
                durations.append(days_between(entered[source], entered[destination]))
        key = f"{source}→{destination}"
        if durations:
            out[key] = {
                "median": round(percentile(durations, 50), 2),
                "p25": round(percentile(durations, 25), 2),
                "p75": round(percentile(durations, 75), 2),
                "min": round(min(durations), 2),
                "max": round(max(durations), 2),
                "n": len(durations),
            }
        else:
            out[key] = {
                "median": None, "p25": None, "p75": None,
                "min": None, "max": None, "n": 0,
            }
    return out


def compute_funnel(records: list[dict]) -> dict:
    """How many records sit in each stage now, and how many ever reached it."""
    current = {stage: 0 for stage in STAGE_ORDER + TERMINAL_STAGES}
    ever = {stage: 0 for stage in STAGE_ORDER + TERMINAL_STAGES}
    for record in records:
        status = record.get("status")
        if status in current:
            current[status] += 1
        for stage in first_entered_per_stage(build_timeline(record)):
            if stage in ever:
                ever[stage] += 1
    return {"current": current, "ever_reached": ever, "total": len(records)}


def compute_outcomes(records: list[dict]) -> dict:
    """Submission and interview conversion rates."""
    total = len(records)
    if total == 0:
        return {"total": 0}
    by_status: dict[str, int] = {}
    ever_submitted = 0
    ever_interview = 0
    lost_after_submission = 0
    closed_before_submission = 0
    closed_after_submission = 0
    for record in records:
        status = record.get("status")
        by_status[status] = by_status.get(status, 0) + 1
        entered = first_entered_per_stage(build_timeline(record))
        if "Submitted" in entered:
            ever_submitted += 1
            if status == "Lost":
                lost_after_submission += 1
            if status == "Closed":
                closed_after_submission += 1
        if "Interview" in entered:
            ever_interview += 1
        if status == "Closed" and "Submitted" not in entered:
            closed_before_submission += 1
    return {
        "total": total,
        "by_status": by_status,
        "ever_submitted": ever_submitted,
        "ever_interview": ever_interview,
        "lost_after_submission": lost_after_submission,
        "closed_after_submission": closed_after_submission,
        "closed_before_submission": closed_before_submission,
        "submission_rate": round(ever_submitted / total, 3),
        "interview_rate_of_submitted": (
            round(ever_interview / ever_submitted, 3) if ever_submitted else 0.0
        ),
    }


def compute_aging(records: list[dict], now: datetime | None = None) -> list[dict]:
    """Records sorted so the most overdue in their current stage come first."""
    now = now or datetime.now(timezone.utc)
    alerts: list[dict] = []
    for record in records:
        status = record.get("status")
        if status not in AGING_THRESHOLDS_DAYS:
            continue
        entered = parse_iso(record.get("stage_entered_at"))
        if entered is None:
            continue
        days_in_stage = days_between(entered, now)
        threshold = AGING_THRESHOLDS_DAYS[status]
        alerts.append({
            "entry_number": record["entry_number"],
            "role": record.get("role"),
            "company": record.get("company"),
            "tier": record.get("tier"),
            "status": status,
            "days_in_stage": round(days_in_stage, 1),
            "threshold": threshold,
            "over_threshold": days_in_stage > threshold,
            "stage_entered_at": record.get("stage_entered_at"),
            "apply_url": record.get("apply_url"),
        })
    alerts.sort(key=lambda a: (-int(a["over_threshold"]), -a["days_in_stage"]))
    return alerts


def compute_per_record_durations(records: list[dict]) -> list[dict]:
    """When each record first reached each stage it has visited."""
    rows = []
    for record in records:
        entered = first_entered_per_stage(build_timeline(record))
        rows.append({
            "entry_number": record["entry_number"],
            "role": record.get("role"),
            "company": record.get("company"),
            "current_status": record.get("status"),
            "first_entered": {
                stage: at.isoformat().replace("+00:00", "Z")
                for stage, at in entered.items()
            },
        })
    return rows


def compute_stats(db: dict) -> dict:
    records = db.get("records", [])
    now = datetime.now(timezone.utc)
    return {
        "generated_at": now.isoformat().replace("+00:00", "Z"),
        "funnel": compute_funnel(records),
        "stage_durations_days": compute_stage_durations(records),
        "outcomes": compute_outcomes(records),
        "aging": compute_aging(records, now=now),
        "aging_thresholds_days": AGING_THRESHOLDS_DAYS,
        "stage_order": STAGE_ORDER,
        "terminal_stages": TERMINAL_STAGES,
        "happy_path": [f"{s}→{d}" for s, d in HAPPY_PATH_TRANSITIONS],
    }


def main() -> int:
    print(json.dumps(compute_stats(tc.load()), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Shared configuration contract for the job-search-kit.

Every module resolves paths and settings through this file only.
Nothing else in the codebase may hardcode a path, port, or personal detail.

User-editable configuration lives in config/ as three files the installer
creates from their .example counterparts:
  config/profile.md    — who the user is (name, contact block, language)
  config/sources.yaml  — employers, ATS boards, and aggregators to scan
  config/keywords.yaml — scoring terms for the scanner

Runtime data lives in data/ (gitignored, created on first run).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

# ---------------------------------------------------------------- paths ----
ROOT = Path(__file__).resolve().parent.parent

CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
OUTPUTS_DIR = ROOT / "outputs"
TEMPLATES_DIR = ROOT / "templates"
CV_INPUT_DIR = ROOT / "my-cvs"

TRACKER_PATH = DATA_DIR / "tracker.json"
TRACKER_SEED_PATH = DATA_DIR / "tracker.seed.json"
SCAN_PATH = DATA_DIR / "latest_scan.json"
DISMISSED_PATH = DATA_DIR / "dismissed.json"
HISTORY_DIR = DATA_DIR / "history"
JDS_DIR = DATA_DIR / "jds"
DASHBOARD_PATH = ROOT / "dashboard.html"

PROFILE_PATH = CONFIG_DIR / "profile.md"
SOURCES_PATH = CONFIG_DIR / "sources.yaml"
KEYWORDS_PATH = CONFIG_DIR / "keywords.yaml"

# --------------------------------------------------------------- server ----
HOST = os.environ.get("JOBKIT_HOST", "127.0.0.1")
PORT = int(os.environ.get("JOBKIT_PORT", "8765"))
API_BASE = f"http://{HOST}:{PORT}"

# The agent CLI launched by dashboard buttons. Codex by default.
AGENT_CLI = os.environ.get("JOBKIT_AGENT_CLI", "codex")

# -------------------------------------------------------------- tracker ----
# Single source of truth for the status model. tracker_core imports this.
STATUS_ENUM = [
    "Pipeline", "Review", "Reviewed", "Submitted",
    "Interview", "Offer", "Closed", "Lost",
]

# -------------------------------------------------------------- helpers ----

def ensure_runtime_dirs() -> None:
    """Create the gitignored runtime directories on first run."""
    for d in (DATA_DIR, HISTORY_DIR, JDS_DIR, OUTPUTS_DIR, CV_INPUT_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if not TRACKER_PATH.exists() and TRACKER_SEED_PATH.exists():
        TRACKER_PATH.write_text(TRACKER_SEED_PATH.read_text())


def load_yaml(path: Path) -> dict:
    """Load a YAML config file; return {} if missing so callers degrade gracefully."""
    if not path.exists():
        return {}
    import yaml  # PyYAML, in requirements.txt
    with open(path) as f:
        return yaml.safe_load(f) or {}


def load_profile() -> dict:
    """Parse config/profile.md into a dict.

    The profile is markdown with simple `Key: value` lines (see
    config/profile.example.md). Returns {} if the file does not exist yet,
    so the dashboard can show a friendly "finish setup" hint instead of
    crashing.
    """
    profile: dict[str, str] = {}
    if not PROFILE_PATH.exists():
        return profile
    for line in PROFILE_PATH.read_text().splitlines():
        line = line.strip()
        if ":" in line and not line.startswith("#"):
            key, _, value = line.partition(":")
            key = key.strip().lower().replace(" ", "_")
            if key and value.strip():
                profile[key] = value.strip()
    return profile


def load_tracker() -> dict:
    """Read the tracker DB. Returns the empty schema if not initialised."""
    if not TRACKER_PATH.exists():
        return {"records": []}
    with open(TRACKER_PATH) as f:
        return json.load(f)

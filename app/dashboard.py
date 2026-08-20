"""
Generate dashboard.html - a self-contained, four-tab job-search dashboard.

All filesystem paths, the local-server API base, and the board title come
from app/config.py; nothing here is hardcoded.

The HTML embeds three JSON seeds so the file is useful standalone (opened
straight from the filesystem, no server required):
  - SCAN_DATA      - the latest job scan (config.SCAN_PATH)
  - TRACKER_SEED   - tracked applications, for viewing offline (config.TRACKER_PATH)
  - DISMISSED_SEED - disregarded jobs, for viewing offline (config.DISMISSED_PATH)

When the page is served by the local server (config.API_BASE), the
JavaScript detects that (by comparing location.origin to the injected
API_BASE) and switches into an editable, live-refreshing mode that talks to
/api/* endpoints. The Stats tab's funnel/duration/aging analytics are
computed server-side and remain available only in that mode, since that
computation is not part of this generator.

Usage:
    python3 app/dashboard.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from html import escape as escape_html

try:
    from . import config
except ImportError:  # running directly: `python3 app/dashboard.py`
    import config


def load_scan() -> dict:
    """Read the latest scan. Returns an empty, well-formed scan if none exists yet."""
    if not config.SCAN_PATH.exists():
        return {
            "scan_timestamp": None,
            "sources_attempted": 0,
            "sources_succeeded": 0,
            "total_jobs_seen": 0,
            "total_jobs_qualified": 0,
            "sources": [],
            "jobs": [],
        }
    with config.SCAN_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_dismissed() -> dict:
    """Read dismissed jobs. Returns the empty schema if the file doesn't exist yet."""
    if not config.DISMISSED_PATH.exists():
        return {"dismissed": []}
    try:
        with config.DISMISSED_PATH.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("dismissed"), list):
            return data
        return {"dismissed": []}
    except (json.JSONDecodeError, OSError):
        return {"dismissed": []}


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>__BOARD_TITLE__</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root {
    --bg: #f8f7f4;
    --surface: #ffffff;
    --border: #e4e2dd;
    --text: #1d1d1f;
    --muted: #6b6b6b;
    --accent: #2a6f97;
    --accent-hover: #1f567a;
    --accent-soft: #e6eef3;
    --new: #b45309;
    --new-bg: #fef3c7;
    --employer: #0f766e;
    --employer-bg: #ccfbf1;
    --aggregator: #475569;
    --aggregator-bg: #e2e8f0;
    --ind-technology: #115e59;
    --ind-technology-bg: #ccfbf1;
    --ind-banking: #92400e;
    --ind-banking-bg: #fef3c7;
    --ind-insurance: #9d174d;
    --ind-insurance-bg: #fce7f3;
    --ind-consulting: #5b21b6;
    --ind-consulting-bg: #ede9fe;
    --ind-payments: #1e3a8a;
    --ind-payments-bg: #dbeafe;
    --ind-other: #475569;
    --ind-other-bg: #e2e8f0;
    --ok: #15803d;
    --empty: #6b6b6b;
    --fail: #b91c1c;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    font-size: 14px;
    line-height: 1.5;
}
header {
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 24px 32px;
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 24px;
    flex-wrap: wrap;
}
header h1 {
    margin: 0 0 4px 0;
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.01em;
}
header .meta {
    color: var(--muted);
    font-size: 13px;
}
header .meta code {
    background: var(--bg);
    padding: 1px 6px;
    border-radius: 4px;
    font-size: 12px;
}
.refresh-btn {
    padding: 10px 18px;
    background: var(--accent);
    color: white;
    border: none;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 500;
    cursor: pointer;
    font-family: inherit;
    transition: background 0.12s ease;
}
.refresh-btn:hover { background: var(--accent-hover); }
.tabs {
    display: flex;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 0 32px;
    gap: 4px;
}
.tab {
    padding: 12px 20px;
    cursor: pointer;
    font-size: 13px;
    font-weight: 500;
    color: var(--muted);
    border-bottom: 2px solid transparent;
    margin-bottom: -1px;
    user-select: none;
}
.tab.active {
    color: var(--accent);
    border-bottom-color: var(--accent);
}
.tab:hover:not(.active) {
    color: var(--text);
}
.stats {
    display: flex;
    gap: 32px;
    padding: 16px 32px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    flex-wrap: wrap;
}
.stat {
    display: flex;
    flex-direction: column;
}
.stat .num {
    font-size: 22px;
    font-weight: 600;
    color: var(--text);
}
.stat .label {
    font-size: 12px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
}
.filters {
    padding: 16px 32px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    display: flex;
    flex-wrap: wrap;
    gap: 12px 16px;
    align-items: flex-start;
}
.filters .group {
    display: flex;
    gap: 6px;
    align-items: center;
    flex-wrap: wrap;
}
.filters .group-label {
    font-size: 11px;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin-right: 4px;
    font-weight: 600;
}
.chip {
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--text);
    border-radius: 999px;
    padding: 4px 12px;
    font-size: 12px;
    cursor: pointer;
    user-select: none;
    transition: all 0.12s ease;
}
.chip:hover {
    border-color: var(--accent);
}
.chip.active {
    background: var(--accent);
    border-color: var(--accent);
    color: white;
}
.search {
    margin-left: auto;
    flex: 1;
    min-width: 200px;
    max-width: 320px;
}
.search input {
    width: 100%;
    padding: 8px 12px;
    border: 1px solid var(--border);
    border-radius: 8px;
    font-size: 13px;
    font-family: inherit;
    background: var(--surface);
}
.search input:focus {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
    border-color: var(--accent);
}
main {
    padding: 24px 32px;
}
table {
    width: 100%;
    border-collapse: collapse;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
}
thead {
    background: #fafaf7;
    border-bottom: 1px solid var(--border);
}
th {
    text-align: left;
    padding: 12px 16px;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
    font-weight: 600;
    cursor: pointer;
    user-select: none;
    white-space: nowrap;
}
th[data-nosort] { cursor: default; }
th .sort-arrow {
    display: inline-block;
    width: 10px;
    color: var(--accent);
    margin-left: 4px;
}
td {
    padding: 14px 16px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
}
tbody tr:last-child td { border-bottom: none; }
tbody tr:hover { background: #fafaf7; }
.title-cell {
    font-weight: 500;
    color: var(--text);
}
.title-cell a {
    color: var(--text);
    text-decoration: none;
}
.title-cell a:hover {
    color: var(--accent);
    text-decoration: underline;
}
.company-cell {
    color: var(--muted);
    font-size: 13px;
}
.cell-sm {
    color: var(--text);
    font-size: 13px;
    white-space: nowrap;
}
.tag {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 11px;
    font-weight: 500;
    white-space: nowrap;
}
.tag.employer { color: var(--employer); background: var(--employer-bg); }
.tag.aggregator { color: var(--aggregator); background: var(--aggregator-bg); }
.tag.ind { font-size: 10px; padding: 1px 6px; margin-left: 4px; }
.tag.ind-Technology { color: var(--ind-technology); background: var(--ind-technology-bg); }
.tag.ind-Banking { color: var(--ind-banking); background: var(--ind-banking-bg); }
.tag.ind-Insurance { color: var(--ind-insurance); background: var(--ind-insurance-bg); }
.tag.ind-Consulting { color: var(--ind-consulting); background: var(--ind-consulting-bg); }
.tag.ind-PaymentsFintech { color: var(--ind-payments); background: var(--ind-payments-bg); }
.tag.ind-Other { color: var(--ind-other); background: var(--ind-other-bg); }
.tag.new {
    color: var(--new);
    background: var(--new-bg);
    margin-left: 8px;
}
.role-family {
    font-size: 12px;
    color: var(--muted);
}
.empty-state {
    text-align: center;
    padding: 60px 20px;
    color: var(--muted);
}
.actions-cell {
    display: flex;
    gap: 6px;
    white-space: nowrap;
}
.btn {
    display: inline-block;
    padding: 6px 12px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 500;
    text-decoration: none;
    cursor: pointer;
    border: 1px solid transparent;
    font-family: inherit;
    white-space: nowrap;
}
.btn-primary {
    background: var(--accent);
    color: white;
}
.btn-primary:hover { background: var(--accent-hover); }
.btn-secondary {
    background: var(--surface);
    color: var(--accent);
    border-color: var(--accent);
}
.btn-secondary:hover { background: var(--accent-soft); }
.status-ok { color: var(--ok); font-weight: 500; }
.status-empty { color: var(--empty); font-weight: 500; }
.status-fail { color: var(--fail); font-weight: 500; }
.tracker-status {
    display: inline-block;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 500;
    border: 1px solid var(--border);
    background: var(--surface);
    font-family: inherit;
    cursor: pointer;
}
.tracker-status:focus { outline: 2px solid var(--accent); outline-offset: -1px; }
.tracker-status[data-status="Pipeline"] { background: #f1f5f9; color: #334155; }
.tracker-status[data-status="Review"] { background: #fef3c7; color: #92400e; }
.tracker-status[data-status="Reviewed"] { background: #d1fae5; color: #065f46; }
.tracker-status[data-status="Submitted"] { background: #dbeafe; color: #1e3a8a; }
.tracker-status[data-status="Interview"] { background: #ccfbf1; color: #115e59; }
.tracker-status[data-status="Offer"] { background: #fef9c3; color: #854d0e; }
.tracker-status[data-status="Closed"] { background: #fee2e2; color: #991b1b; }
.tracker-status[data-status="Lost"] { background: #fecaca; color: #7f1d1d; }
.banner-warning {
    background: #fef3c7;
    border: 1px solid #fde68a;
    color: #92400e;
    padding: 12px 16px;
    border-radius: 8px;
    margin: 16px 32px 0;
    font-size: 13px;
}
.banner-warning code { background: rgba(0,0,0,0.05); padding: 1px 6px; border-radius: 4px; }
.note-cell {
    color: var(--muted);
    font-size: 12px;
    max-width: 240px;
    white-space: normal;
}
.rank-cell {
    white-space: nowrap;
    font-variant-numeric: tabular-nums;
}
.rank-num {
    display: inline-block;
    min-width: 22px;
    text-align: right;
    font-size: 13px;
    color: var(--text);
    margin-right: 4px;
}
.rank-num.editable { cursor: text; border-bottom: 1px dotted var(--border); }
.rank-num.editable:hover { color: var(--accent); border-bottom-color: var(--accent); }
.rank-edit {
    width: 38px;
    text-align: right;
    font-size: 13px;
    padding: 1px 3px;
    border: 1px solid var(--accent);
    border-radius: 4px;
    font-family: inherit;
    margin-right: 4px;
}
.rank-btn {
    border: 1px solid var(--border);
    background: var(--surface);
    color: var(--muted);
    border-radius: 4px;
    width: 20px;
    height: 18px;
    line-height: 14px;
    padding: 0;
    font-size: 10px;
    cursor: pointer;
}
.rank-btn:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
.rank-btn:disabled { opacity: 0.3; cursor: default; }
.stats-section {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 20px 24px;
    margin-bottom: 16px;
}
.stats-section h3 {
    margin: 0 0 14px 0;
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--muted);
}
.funnel-row {
    display: grid;
    grid-template-columns: 100px 1fr 60px;
    gap: 12px;
    align-items: center;
    margin-bottom: 8px;
}
.funnel-label {
    font-size: 13px;
    font-weight: 500;
}
.funnel-bar-wrap {
    background: #f1f5f9;
    border-radius: 4px;
    height: 22px;
    position: relative;
    overflow: hidden;
}
.funnel-bar {
    height: 100%;
    border-radius: 4px;
    transition: width 0.3s ease;
}
.funnel-bar.Pipeline { background: #94a3b8; }
.funnel-bar.Review { background: #fbbf24; }
.funnel-bar.Reviewed { background: #34d399; }
.funnel-bar.Submitted { background: #60a5fa; }
.funnel-bar.Interview { background: #2dd4bf; }
.funnel-bar.Closed { background: #ef4444; }
.funnel-bar.Lost { background: #b91c1c; }
.funnel-count {
    font-size: 13px;
    color: var(--muted);
    text-align: right;
    font-variant-numeric: tabular-nums;
}
.funnel-arrow {
    grid-column: 2;
    font-size: 11px;
    color: var(--muted);
    margin: 0 0 8px 0;
    padding-left: 8px;
}
.duration-table { width: 100%; border-collapse: collapse; }
.duration-table th, .duration-table td {
    padding: 8px 12px;
    text-align: left;
    font-size: 13px;
    border-bottom: 1px solid var(--border);
    font-variant-numeric: tabular-nums;
}
.duration-table th { color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; }
.duration-table td.num { text-align: right; }
.duration-table tr:last-child td { border-bottom: none; }
.outcome-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 16px;
}
.outcome-card {
    background: var(--bg);
    border-radius: 8px;
    padding: 12px 14px;
}
.outcome-card .num { font-size: 22px; font-weight: 600; }
.outcome-card .label { font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
.outcome-card .sub { font-size: 11px; color: var(--muted); margin-top: 4px; }
.aging-row.over {
    background: #fef3c7;
}
.aging-row.over td { font-weight: 500; }
.partial-note {
    font-size: 12px;
    color: var(--muted);
    background: #f1f5f9;
    border-radius: 6px;
    padding: 8px 12px;
    margin-top: 10px;
}
.btn-dismiss {
    background: var(--surface);
    color: #991b1b;
    border-color: #fecaca;
}
.btn-dismiss:hover { background: #fee2e2; border-color: #ef4444; }
.dismissed-row td { opacity: 0.55; }
.dismissed-row td .role-link { text-decoration: line-through; }
.dismissed-toggle {
    margin-left: auto;
    font-size: 12px;
    color: var(--muted);
    cursor: pointer;
    user-select: none;
    padding: 4px 10px;
    border: 1px solid var(--border);
    border-radius: 999px;
    background: var(--surface);
}
.dismissed-toggle:hover { border-color: var(--accent); color: var(--accent); }
.dismissed-toggle.active { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }
.btn-author {
    background: var(--surface);
    color: #065f46;
    border-color: #6ee7b7;
    font-size: 11px;
    padding: 4px 8px;
}
.btn-author:hover { background: #d1fae5; border-color: #10b981; }
.btn-author-full {
    background: #047857;
    color: white;
    border-color: #047857;
    font-size: 11px;
    padding: 4px 8px;
}
.btn-author-full:hover { background: #065f46; border-color: #065f46; }
.author-cell {
    display: flex;
    flex-direction: column;
    gap: 4px;
    white-space: nowrap;
}
.todo-input {
    width: 100%;
    min-width: 160px;
    padding: 4px 8px;
    font-size: 12px;
    border: 1px solid var(--border);
    border-radius: 6px;
    font-family: inherit;
    background: var(--surface);
    color: var(--text);
    box-sizing: border-box;
}
.todo-input:focus {
    outline: 2px solid var(--accent);
    outline-offset: -1px;
    border-color: var(--accent);
}
.todo-input.saving { background: #fef3c7; }
.todo-input.saved { background: #d1fae5; transition: background 0.6s ease-out; }
.todo-input.failed { background: #fee2e2; }
.files-cell {
    font-size: 12px;
    line-height: 1.5;
    white-space: nowrap;
}
.files-cell .file-row {
    display: flex;
    align-items: center;
    gap: 6px;
}
.files-cell .file-label {
    color: var(--muted);
    font-weight: 500;
    width: 22px;
}
.files-cell a {
    color: var(--accent);
    text-decoration: none;
    padding: 1px 6px;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: var(--surface);
}
.files-cell a:hover {
    background: var(--accent-soft);
    border-color: var(--accent);
}
.files-cell .file-sep {
    color: var(--border);
}
.files-cell .file-missing {
    color: var(--border);
}
.search-links {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 4px;
}
.search-links a {
    color: var(--accent);
    text-decoration: none;
    font-size: 12px;
    padding: 1px 6px;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: var(--surface);
}
.search-links a:hover {
    background: var(--accent-soft);
    border-color: var(--accent);
}
.toast {
    position: fixed;
    bottom: 24px;
    left: 50%;
    transform: translateX(-50%) translateY(100px);
    background: var(--text);
    color: white;
    padding: 12px 20px;
    border-radius: 8px;
    font-size: 13px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.15);
    transition: transform 0.25s ease;
    z-index: 1000;
    max-width: 90vw;
    text-align: center;
}
.toast.visible {
    transform: translateX(-50%) translateY(0);
}
.toast code {
    background: rgba(255,255,255,0.15);
    padding: 1px 6px;
    border-radius: 4px;
    font-size: 12px;
}
.hidden { display: none !important; }
</style>
</head>
<body>
<header>
    <div>
        <h1>__BOARD_TITLE__</h1>
        <div class="meta">
            <span>Last scan: <strong id="last-scan">__LAST_SCAN__</strong></span>
            <span style="margin: 0 10px; color: var(--border);">|</span>
            <span><strong id="stat-sources-hdr">0</strong> sources scanned</span>
        </div>
    </div>
    <button class="refresh-btn" id="refresh-btn">Refresh from all boards</button>
</header>

<div class="tabs">
    <div class="tab active" data-tab="jobs">Jobs</div>
    <div class="tab" data-tab="tracker">Tracker</div>
    <div class="tab" data-tab="stats">Stats</div>
    <div class="tab" data-tab="sources">Sources</div>
</div>

<!-- ============================ JOBS TAB ============================ -->
<div id="jobs-tab">
    <div class="stats">
        <div class="stat"><span class="num" id="stat-total">0</span><span class="label">Qualified roles</span></div>
        <div class="stat"><span class="num" id="stat-new">0</span><span class="label">New since last scan</span></div>
        <div class="stat"><span class="num" id="stat-shown">0</span><span class="label">Currently visible</span></div>
        <div class="stat"><span class="num" id="stat-seen">0</span><span class="label">Total roles seen</span></div>
    </div>

    <div class="filters">
        <div class="group">
            <span class="group-label">Type</span>
__TYPE_CHIPS__
        </div>
        <div class="group">
            <span class="group-label">Region</span>
__REGION_CHIPS__
        </div>
        <div class="group">
            <span class="group-label">Family</span>
__FAMILY_CHIPS__
        </div>
        <div class="group">
            <span class="group-label">Industry</span>
__JOBS_INDUSTRY_CHIPS__
        </div>
        <div class="group">
            <span class="group-label">Status</span>
            <span class="chip" data-filter="status" data-value="new">New only</span>
        </div>
        <span id="dismissed-toggle" class="dismissed-toggle" title="Show jobs you've disregarded">Show dismissed <span id="dismissed-count">(0)</span></span>
        <div class="search">
            <input type="text" id="search" placeholder="Search title or company...">
        </div>
    </div>

    <main>
        <table>
            <thead>
                <tr>
                    <th data-sort="title">Role <span class="sort-arrow"></span></th>
                    <th data-sort="company">Company <span class="sort-arrow"></span></th>
                    <th data-sort="location">Location <span class="sort-arrow"></span></th>
                    <th data-sort="region">Region <span class="sort-arrow"></span></th>
                    <th data-sort="role_family">Family <span class="sort-arrow"></span></th>
                    <th data-sort="posted">Posted <span class="sort-arrow">&#9660;</span></th>
                    <th data-sort="deadline">Deadline <span class="sort-arrow"></span></th>
                    <th data-nosort>Actions</th>
                </tr>
            </thead>
            <tbody id="jobs-tbody"></tbody>
        </table>
        <div id="jobs-empty" class="empty-state hidden">
            No roles match the current filters.
        </div>
    </main>
</div>

<!-- ============================ TRACKER TAB ============================ -->
<div id="tracker-tab" class="hidden">
    <div id="tracker-banner" class="banner-warning hidden">
        Showing saved tracker data. Start the local server, then open
        <code>__API_BASE__/</code> to enable inline editing.
    </div>

    <div class="stats" id="tracker-stats-row">
        <div class="stat"><span class="num" id="tracker-stat-total">0</span><span class="label">Records</span></div>
        <div class="stat"><span class="num" id="tracker-stat-pipeline">0</span><span class="label">Pipeline</span></div>
        <div class="stat"><span class="num" id="tracker-stat-review">0</span><span class="label">Review</span></div>
        <div class="stat"><span class="num" id="tracker-stat-reviewed">0</span><span class="label">Reviewed</span></div>
        <div class="stat"><span class="num" id="tracker-stat-submitted">0</span><span class="label">Submitted</span></div>
        <div class="stat"><span class="num" id="tracker-stat-interview">0</span><span class="label">Interview</span></div>
        <div class="stat"><span class="num" id="tracker-stat-offer">0</span><span class="label">Offer</span></div>
        <div class="stat"><span class="num" id="tracker-stat-closed">0</span><span class="label">Closed</span></div>
        <div class="stat"><span class="num" id="tracker-stat-lost">0</span><span class="label">Lost</span></div>
    </div>

    <div class="filters">
        <div class="group">
            <span class="group-label">Status</span>
            <span class="chip" data-tfilter="status" data-value="Pipeline">Pipeline</span>
            <span class="chip" data-tfilter="status" data-value="Review">Review</span>
            <span class="chip" data-tfilter="status" data-value="Reviewed">Reviewed</span>
            <span class="chip" data-tfilter="status" data-value="Submitted">Submitted</span>
            <span class="chip" data-tfilter="status" data-value="Interview">Interview</span>
            <span class="chip" data-tfilter="status" data-value="Offer">Offer</span>
            <span class="chip" data-tfilter="status" data-value="Closed">Closed</span>
            <span class="chip" data-tfilter="status" data-value="Lost">Lost</span>
        </div>
        <div class="group">
            <span class="group-label">Tier</span>
            <span class="chip" data-tfilter="tier" data-value="A">A</span>
            <span class="chip" data-tfilter="tier" data-value="B">B</span>
            <span class="chip" data-tfilter="tier" data-value="C">C</span>
        </div>
        <div class="group">
            <span class="group-label">Industry</span>
__TRACKER_INDUSTRY_CHIPS__
        </div>
        <div class="search">
            <input type="text" id="tracker-search" placeholder="Search role, company, note...">
        </div>
    </div>

    <main>
        <table>
            <thead>
                <tr>
                    <th data-tsort="rank">Rank <span class="sort-arrow">&#9650;</span></th>
                    <th data-tsort="entry_number">#  <span class="sort-arrow"></span></th>
                    <th data-tsort="role">Role <span class="sort-arrow"></span></th>
                    <th data-tsort="company">Company <span class="sort-arrow"></span></th>
                    <th data-tsort="tier">Tier <span class="sort-arrow"></span></th>
                    <th data-tsort="status">Status <span class="sort-arrow"></span></th>
                    <th data-nosort>Files</th>
                    <th data-tsort="last_updated">Last updated <span class="sort-arrow"></span></th>
                    <th data-tsort="score">Score <span class="sort-arrow"></span></th>
                    <th data-nosort>Apply</th>
                    <th data-nosort>Author</th>
                    <th data-nosort>Todo</th>
                    <th data-nosort>Note</th>
                </tr>
            </thead>
            <tbody id="tracker-tbody"></tbody>
        </table>
        <div id="tracker-empty" class="empty-state hidden">No tracked records match the current filters.</div>
    </main>
</div>

<!-- ============================ STATS TAB ============================ -->
<div id="stats-tab" class="hidden">
    <main>
        <div id="stats-banner" class="banner-warning hidden">
            Stats require the local server. Start it, then open <code>__API_BASE__/</code>
            to see funnel, duration and aging analytics.
        </div>
        <div id="stats-content">

            <div class="stats-section">
                <h3>Outcomes</h3>
                <div class="outcome-grid" id="outcome-grid"></div>
            </div>

            <div class="stats-section">
                <h3>Funnel — ever reached each stage</h3>
                <div id="funnel-list"></div>
                <div class="partial-note" id="funnel-note"></div>
            </div>

            <div class="stats-section">
                <h3>Stage durations (days)</h3>
                <table class="duration-table">
                    <thead>
                        <tr>
                            <th>Transition</th>
                            <th class="num">Median</th>
                            <th class="num">P25</th>
                            <th class="num">P75</th>
                            <th class="num">Min</th>
                            <th class="num">Max</th>
                            <th class="num">N</th>
                        </tr>
                    </thead>
                    <tbody id="duration-tbody"></tbody>
                </table>
            </div>

            <div class="stats-section">
                <h3>Aging — records currently in stage</h3>
                <table class="duration-table">
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Role</th>
                            <th>Company</th>
                            <th>Status</th>
                            <th class="num">Days in stage</th>
                            <th class="num">Threshold</th>
                        </tr>
                    </thead>
                    <tbody id="aging-tbody"></tbody>
                </table>
            </div>

        </div>
    </main>
</div>

<!-- ============================ SOURCES TAB ============================ -->
<div id="sources-tab" class="hidden">
    <style>
    .sankey-panel{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:18px 20px;margin:0 0 18px;}
    .sankey-panel h2{font-size:15px;margin:0 0 2px;color:var(--text);}
    .sankey-sub{font-size:12px;color:var(--muted);margin:0 0 6px;}
    .sankey-legend{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin-top:8px;}
    .sankey-legend span{display:inline-flex;align-items:center;gap:6px;}
    .sankey-legend i{width:11px;height:11px;border-radius:2px;display:inline-block;}
    .sankey-empty{color:var(--muted);font-size:13px;padding:28px 0;text-align:center;}
    #sankey svg{width:100%;height:auto;display:block;}
    .sankey-node-label{font:600 12px -apple-system,system-ui,sans-serif;stroke:#fff;stroke-width:3.5px;paint-order:stroke;stroke-linejoin:round;}
    .sankey-node-val{font:11px -apple-system,system-ui,sans-serif;stroke:#fff;stroke-width:3px;paint-order:stroke;stroke-linejoin:round;}
    </style>
    <div class="sankey-panel">
        <h2>Application pipeline flow</h2>
        <p class="sankey-sub">How tracked roles progress through stages and where they exit. Each role is counted at the furthest stage it reached.</p>
        <div id="sankey"><div class="sankey-empty">Loading pipeline flow&hellip;</div></div>
        <div class="sankey-legend">
            <span><i style="background:var(--accent)"></i>Stage progression</span>
            <span><i style="background:#b8860b"></i>Offer</span>
            <span><i style="background:var(--ok)"></i>Open</span>
            <span><i style="background:var(--empty)"></i>Closed</span>
            <span><i style="background:var(--fail)"></i>Lost</span>
        </div>
    </div>
    <main>
        <table>
            <thead>
                <tr>
                    <th data-sort="name">Source <span class="sort-arrow"></span></th>
                    <th data-sort="type">Type <span class="sort-arrow"></span></th>
                    <th data-sort="status">Status <span class="sort-arrow"></span></th>
                    <th data-sort="jobs_returned">Returned <span class="sort-arrow"></span></th>
                    <th data-sort="jobs_qualified">Qualified <span class="sort-arrow"></span></th>
                    <th data-sort="last_fetched">Last fetched <span class="sort-arrow"></span></th>
                    <th data-sort="endpoint">Endpoint <span class="sort-arrow"></span></th>
                </tr>
            </thead>
            <tbody id="sources-tbody"></tbody>
        </table>
    </main>
</div>

<div id="toast" class="toast"></div>

<script>
const SCAN_DATA = __SCAN_DATA__;
const TRACKER_SEED = __TRACKER_DATA__;
const DISMISSED_SEED = __DISMISSED_DATA__;
const API_BASE = __API_BASE_JSON__;
const AGENT_CLI = __AGENT_CLI_JSON__;
// SERVER_MODE is true only when this page is being served by the local
// server at config.API_BASE (not when opened directly from disk).
const SERVER_MODE = location.origin === API_BASE;

let TRACKER_DATA = TRACKER_SEED;
let TRACKER_VISIBLE = [];
let TRACKED_URLS = new Set((TRACKER_DATA.records || []).map(r => r.apply_url).filter(Boolean));
let DISMISSED_RECORDS = DISMISSED_SEED.dismissed || [];
let DISMISSED_URLS = new Set(DISMISSED_RECORDS.map(d => d.url).filter(Boolean));

const state = {
    activeTab: 'jobs',
    filters: { type: new Set(), region: new Set(), family: new Set(), industry: new Set(), status: new Set() },
    sort: { column: 'posted', dir: 'desc' },
    search: '',
    showDismissed: false,
    sourceSort: { column: 'name', dir: 'asc' },
    tFilters: { status: new Set(), tier: new Set(), industry: new Set() },
    tSort: { column: 'rank', dir: 'asc' },
    tSearch: ''
};

function init() {
    document.getElementById('last-scan').textContent = SCAN_DATA.scan_timestamp || 'No scan yet';
    document.getElementById('stat-total').textContent = (SCAN_DATA.jobs || []).length;
    document.getElementById('stat-new').textContent = (SCAN_DATA.jobs || []).filter(j => j.is_new).length;
    document.getElementById('stat-sources-hdr').textContent = SCAN_DATA.sources_succeeded || 0;
    document.getElementById('stat-seen').textContent = SCAN_DATA.total_jobs_seen || 0;

    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => switchTab(tab.dataset.tab));
    });

    document.querySelectorAll('.chip[data-filter]').forEach(chip => {
        chip.addEventListener('click', () => {
            const filter = chip.dataset.filter;
            const value = chip.dataset.value;
            const set = state.filters[filter];
            if (set.has(value)) {
                set.delete(value);
                chip.classList.remove('active');
            } else {
                set.add(value);
                chip.classList.add('active');
            }
            renderJobs();
        });
    });

    document.querySelectorAll('.chip[data-tfilter]').forEach(chip => {
        chip.addEventListener('click', () => {
            const filter = chip.dataset.tfilter;
            const value = chip.dataset.value;
            const set = state.tFilters[filter];
            if (set.has(value)) {
                set.delete(value);
                chip.classList.remove('active');
            } else {
                set.add(value);
                chip.classList.add('active');
            }
            renderTracker();
        });
    });

    document.querySelectorAll('#jobs-tab th[data-sort]').forEach(th => {
        th.addEventListener('click', () => {
            const col = th.dataset.sort;
            if (state.sort.column === col) {
                state.sort.dir = state.sort.dir === 'asc' ? 'desc' : 'asc';
            } else {
                state.sort.column = col;
                state.sort.dir = 'asc';
            }
            updateSortArrows('#jobs-tab', state.sort);
            renderJobs();
        });
    });

    document.querySelectorAll('#sources-tab th[data-sort]').forEach(th => {
        th.addEventListener('click', () => {
            const col = th.dataset.sort;
            if (state.sourceSort.column === col) {
                state.sourceSort.dir = state.sourceSort.dir === 'asc' ? 'desc' : 'asc';
            } else {
                state.sourceSort.column = col;
                state.sourceSort.dir = 'asc';
            }
            updateSortArrows('#sources-tab', state.sourceSort);
            renderSources();
        });
    });

    document.querySelectorAll('#tracker-tab th[data-tsort]').forEach(th => {
        th.addEventListener('click', () => {
            const col = th.dataset.tsort;
            if (state.tSort.column === col) {
                state.tSort.dir = state.tSort.dir === 'asc' ? 'desc' : 'asc';
            } else {
                state.tSort.column = col;
                state.tSort.dir = 'asc';
            }
            updateTrackerSortArrows();
            renderTracker();
        });
    });

    document.getElementById('search').addEventListener('input', (e) => {
        state.search = e.target.value.toLowerCase();
        renderJobs();
    });
    document.getElementById('tracker-search').addEventListener('input', (e) => {
        state.tSearch = e.target.value.toLowerCase();
        renderTracker();
    });

    document.getElementById('refresh-btn').addEventListener('click', async () => {
        const btn = document.getElementById('refresh-btn');
        if (!SERVER_MODE) {
            const cmd = 'python3 app/scanner.py && python3 app/dashboard.py';
            copyToClipboard(cmd);
            showToast('Copied <code>' + escapeHtml(cmd) + '</code>. Run it in the repo folder with the environment active, then reload this page. Start the local server for one-click scanning instead.');
            return;
        }
        const original = btn.textContent;
        btn.disabled = true;
        btn.textContent = 'Launching…';
        try {
            const r = await fetch('/api/start-scan', { method: 'POST' });
            const data = await r.json();
            if (r.ok && data.ok) {
                showToast('Launched a scan in a new terminal window. Reload the dashboard when it finishes.');
            } else {
                showToast('Could not launch scan: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
            }
        } catch (e) {
            showToast('Server unreachable. Is the local server running?');
        } finally {
            btn.disabled = false;
            btn.textContent = original;
        }
    });

    document.getElementById('dismissed-toggle').addEventListener('click', () => {
        state.showDismissed = !state.showDismissed;
        document.getElementById('dismissed-toggle').classList.toggle('active', state.showDismissed);
        renderJobs();
    });

    document.getElementById('dismissed-count').textContent = '(' + DISMISSED_URLS.size + ')';
    renderJobs();
    renderSources();
    renderTracker();
    loadTracker();
    loadDismissed();
}

async function loadDismissed() {
    if (!SERVER_MODE) return;
    try {
        const r = await fetch('/api/dismissed');
        if (!r.ok) return;
        const data = await r.json();
        DISMISSED_RECORDS = data.dismissed || [];
        DISMISSED_URLS = new Set(DISMISSED_RECORDS.map(d => d.url).filter(Boolean));
        document.getElementById('dismissed-count').textContent = '(' + DISMISSED_URLS.size + ')';
        renderJobs();
    } catch (e) { /* silent */ }
}

function updateTrackerSortArrows() {
    document.querySelectorAll('#tracker-tab th .sort-arrow').forEach(s => s.innerHTML = '');
    const th = document.querySelector('#tracker-tab th[data-tsort="' + state.tSort.column + '"]');
    if (th) th.querySelector('.sort-arrow').innerHTML = state.tSort.dir === 'asc' ? '&#9650;' : '&#9660;';
}

async function loadTracker() {
    if (!SERVER_MODE) {
        document.getElementById('tracker-banner').classList.remove('hidden');
        return;
    }
    try {
        const r = await fetch('/api/tracker');
        if (!r.ok) throw new Error('status ' + r.status);
        TRACKER_DATA = await r.json();
        TRACKED_URLS = new Set(
            (TRACKER_DATA.records || []).map(r => r.apply_url).filter(Boolean)
        );
        renderTracker();
        renderJobs();
        renderSankey();
    } catch (e) {
        document.getElementById('tracker-banner').classList.remove('hidden');
        document.getElementById('tracker-banner').innerHTML =
            'Tracker load failed: ' + escapeHtml(e.message) + ' \u2014 showing last saved data.';
    }
}

function switchTab(name) {
    state.activeTab = name;
    document.querySelectorAll('.tab').forEach(t => {
        t.classList.toggle('active', t.dataset.tab === name);
    });
    document.getElementById('jobs-tab').classList.toggle('hidden', name !== 'jobs');
    document.getElementById('tracker-tab').classList.toggle('hidden', name !== 'tracker');
    document.getElementById('stats-tab').classList.toggle('hidden', name !== 'stats');
    document.getElementById('sources-tab').classList.toggle('hidden', name !== 'sources');
    if (name === 'stats') loadStats();
    if (name === 'sources') renderSankey();
}

function updateSortArrows(scope, sortState) {
    document.querySelectorAll(scope + ' th .sort-arrow').forEach(s => s.innerHTML = '');
    const th = document.querySelector(scope + ' th[data-sort="' + sortState.column + '"]');
    if (th) {
        th.querySelector('.sort-arrow').innerHTML = sortState.dir === 'asc' ? '&#9650;' : '&#9660;';
    }
}

function filterJobs(jobs) {
    return jobs.filter(job => {
        const isDismissed = DISMISSED_URLS.has(job.url);
        const isTracked = TRACKED_URLS.has(job.url);
        if (state.showDismissed) {
            // show-dismissed mode: only show dismissed jobs
            if (!isDismissed) return false;
        } else {
            // normal mode: hide dismissed AND tracked
            if (isDismissed) return false;
            if (isTracked) return false;
        }
        if (state.filters.type.size > 0 && !state.filters.type.has(job.source_type)) return false;

        if (state.filters.region.size > 0) {
            const jobRegion = job.region || '';
            let match = false;
            for (const r of state.filters.region) {
                if (jobRegion.includes(r)) { match = true; break; }
            }
            if (!match) return false;
        }

        if (state.filters.family.size > 0) {
            const jobFam = job.role_family || '';
            let match = false;
            for (const f of state.filters.family) {
                if (jobFam.includes(f)) { match = true; break; }
            }
            if (!match) return false;
        }

        if (state.filters.industry.size > 0) {
            const ji = job.industries || ['Other'];
            let match = false;
            for (const i of state.filters.industry) {
                if (ji.includes(i)) { match = true; break; }
            }
            if (!match) return false;
        }

        if (state.filters.status.has('new') && !job.is_new) return false;

        if (state.search) {
            const haystack = (job.title + ' ' + job.company + ' ' + (job.location || '')).toLowerCase();
            if (!haystack.includes(state.search)) return false;
        }
        return true;
    });
}

function sortJobs(jobs) {
    const col = state.sort.column;
    const dir = state.sort.dir === 'asc' ? 1 : -1;
    return [...jobs].sort((a, b) => {
        const av = (a[col] || '').toString();
        const bv = (b[col] || '').toString();
        return av.localeCompare(bv) * dir;
    });
}

function sortSources(sources) {
    const col = state.sourceSort.column;
    const dir = state.sourceSort.dir === 'asc' ? 1 : -1;
    return [...sources].sort((a, b) => {
        const av = a[col];
        const bv = b[col];
        if (typeof av === 'number' && typeof bv === 'number') {
            return (av - bv) * dir;
        }
        return ((av || '').toString()).localeCompare(((bv || '').toString())) * dir;
    });
}

function renderJobs() {
    const source = state.showDismissed ? DISMISSED_RECORDS : (SCAN_DATA.jobs || []);
    const jobs = sortJobs(filterJobs(source));
    document.getElementById('stat-shown').textContent = jobs.length;
    const tbody = document.getElementById('jobs-tbody');
    const empty = document.getElementById('jobs-empty');

    if (jobs.length === 0) {
        tbody.innerHTML = '';
        if (state.showDismissed) {
            empty.textContent = 'No disregarded roles yet.';
        } else if ((SCAN_DATA.jobs || []).length === 0) {
            empty.textContent = 'No roles yet. Run your first scan to populate the dashboard.';
        } else {
            empty.textContent = 'No roles match the current filters.';
        }
        empty.classList.remove('hidden');
        return;
    }
    empty.classList.add('hidden');

    tbody.innerHTML = jobs.map(j => {
        const dismissed = DISMISSED_URLS.has(j.url);
        const actions = state.showDismissed
            ? `<button class="btn btn-secondary" data-undismiss-url="${escapeHtml(j.url)}">Undo</button>`
            : `<button class="btn btn-secondary" data-track-id="${escapeAttr(j.id)}">Track</button>
               <button class="btn btn-dismiss" data-dismiss-id="${escapeAttr(j.id)}">Disregard</button>`;
        return `
        <tr class="${dismissed ? 'dismissed-row' : ''}">
            <td class="title-cell">
                <a class="role-link" href="${escapeHtml(j.url)}" target="_blank" rel="noopener">${escapeHtml(j.title)}</a>
                ${j.is_new ? '<span class="tag new">NEW</span>' : ''}
            </td>
            <td class="company-cell">
                <span class="tag ${escapeAttr(j.source_type)}">${escapeHtml(typeLabel(j.source_type))}</span>
                ${escapeHtml(j.company)}
                ${industryTags(j.industries)}
            </td>
            <td class="cell-sm">${escapeHtml(j.location || '')}</td>
            <td class="cell-sm">${escapeHtml(j.region || '')}</td>
            <td class="role-family">${escapeHtml(j.role_family || '')}</td>
            <td class="cell-sm">${escapeHtml(j.posted || '')}</td>
            <td class="cell-sm">${escapeHtml(j.deadline || 'Rolling')}</td>
            <td>
                <div class="actions-cell">
                    <a class="btn btn-primary" href="${escapeHtml(j.url)}" target="_blank" rel="noopener">View</a>
                    ${actions}
                </div>
            </td>
        </tr>`;
    }).join('');

    tbody.querySelectorAll('[data-track-id]').forEach(btn => {
        btn.addEventListener('click', () => trackJobClick(btn));
    });
    tbody.querySelectorAll('[data-dismiss-id]').forEach(btn => {
        btn.addEventListener('click', () => dismissJobClick(btn));
    });
    tbody.querySelectorAll('[data-undismiss-url]').forEach(btn => {
        btn.addEventListener('click', () => undismissClick(btn));
    });
}

async function dismissJobClick(btn) {
    const id = btn.dataset.dismissId;
    if (!SERVER_MODE) {
        showToast('Start the local server to enable Disregard. (No clipboard fallback for dismissals.)');
        return;
    }
    btn.disabled = true;
    btn.textContent = '...';
    try {
        const r = await fetch('/api/dismiss-job', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({scan_id: id})
        });
        const data = await r.json();
        if (r.ok && data.ok) {
            await loadDismissed();
            showToast('Dismissed.');
        } else if (r.status === 409 && data.entry_number) {
            btn.disabled = false;
            btn.textContent = 'Disregard';
            showToast('Already tracked as <strong>#' + data.entry_number + '</strong> — remove from Tracker first to dismiss.');
        } else {
            btn.disabled = false;
            btn.textContent = 'Disregard';
            showToast('Dismiss failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
        }
    } catch (e) {
        btn.disabled = false;
        btn.textContent = 'Disregard';
        showToast('Server unreachable.');
    }
}

async function undismissClick(btn) {
    const url = btn.dataset.undismissUrl;
    btn.disabled = true;
    try {
        const r = await fetch('/api/undismiss-job', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({url: url})
        });
        const data = await r.json();
        if (r.ok && data.ok) {
            showToast('Restored. Reloading...');
            // A reload is the only way the restored job rejoins the active list:
            // the jobs table is drawn from data baked in at page-generation time.
            setTimeout(() => location.reload(), 600);
        } else {
            btn.disabled = false;
            showToast('Undo failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
        }
    } catch (e) {
        btn.disabled = false;
        showToast('Server unreachable.');
    }
}

async function trackJobClick(btn) {
    const id = btn.dataset.trackId;
    if (!SERVER_MODE) {
        const cmd = AGENT_CLI + ' track-job ' + id;
        copyToClipboard(cmd);
        showToast('Copied <code>' + escapeHtml(cmd) + '</code>. Paste it into your agent CLI.');
        return;
    }
    btn.disabled = true;
    btn.textContent = '...';
    try {
        const r = await fetch('/api/track-job', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({scan_id: id})
        });
        const data = await r.json();
        if (r.ok && data.ok) {
            btn.textContent = '#' + data.entry_number;
            showToast('Tracked as <strong>#' + data.entry_number + '</strong> (' + escapeHtml(data.apply_label) + '). Status: ' + escapeHtml(data.status));
            await loadTracker();
        } else if (r.status === 409) {
            btn.textContent = '#' + data.entry_number;
            showToast('Already tracked as <strong>#' + data.entry_number + '</strong> (' + escapeHtml(data.status) + ').');
        } else {
            btn.disabled = false;
            btn.textContent = 'Track';
            showToast('Track failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
        }
    } catch (e) {
        btn.disabled = false;
        btn.textContent = 'Track';
        showToast('Server unreachable. Start the local server or use the clipboard fallback.');
    }
}

function filterTracker(records) {
    return records.filter(r => {
        if (state.tFilters.status.size > 0 && !state.tFilters.status.has(r.status)) return false;
        if (state.tFilters.tier.size > 0 && !state.tFilters.tier.has(r.tier)) return false;
        if (state.tFilters.industry.size > 0) {
            const ri = r.industries || ['Other'];
            let match = false;
            for (const i of state.tFilters.industry) {
                if (ri.includes(i)) { match = true; break; }
            }
            if (!match) return false;
        }
        if (state.tSearch) {
            const haystack = ((r.role || '') + ' ' + (r.company || '') + ' ' + (r.note || '')).toLowerCase();
            if (!haystack.includes(state.tSearch)) return false;
        }
        return true;
    });
}

function sortTracker(records) {
    const col = state.tSort.column;
    const dir = state.tSort.dir === 'asc' ? 1 : -1;
    const NUM_COLS = {rank: true, entry_number: true};
    return [...records].sort((a, b) => {
        let av = a[col];
        let bv = b[col];
        if (NUM_COLS[col]) {
            const an = (av === null || av === undefined) ? Infinity : Number(av);
            const bn = (bv === null || bv === undefined) ? Infinity : Number(bv);
            if (an !== bn) return (an - bn) * dir;
            return (a.entry_number - b.entry_number);  // stable tiebreak
        }
        if (typeof av === 'number' && typeof bv === 'number') return (av - bv) * dir;
        return ((av || '').toString()).localeCompare(((bv || '').toString())) * dir;
    });
}

function renderTracker() {
    const allRecords = TRACKER_DATA.records || [];
    document.getElementById('tracker-stat-total').textContent = allRecords.length;
    const counts = {Pipeline: 0, Review: 0, Reviewed: 0, Submitted: 0, Interview: 0, Offer: 0, Closed: 0, Lost: 0};
    allRecords.forEach(r => { if (counts[r.status] !== undefined) counts[r.status]++; });
    document.getElementById('tracker-stat-pipeline').textContent = counts.Pipeline;
    document.getElementById('tracker-stat-review').textContent = counts.Review;
    document.getElementById('tracker-stat-reviewed').textContent = counts.Reviewed;
    document.getElementById('tracker-stat-submitted').textContent = counts.Submitted;
    document.getElementById('tracker-stat-interview').textContent = counts.Interview;
    document.getElementById('tracker-stat-offer').textContent = counts.Offer;
    document.getElementById('tracker-stat-closed').textContent = counts.Closed;
    document.getElementById('tracker-stat-lost').textContent = counts.Lost;

    const records = sortTracker(filterTracker(allRecords));
    const tbody = document.getElementById('tracker-tbody');
    const empty = document.getElementById('tracker-empty');

    if (records.length === 0) {
        tbody.innerHTML = '';
        empty.textContent = allRecords.length === 0
            ? 'No tracked applications yet. Track a role from the Jobs tab to get started.'
            : 'No tracked records match the current filters.';
        empty.classList.remove('hidden');
        return;
    }
    empty.classList.add('hidden');

    TRACKER_VISIBLE = records;
    const statuses = ['Pipeline', 'Review', 'Reviewed', 'Submitted', 'Interview', 'Offer', 'Closed', 'Lost'];
    const rankSorted = (state.tSort.column === 'rank' && state.tSort.dir === 'asc');
    tbody.innerHTML = records.map((r, idx) => {
        const statusOptions = statuses.map(s =>
            '<option value="' + s + '"' + (s === r.status ? ' selected' : '') + '>' + s + '</option>'
        ).join('');
        const applyHtml = r.apply_url
            ? '<a class="btn btn-secondary" href="' + escapeHtml(r.apply_url) + '" target="_blank" rel="noopener">' + escapeHtml(r.apply_label || 'Apply') + '</a>'
            : '<span class="cell-sm" style="color:var(--muted)">—</span>';
        const filesHtml = renderFilesCell(r);
        const dropdownDisabled = SERVER_MODE ? '' : ' disabled title="Start the local server to enable editing"';
        const RANKABLE = {Pipeline:1, Review:1, Reviewed:1};
        const isRankable = !!RANKABLE[r.status];
        // rankable rows currently visible, in render order, for neighbour lookup
        const rankableVisible = records.filter(x => RANKABLE[x.status]);
        const rIdx = rankableVisible.findIndex(x => x.entry_number === r.entry_number);
        const upDisabled = (!SERVER_MODE || rIdx <= 0) ? 'disabled' : '';
        const downDisabled = (!SERVER_MODE || rIdx === rankableVisible.length - 1) ? 'disabled' : '';
        const rankTitle = rankSorted ? '' : ' title="Sort by Rank ascending to reorder"';
        const moveDisabledExtra = rankSorted ? '' : 'disabled';
        let rankCell;
        if (!isRankable) {
            rankCell = '<span class="rank-num" style="color:var(--muted)">N/A</span>';
        } else {
            const editable = SERVER_MODE ? 'editable' : '';
            const editTitle = SERVER_MODE ? ' title="Click to set an exact rank"' : '';
            rankCell = `<span class="rank-num ${editable}" data-rank-entry="${r.entry_number}" data-rank-val="${r.rank != null ? r.rank : ''}"${editTitle}>${r.rank != null ? r.rank : '—'}</span>
                    <button class="rank-btn" data-move="up" data-entry="${r.entry_number}" ${upDisabled || moveDisabledExtra}${rankTitle}>&#9650;</button>
                    <button class="rank-btn" data-move="down" data-entry="${r.entry_number}" ${downDisabled || moveDisabledExtra}${rankTitle}>&#9660;</button>`;
        }
        return `
            <tr>
                <td class="rank-cell">${rankCell}</td>
                <td class="cell-sm">#${r.entry_number}</td>
                <td class="title-cell">${escapeHtml(r.role || '')}</td>
                <td class="company-cell">${escapeHtml(r.company || '—')} ${industryTags(r.industries)}</td>
                <td class="cell-sm">${escapeHtml(r.tier || '—')}</td>
                <td>
                    <select class="tracker-status" data-entry="${r.entry_number}" data-status="${escapeAttr(r.status)}"${dropdownDisabled}>
                        ${statusOptions}
                    </select>
                </td>
                <td class="files-cell">${filesHtml}</td>
                <td class="cell-sm">${escapeHtml(r.last_updated || '—')}</td>
                <td class="cell-sm">${escapeHtml(r.score || '—')}</td>
                <td>${applyHtml}</td>
                <td class="author-cell">
                    <button class="btn btn-author" data-author-entry="${r.entry_number}" data-author-mode="cv-freeform"${r.apply_url ? '' : ' disabled'}>CV+CL (quick)</button>
                    <button class="btn btn-author-full" data-author-entry="${r.entry_number}" data-author-mode="apply"${r.apply_url ? '' : ' disabled'}>CV+CL (full)</button>
                </td>
                <td><input type="text" class="todo-input" data-todo-entry="${r.entry_number}" value="${escapeHtml(r.todo || '')}" placeholder="Add todo..."></td>
                <td class="note-cell">${escapeHtml(r.note || r.next_step || '')}</td>
            </tr>
        `;
    }).join('');

    tbody.querySelectorAll('select.tracker-status').forEach(sel => {
        sel.addEventListener('change', () => onStatusChange(sel));
    });
    tbody.querySelectorAll('[data-author-entry]').forEach(btn => {
        btn.addEventListener('click', () => startAuthorSession(btn));
    });
    tbody.querySelectorAll('[data-move]').forEach(btn => {
        btn.addEventListener('click', () => moveRank(btn));
    });
    tbody.querySelectorAll('.rank-num.editable').forEach(span => {
        span.addEventListener('click', () => beginRankEdit(span));
    });
    tbody.querySelectorAll('[data-todo-entry]').forEach(inp => {
        inp.addEventListener('blur', () => saveTodo(inp));
        inp.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') { e.preventDefault(); inp.blur(); }
            if (e.key === 'Escape') { inp.value = inp.dataset.originalValue || ''; inp.blur(); }
        });
        inp.addEventListener('focus', () => {
            inp.dataset.originalValue = inp.value;
            inp.classList.remove('saved', 'failed');
        });
    });
}

async function saveTodo(inp) {
    const entry = parseInt(inp.dataset.todoEntry, 10);
    const newValue = inp.value.trim();
    const original = inp.dataset.originalValue ?? '';
    if (newValue === original) return;
    if (!SERVER_MODE) {
        inp.classList.add('failed');
        showToast('Server not running — Todo not saved.');
        return;
    }
    inp.classList.remove('saved', 'failed');
    inp.classList.add('saving');
    try {
        const r = await fetch('/api/tracker/' + entry, {
            method: 'PATCH',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({todo: newValue})
        });
        const data = await r.json();
        inp.classList.remove('saving');
        if (r.ok && data.ok) {
            inp.classList.add('saved');
            const idx = TRACKER_DATA.records.findIndex(x => x.entry_number === entry);
            if (idx >= 0) TRACKER_DATA.records[idx] = data.record;
            setTimeout(() => inp.classList.remove('saved'), 1200);
        } else {
            inp.classList.add('failed');
            showToast('Todo save failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
        }
    } catch (e) {
        inp.classList.remove('saving');
        inp.classList.add('failed');
        showToast('Server unreachable.');
    }
}

async function startAuthorSession(btn) {
    if (!SERVER_MODE) {
        showToast('Start the local server to enable Author buttons.');
        return;
    }
    const entry = parseInt(btn.dataset.authorEntry, 10);
    const mode = btn.dataset.authorMode;
    const originalLabel = btn.textContent;
    btn.disabled = true;
    btn.textContent = '...';
    try {
        const r = await fetch('/api/start-cv-session', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({entry_number: entry, mode: mode})
        });
        const data = await r.json();
        if (r.ok && data.ok) {
            showToast('Opened a terminal session for #' + entry + '. Continue the conversation in your agent CLI.');
            btn.textContent = originalLabel;
            btn.disabled = false;
        } else {
            showToast('Failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
            btn.textContent = originalLabel;
            btn.disabled = false;
        }
    } catch (e) {
        showToast('Server unreachable.');
        btn.textContent = originalLabel;
        btn.disabled = false;
    }
}

async function loadStats() {
    if (!SERVER_MODE) {
        document.getElementById('stats-banner').classList.remove('hidden');
        document.getElementById('stats-content').classList.add('hidden');
        return;
    }
    try {
        const r = await fetch('/api/tracker/stats');
        if (!r.ok) throw new Error('HTTP ' + r.status);
        const s = await r.json();
        renderStats(s);
    } catch (e) {
        document.getElementById('stats-banner').classList.remove('hidden');
        document.getElementById('stats-banner').textContent = 'Stats load failed: ' + e.message;
    }
}

function renderStats(s) {
    // Outcomes
    const o = s.outcomes;
    const outcomes = [
        {label: 'Total records', num: o.total},
        {label: 'Submitted', num: o.ever_submitted, sub: 'rate ' + Math.round(s.outcomes.submission_rate * 100) + '%'},
        {label: 'Interview', num: o.ever_interview, sub: 'of submitted ' + Math.round(s.outcomes.interview_rate_of_submitted * 100) + '%'},
        {label: 'Lost (after submission)', num: o.lost_after_submission},
        {label: 'Closed before submitting', num: o.closed_before_submission},
        {label: 'Closed after submission', num: o.closed_after_submission},
    ];
    document.getElementById('outcome-grid').innerHTML = outcomes.map(c =>
        `<div class="outcome-card"><div class="num">${c.num}</div><div class="label">${escapeHtml(c.label)}</div>${c.sub ? '<div class="sub">' + escapeHtml(c.sub) + '</div>' : ''}</div>`
    ).join('');

    // Funnel
    const stages = ['Pipeline', 'Review', 'Reviewed', 'Submitted', 'Interview'];
    const terminals = ['Offer', 'Closed', 'Lost'];
    const ever = s.funnel.ever_reached;
    const maxN = Math.max(1, ...stages.concat(terminals).map(k => ever[k] || 0));
    const happyTransitions = s.happy_path || [];
    let funnelHtml = '';
    for (let i = 0; i < stages.length; i++) {
        const k = stages[i];
        const count = ever[k] || 0;
        const pct = (count / maxN * 100).toFixed(0);
        funnelHtml += `
            <div class="funnel-row">
                <div class="funnel-label">${k}</div>
                <div class="funnel-bar-wrap"><div class="funnel-bar ${k}" style="width:${pct}%"></div></div>
                <div class="funnel-count">${count}</div>
            </div>`;
        if (i < stages.length - 1) {
            const next = stages[i + 1];
            const nextCount = ever[next] || 0;
            const conv = count > 0 ? Math.round(nextCount / count * 100) : 0;
            funnelHtml += `<div class="funnel-arrow">↓ ${conv}% (${nextCount} of ${count})</div>`;
        }
    }
    funnelHtml += '<div style="height: 12px"></div>';
    for (const k of terminals) {
        const count = ever[k] || 0;
        const pct = (count / maxN * 100).toFixed(0);
        funnelHtml += `
            <div class="funnel-row">
                <div class="funnel-label">${k}</div>
                <div class="funnel-bar-wrap"><div class="funnel-bar ${k}" style="width:${pct}%"></div></div>
                <div class="funnel-count">${count}</div>
            </div>`;
    }
    document.getElementById('funnel-list').innerHTML = funnelHtml;
    document.getElementById('funnel-note').textContent =
        s.notes.partial_history_records + ' of ' + (s.notes.partial_history_records + s.notes.history_complete_records) +
        ' records were migrated and have partial history — their pre-migration transitions are unknown.';

    // Durations
    const durations = s.stage_durations_days;
    const transitions = s.happy_path || Object.keys(durations);
    document.getElementById('duration-tbody').innerHTML = transitions.map(t => {
        const d = durations[t] || {};
        const fmt = v => v === null || v === undefined ? '—' : v.toFixed(1);
        return `<tr>
            <td>${escapeHtml(t)}</td>
            <td class="num">${fmt(d.median)}</td>
            <td class="num">${fmt(d.p25)}</td>
            <td class="num">${fmt(d.p75)}</td>
            <td class="num">${fmt(d.min)}</td>
            <td class="num">${fmt(d.max)}</td>
            <td class="num">${d.n || 0}</td>
        </tr>`;
    }).join('');

    // Aging
    document.getElementById('aging-tbody').innerHTML = s.aging.map(a => {
        return `<tr class="aging-row ${a.over_threshold ? 'over' : ''}">
            <td>#${a.entry_number}</td>
            <td>${escapeHtml(a.role || '')}</td>
            <td>${escapeHtml(a.company || '—')}</td>
            <td><span class="tracker-status" data-status="${escapeAttr(a.status)}" style="cursor:default">${escapeHtml(a.status)}</span></td>
            <td class="num">${a.days_in_stage}</td>
            <td class="num">${a.threshold}</td>
        </tr>`;
    }).join('');
}

function fileLink(path, label) {
    if (!path) return '<span class="file-missing">' + label + '</span>';
    const href = path.startsWith('/') || path.startsWith('http') ? path : '/' + path;
    return '<a href="' + escapeHtml(href) + '" target="_blank" rel="noopener">' + label + '</a>';
}

function renderFilesCell(r) {
    const hasCv = r.cv_docx || r.cv_pdf;
    const hasCl = r.cl_docx || r.cl_pdf;
    if (!hasCv && !hasCl) {
        return '<span class="file-missing">—</span>';
    }
    const cvRow = '<div class="file-row"><span class="file-label">CV</span>' +
        fileLink(r.cv_docx, 'docx') + '<span class="file-sep">·</span>' + fileLink(r.cv_pdf, 'pdf') + '</div>';
    const clRow = '<div class="file-row"><span class="file-label">CL</span>' +
        fileLink(r.cl_docx, 'docx') + '<span class="file-sep">·</span>' + fileLink(r.cl_pdf, 'pdf') + '</div>';
    return cvRow + clRow;
}

async function moveRank(btn) {
    if (!SERVER_MODE) return;
    const RANKABLE = {Pipeline:1, Review:1, Reviewed:1};
    const entry = parseInt(btn.dataset.entry, 10);
    const dir = btn.dataset.move;  // 'up' or 'down'
    // Neighbour lookup is within the rankable, currently-visible subset only.
    const rankable = TRACKER_VISIBLE.filter(x => RANKABLE[x.status]);
    const idx = rankable.findIndex(x => x.entry_number === entry);
    if (idx < 0) return;
    const neighborIdx = dir === 'up' ? idx - 1 : idx + 1;
    if (neighborIdx < 0 || neighborIdx >= rankable.length) return;
    const neighbor = rankable[neighborIdx];
    // disable both buttons during the request
    document.querySelectorAll('[data-move]').forEach(b => b.disabled = true);
    try {
        const r = await fetch('/api/tracker/swap-rank', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({entry_a: entry, entry_b: neighbor.entry_number})
        });
        const data = await r.json();
        if (r.ok && data.ok) {
            await loadTracker();  // re-fetch normalized ranks and re-render
        } else {
            showToast('Reorder failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
            renderTracker();
        }
    } catch (e) {
        showToast('Server unreachable.');
        renderTracker();
    }
}

function beginRankEdit(span) {
    if (!SERVER_MODE) return;
    const entry = parseInt(span.dataset.rankEntry, 10);
    const current = span.dataset.rankVal;
    const input = document.createElement('input');
    input.type = 'number';
    input.min = '1';
    input.value = current;
    input.className = 'rank-edit';
    span.replaceWith(input);
    input.focus();
    input.select();
    let done = false;
    const finish = (commit) => {
        if (done) return;
        done = true;
        if (commit) {
            const val = parseInt(input.value, 10);
            if (!isNaN(val) && val >= 1 && String(val) !== current) {
                commitRankEdit(entry, val);
                return;  // re-render happens after the request
            }
        }
        renderTracker();  // restore the span unchanged
    };
    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { e.preventDefault(); finish(true); }
        if (e.key === 'Escape') { e.preventDefault(); finish(false); }
    });
    input.addEventListener('blur', () => finish(true));
}

async function commitRankEdit(entry, rank) {
    try {
        const r = await fetch('/api/tracker/set-rank', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({entry_number: entry, rank: rank})
        });
        const data = await r.json();
        if (r.ok && data.ok) {
            showToast('#' + entry + ' moved to rank ' + data.rank + '.');
            await loadTracker();
        } else {
            showToast('Set rank failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
            renderTracker();
        }
    } catch (e) {
        showToast('Server unreachable.');
        renderTracker();
    }
}

async function onStatusChange(sel) {
    if (!SERVER_MODE) return;
    const entry = parseInt(sel.dataset.entry, 10);
    const newStatus = sel.value;
    const oldStatus = sel.dataset.status;
    sel.disabled = true;
    try {
        const r = await fetch('/api/tracker/' + entry, {
            method: 'PATCH',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({status: newStatus})
        });
        const data = await r.json();
        if (r.ok && data.ok) {
            sel.dataset.status = newStatus;
            sel.setAttribute('data-status', newStatus);
            showToast('#' + entry + ' moved to <strong>' + escapeHtml(newStatus) + '</strong>.');
            const idx = TRACKER_DATA.records.findIndex(x => x.entry_number === entry);
            if (idx >= 0) TRACKER_DATA.records[idx] = data.record;
            renderTracker();
        } else {
            sel.value = oldStatus;
            showToast('Status update failed: ' + escapeHtml(data.reason || ('HTTP ' + r.status)));
        }
    } catch (e) {
        sel.value = oldStatus;
        showToast('Server unreachable.');
    } finally {
        sel.disabled = false;
    }
}

function renderSankey() {
    const host = document.getElementById('sankey');
    if (!host) return;
    const recs = (TRACKER_DATA.records || []);
    if (!recs.length) {
        host.innerHTML = '<div class="sankey-empty">No tracked applications yet. Track a role to see the pipeline flow.</div>';
        return;
    }
    const STAGES = ['Pipeline', 'Review', 'Submitted', 'Interview'];
    const IDX = { Pipeline: 0, Review: 1, Reviewed: 1, Submitted: 2, Interview: 3 };
    const reachedCount = [0, 0, 0, 0];
    const exits = [
        { Offer: 0, Open: 0, Closed: 0, Lost: 0 }, { Offer: 0, Open: 0, Closed: 0, Lost: 0 },
        { Offer: 0, Open: 0, Closed: 0, Lost: 0 }, { Offer: 0, Open: 0, Closed: 0, Lost: 0 }
    ];
    recs.forEach(function (r) {
        const touched = {};
        (r.history || []).forEach(function (e) {
            if (e.event === 'status_changed') {
                if (e.from != null) touched[e.from] = 1;
                if (e.to != null) touched[e.to] = 1;
            }
        });
        if (r.status) touched[r.status] = 1;
        let reached = -1;
        Object.keys(touched).forEach(function (s) {
            if (IDX[s] !== undefined) reached = Math.max(reached, IDX[s]);
        });
        if (reached < 0) reached = 0;
        const outcome = r.status === 'Offer' ? 'Offer' : r.status === 'Closed' ? 'Closed' : r.status === 'Lost' ? 'Lost' : 'Open';
        for (let i = 0; i <= reached; i++) reachedCount[i]++;
        exits[reached][outcome]++;
    });
    const total = recs.length;
    const W = Math.max(host.clientWidth || 900, 680);
    const H = 420, padX = 8, padTop = 48, padBot = 16, nodeW = 13, gap = 8;
    const colGap = (W - padX * 2 - nodeW - 78) / 4;
    const usable = H - padTop - padBot;
    const unit = usable / total;
    const COLOR = { Offer: '#b8860b', Open: 'var(--ok)', Closed: 'var(--empty)', Lost: 'var(--fail)', stage: 'var(--accent)' };
    const stageNode = STAGES.map(function (s, i) {
        const h = reachedCount[i] * unit;
        return { x: padX + i * colGap, y: padTop + (usable - h) / 2, h: h, val: reachedCount[i], outOff: 0, inOff: 0 };
    });
    const OUT = ['Offer', 'Open', 'Lost', 'Closed'];
    const outTotals = { Offer: 0, Open: 0, Closed: 0, Lost: 0 };
    for (let i = 0; i < 4; i++) OUT.forEach(function (o) { outTotals[o] += exits[i][o]; });
    let oy = padTop + (usable - (total * unit + gap * 3)) / 2;
    const outNode = {};
    OUT.forEach(function (o) {
        const h = outTotals[o] * unit;
        outNode[o] = { x: padX + 4 * colGap, y: oy, h: h, val: outTotals[o], inOff: 0 };
        oy += h + gap;
    });
    function ribbon(x1, sy, x2, ty, thick, fill, op) {
        const xm = (x1 + x2) / 2;
        return '<path d="M ' + x1 + ' ' + sy + ' C ' + xm + ' ' + sy + ' ' + xm + ' ' + ty + ' ' + x2 + ' ' + ty +
            ' L ' + x2 + ' ' + (ty + thick) + ' C ' + xm + ' ' + (ty + thick) + ' ' + xm + ' ' + (sy + thick) +
            ' ' + x1 + ' ' + (sy + thick) + ' Z" fill="' + fill + '" opacity="' + op + '"/>';
    }
    const parts = ['<svg viewBox="0 0 ' + W + ' ' + H + '" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Pipeline flow Sankey">'];
    // Source-band order at each stage: the forward flow on top — advance to the next
    // stage first, then the Offer exit, then Open, then Lost, then Closed.
    const SRC_ORDER = { advance: -2, Offer: -1, Open: 0, Lost: 2, Closed: 3 };
    const links = [];
    for (let i = 0; i < 4; i++) {
        const sn = stageNode[i];
        if (i < 3 && reachedCount[i + 1] > 0) {
            links.push({ src: sn, tgt: stageNode[i + 1], v: reachedCount[i + 1], color: COLOR.stage, op: 0.28, sk: SRC_ORDER.advance });
        }
        OUT.forEach(function (o) {
            if (exits[i][o] > 0) links.push({ src: sn, tgt: outNode[o], v: exits[i][o], color: COLOR[o], op: 0.5, sk: SRC_ORDER[o] });
        });
    }
    const groupBy = function (keyFn) {
        const m = new Map();
        links.forEach(function (l) { const k = keyFn(l); if (!m.has(k)) m.set(k, []); m.get(k).push(l); });
        return m;
    };
    groupBy(function (l) { return l.src; }).forEach(function (arr) {
        arr.sort(function (a, b) { return a.sk - b.sk; });
        let off = 0;
        arr.forEach(function (l) { l.sy = l.src.y + off; off += l.v * unit; });
    });
    groupBy(function (l) { return l.tgt; }).forEach(function (arr) {
        // For the outcome nodes, order incoming ribbons so the deeper-stage source
        // is on top (e.g. Interview above Submitted, Review above Pipeline).
        const t = arr.length > 0 ? arr[0].tgt : null;
        const reverseTgt = t === outNode['Offer'] || t === outNode['Open'] || t === outNode['Lost'] || t === outNode['Closed'];
        arr.sort(function (a, b) { return reverseTgt ? (b.src.y - a.src.y) : (a.src.y - b.src.y); });
        let off = 0;
        arr.forEach(function (l) { l.ty = l.tgt.y + off; off += l.v * unit; });
    });
    links.forEach(function (l) {
        parts.push(ribbon(l.src.x + nodeW, l.sy, l.tgt.x, l.ty, l.v * unit, l.color, l.op));
    });
    const pct = function (v) { return total > 0 ? Math.round(v / total * 100) + '%' : '0%'; };
    stageNode.forEach(function (sn, i) {
        parts.push('<rect x="' + sn.x + '" y="' + sn.y + '" width="' + nodeW + '" height="' + Math.max(sn.h, 1) + '" rx="2" fill="' + COLOR.stage + '" stroke="#ffffff" stroke-width="1.5"/>');
        parts.push('<text class="sankey-node-label" x="' + sn.x + '" y="' + (sn.y - 32) + '" fill="var(--text)">' + STAGES[i] + '</text>');
        parts.push('<text class="sankey-node-val" x="' + sn.x + '" y="' + (sn.y - 19) + '" fill="var(--muted)">' + sn.val + ' · ' + pct(sn.val) + ' of all</text>');
        if (i > 0) {
            const prev = stageNode[i - 1].val;
            const step = prev > 0 ? Math.round(sn.val / prev * 100) + '%' : '0%';
            parts.push('<text class="sankey-node-val" x="' + sn.x + '" y="' + (sn.y - 6) + '" fill="var(--muted)">' + step + ' of ' + STAGES[i - 1] + '</text>');
        }
    });
    OUT.forEach(function (o) {
        const tn = outNode[o];
        if (tn.val <= 0 && o !== 'Offer') return;
        parts.push('<rect x="' + tn.x + '" y="' + tn.y + '" width="' + nodeW + '" height="' + Math.max(tn.h, 1) + '" rx="2" fill="' + COLOR[o] + '"/>');
        parts.push('<text class="sankey-node-label" x="' + (tn.x + nodeW + 6) + '" y="' + (tn.y + 12) + '" fill="var(--text)">' + o + '</text>');
        parts.push('<text class="sankey-node-val" x="' + (tn.x + nodeW + 6) + '" y="' + (tn.y + 26) + '" fill="var(--muted)">' + tn.val + ' · ' + pct(tn.val) + '</text>');
    });
    parts.push('</svg>');
    host.innerHTML = parts.join('');
}

let _sankeyResizeTimer = null;
window.addEventListener('resize', function () {
    if (state.activeTab !== 'sources') return;
    clearTimeout(_sankeyResizeTimer);
    _sankeyResizeTimer = setTimeout(renderSankey, 150);
});

function renderSources() {
    const sources = sortSources(SCAN_DATA.sources || []);
    const tbody = document.getElementById('sources-tbody');
    tbody.innerHTML = sources.map(s => `
        <tr>
            <td class="title-cell">${escapeHtml(s.name)}</td>
            <td><span class="tag ${escapeAttr(s.type)}">${escapeHtml(typeLabel(s.type))}</span></td>
            <td class="status-${escapeAttr(s.status)}">${escapeHtml(s.status)}</td>
            <td class="cell-sm">${s.jobs_returned || 0}</td>
            <td class="cell-sm">${s.jobs_qualified || 0}</td>
            <td class="cell-sm">${escapeHtml(s.last_fetched || SCAN_DATA.scan_timestamp || '')}</td>
            <td class="cell-sm">${escapeHtml(s.endpoint || '')}${searchLinks(s)}</td>
        </tr>
    `).join('');
}

function searchLinks(s) {
    // A manual source is one the scanner cannot read, usually because the board
    // needs a login. The scanner records the searches it would have run in
    // `search_urls`, so the row hands them over as links to open by hand.
    const urls = (s.status === 'manual' && s.search_urls) ? s.search_urls : [];
    if (!urls.length) return '';
    const links = urls.map((u, i) => '<a href="' + escapeHtml(u) + '" target="_blank" rel="noopener">Search'
        + (urls.length > 1 ? ' ' + (i + 1) : '') + '</a>').join('');
    return '<div class="search-links">' + links + '</div>';
}

function typeLabel(t) {
    // source_type is config-driven (see config/sources.yaml `category`), so
    // beyond the two literal values the scanner itself emits, any other slug
    // is humanized on the fly rather than hardcoded here.
    const map = { 'employer': 'Employer', 'aggregator': 'Aggregator' };
    if (map[t]) return map[t];
    if (!t) return 'Employer';
    return t.replace(/[-_]+/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
}

function industryClass(ind) {
    return 'ind-' + (ind || 'Other').replace(/[^A-Za-z0-9]/g, '');
}

function industryTags(industries) {
    const list = (industries && industries.length) ? industries : ['Other'];
    return list.map(i => `<span class="tag ind ${industryClass(i)}">${escapeHtml(i)}</span>`).join('');
}

function copyToClipboard(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).catch(() => fallbackCopy(text));
    } else {
        fallbackCopy(text);
    }
}

function fallbackCopy(text) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand('copy'); } catch (e) {}
    document.body.removeChild(ta);
}

let toastTimer = null;
function showToast(html) {
    const toast = document.getElementById('toast');
    toast.innerHTML = html;
    toast.classList.add('visible');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove('visible'), 4000);
}

function escapeHtml(s) {
    if (s === null || s === undefined) return '';
    return String(s).replace(/[&<>"']/g, c => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
}
function escapeAttr(s) { return escapeHtml(s).replace(/[^a-z0-9-]/gi, ''); }

init();
</script>
</body>
</html>
"""


def _humanize_slug(value: str) -> str:
    """'public-sector' -> 'Public Sector'. Used for source_type, which is a
    free-text `category` slug from config/sources.yaml (see its docstring),
    not a fixed enum, so labels are derived rather than hardcoded."""
    words = value.replace("-", " ").replace("_", " ").split()
    return " ".join(w[:1].upper() + w[1:] for w in words) or value


def _distinct_values(records: list[dict], key: str, default: str = "") -> set[str]:
    """Distinct values of `key` across a list of dicts. `key` may hold a
    scalar (source_type) or a list (industries). A record with no value at
    all contributes `default` when given, mirroring the dashboard's own
    client-side fallback (job.industries || ['Other'])."""
    values: set[str] = set()
    for record in records:
        raw = record.get(key)
        if isinstance(raw, list):
            if raw:
                values.update(str(v) for v in raw if v)
            elif default:
                values.add(default)
        elif raw:
            values.add(str(raw))
        elif default:
            values.add(default)
    return values


def _chip_row_html(attr: str, filter_name: str, values: list[str],
                    label_fn=lambda v: v) -> str:
    """Render one row of filter chips. Returns '' (an empty group) when
    there is nothing to filter on yet, e.g. a fresh install with no scan."""
    if not values:
        return ""
    return "\n".join(
        f'            <span class="chip" data-{attr}="{filter_name}" '
        f'data-value="{escape_html(v)}">{escape_html(label_fn(v))}</span>'
        for v in values
    )


# The scanner falls back to these labels when a job's location matches no
# location term, so they belong at the end of a chip row rather than in
# alphabetical order among real values.
_CATCH_ALL_VALUES = ("Other", "Unknown")


def _ordered_values(values: set[str]) -> list[str]:
    """Alphabetical, with the scanner's catch-all labels pushed to the end."""
    trailing = [v for v in _CATCH_ALL_VALUES if v in values]
    return sorted(values - set(trailing)) + trailing


def _build_filter_chips(scan: dict, tracker: dict) -> dict:
    """Every chip row is generated from the data actually present, never
    hardcoded, which is what let stale chips like 'Acme Corp' or 'Legacy Banks'
    ship in the first place. All four rows are user-configurable in effect:
    source_type comes from the employer `category` field or the literal
    'aggregator', industries from the employer `industries` list, and region
    and role_family from the `location_terms` and `title_terms` the user set
    in config/keywords.yaml."""
    jobs = scan.get("jobs") or []
    tracker_records = tracker.get("records") or []

    type_values = sorted(_distinct_values(jobs, "source_type"))
    type_chips = _chip_row_html("filter", "type", type_values, _humanize_slug)

    region_values = _ordered_values(_distinct_values(jobs, "region"))
    family_values = _ordered_values(_distinct_values(jobs, "role_family"))

    industries = _distinct_values(jobs, "industries", default="Other")
    industries |= _distinct_values(tracker_records, "industries", default="Other")
    industries.add("Other")
    industry_values = sorted(industries - {"Other"}) + ["Other"]

    return {
        "type_chips": type_chips,
        "region_chips": _chip_row_html("filter", "region", region_values),
        "family_chips": _chip_row_html("filter", "family", family_values),
        "jobs_industry_chips": _chip_row_html("filter", "industry", industry_values),
        "tracker_industry_chips": _chip_row_html("tfilter", "industry", industry_values),
    }


def render(scan: dict, tracker: dict, dismissed: dict) -> str:
    last_scan = scan.get("scan_timestamp") or "No scan yet"
    if last_scan and last_scan != "No scan yet":
        try:
            dt = datetime.fromisoformat(last_scan.replace("Z", "+00:00"))
            last_scan = dt.strftime("%Y-%m-%d %H:%M UTC")
        except (ValueError, AttributeError):
            pass

    # "Board Title" in config/profile.md names the board. Fall back to the
    # generic title when there is no profile yet, so a first run still renders.
    board_title = config.load_profile().get("board_title") or "Job Board"

    chips = _build_filter_chips(scan, tracker)

    html = HTML_TEMPLATE
    html = html.replace("__BOARD_TITLE__", escape_html(board_title))
    html = html.replace("__LAST_SCAN__", last_scan)
    html = html.replace("__TYPE_CHIPS__", chips["type_chips"])
    html = html.replace("__REGION_CHIPS__", chips["region_chips"])
    html = html.replace("__FAMILY_CHIPS__", chips["family_chips"])
    html = html.replace("__JOBS_INDUSTRY_CHIPS__", chips["jobs_industry_chips"])
    html = html.replace("__TRACKER_INDUSTRY_CHIPS__", chips["tracker_industry_chips"])
    html = html.replace("__SCAN_DATA__", json.dumps(scan, ensure_ascii=False, default=str))
    html = html.replace("__TRACKER_DATA__", json.dumps(tracker, ensure_ascii=False, default=str))
    html = html.replace("__DISMISSED_DATA__", json.dumps(dismissed, ensure_ascii=False, default=str))
    html = html.replace("__API_BASE__", config.API_BASE)
    html = html.replace("__API_BASE_JSON__", json.dumps(config.API_BASE))
    html = html.replace("__AGENT_CLI_JSON__", json.dumps(config.AGENT_CLI))
    return html


def main() -> int:
    # The `is_new` flag on each job comes from the scanner, which compares the
    # fresh results against the previous scan before overwriting it. The
    # dashboard must not recompute it: by the time this runs the scanner has
    # already archived the current scan, so any recomputation here compares the
    # scan to itself and finds nothing new.
    scan = load_scan()
    tracker = config.load_tracker()
    dismissed = load_dismissed()

    html = render(scan, tracker, dismissed)
    config.DASHBOARD_PATH.write_text(html, encoding="utf-8")

    print(f"Wrote {config.DASHBOARD_PATH}")
    print(f"  Jobs: {len(scan.get('jobs', []))}")
    print(f"  New since last scan: {sum(1 for j in scan.get('jobs', []) if j.get('is_new'))}")
    print(f"  Sources scanned: {scan.get('sources_succeeded', 0)} of {scan.get('sources_attempted', 0)}")
    print(f"  Tracked applications: {len(tracker.get('records', []))}")
    print(f"  Dismissed jobs: {len(dismissed.get('dismissed', []))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

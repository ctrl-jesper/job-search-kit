"""Deterministic job scanner.

Reads the employers and job boards listed in config/sources.yaml, scores every
vacancy against the rules in config/keywords.yaml, removes anything already in
the tracker or on the dismissed list, and writes the survivors to
data/latest_scan.json for the dashboard to render.

There is no language model anywhere in this file. Scoring is arithmetic over
keyword matches, so the same input always produces the same output and any job
on your board can be traced back to the rule that put it there.

Run it:
    python3 app/scanner.py              # full scan
    python3 app/scanner.py --dry-run    # check the config, touch no network

Design notes for anyone editing this:

  * One dead source must never kill a scan. Every fetch is wrapped, and a
    failure is recorded in the output rather than raised, so the dashboard can
    show you that (say) Trustpilot was unreachable while still listing the
    other seven employers.
  * A board that cannot be read honestly is marked `manual` and contributes a
    search link, not a silent zero. Reporting "0 jobs found" for a board that
    was never actually readable is worse than saying so.
  * All network access goes through http_get_json and http_get_text. Tests
    replace those two functions and never touch the network.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from html import unescape
from pathlib import Path
from urllib.parse import quote_plus, urlsplit

# Allow both `python3 app/scanner.py` and `from app import scanner`.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config

# A browser-like User-Agent. Several job boards return an error page to the
# default python-requests agent.
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

DEFAULT_TIMEOUT_SECONDS = 25
DEFAULT_MAX_JOBS_PER_SOURCE = 400
DEFAULT_DELAY_BETWEEN_REQUESTS = 0.5

SUPPORTED_ATS = ("greenhouse", "lever", "ashby", "smartrecruiters")
SUPPORTED_PARSERS = ("jobindex",)


class SourceError(Exception):
    """A single source could not be read. Recorded in the scan, never fatal."""


class ConfigError(Exception):
    """The user's configuration is missing or unusable. Fatal, with advice."""


# ---------------------------------------------------------------- network ----

def _request(url: str, timeout: int):
    """Single point of contact with the network. Returns a requests.Response."""
    import requests  # imported here so --dry-run works without it installed

    return requests.get(
        url,
        timeout=timeout,
        headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
    )


def http_get_json(url: str, timeout: int = DEFAULT_TIMEOUT_SECONDS):
    """Fetch a URL and parse it as JSON. Tests monkeypatch this function."""
    try:
        response = _request(url, timeout)
    except Exception as exc:
        raise SourceError(f"Request to {url} failed: {exc}") from exc
    if response.status_code != 200:
        raise SourceError(f"{url} returned HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError as exc:
        raise SourceError(f"{url} did not return valid JSON: {exc}") from exc


def http_get_text(url: str, timeout: int = DEFAULT_TIMEOUT_SECONDS) -> str:
    """Fetch a URL as text. Tests monkeypatch this function."""
    try:
        response = _request(url, timeout)
    except Exception as exc:
        raise SourceError(f"Request to {url} failed: {exc}") from exc
    if response.status_code != 200:
        raise SourceError(f"{url} returned HTTP {response.status_code}")
    return response.text


# ------------------------------------------------------------- ATS readers ---
# Each reader turns one employer's ATS response into a list of plain dicts with
# the same seven keys, so everything downstream can ignore which ATS it came
# from: source_job_id, title, company, location, url, posted, deadline.

def _iso_date(value) -> str:
    """Best-effort date-only string. Returns '' when the input is unusable."""
    if value in (None, ""):
        return ""
    if isinstance(value, (int, float)):  # Lever uses epoch milliseconds
        try:
            return datetime.fromtimestamp(value / 1000, timezone.utc).strftime("%Y-%m-%d")
        except (ValueError, OSError, OverflowError):
            return ""
    text = str(value)
    match = re.match(r"(\d{4}-\d{2}-\d{2})", text)
    return match.group(1) if match else ""


def greenhouse_endpoint(token: str) -> str:
    return f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"


def read_greenhouse(employer: dict, timeout: int, max_jobs: int) -> list[dict]:
    token = employer["board_token"]
    payload = http_get_json(greenhouse_endpoint(token), timeout)
    raw_jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if raw_jobs is None:
        raise SourceError(
            f"Greenhouse board '{token}' returned no 'jobs' key. "
            "Check the board token in config/sources.yaml."
        )
    jobs = []
    for raw in raw_jobs[:max_jobs]:
        location = (raw.get("location") or {}).get("name", "")
        jobs.append({
            "source_job_id": str(raw.get("id", "")),
            "title": (raw.get("title") or "").strip(),
            "company": employer["name"],
            "location": location,
            "url": raw.get("absolute_url", ""),
            "posted": _iso_date(raw.get("first_published") or raw.get("updated_at")),
            "deadline": _iso_date(raw.get("application_deadline")) or "Rolling",
        })
    return jobs


def lever_endpoint(token: str, region: str = "") -> str:
    # Lever runs a separate EU-hosted service for customers with European data
    # residency. Their board URL is jobs.eu.lever.co instead of jobs.lever.co.
    host = "api.eu.lever.co" if str(region).lower() == "eu" else "api.lever.co"
    return f"https://{host}/v0/postings/{token}?mode=json"


def read_lever(employer: dict, timeout: int, max_jobs: int) -> list[dict]:
    token = employer["board_token"]
    payload = http_get_json(lever_endpoint(token, employer.get("region", "")), timeout)
    if not isinstance(payload, list):
        raise SourceError(
            f"Lever board '{token}' returned {type(payload).__name__}, expected a list. "
            "If this company is on Lever's EU service, add `region: eu` in config/sources.yaml."
        )
    jobs = []
    for raw in payload[:max_jobs]:
        categories = raw.get("categories") or {}
        places = categories.get("allLocations") or []
        if not places and categories.get("location"):
            places = [categories["location"]]
        location = ", ".join(str(p) for p in places if p)
        if raw.get("workplaceType") == "remote":
            location = f"{location}, Remote".lstrip(", ")
        jobs.append({
            "source_job_id": str(raw.get("id", "")),
            "title": (raw.get("text") or "").strip(),
            "company": employer["name"],
            "location": location,
            "url": raw.get("hostedUrl") or raw.get("applyUrl", ""),
            "posted": _iso_date(raw.get("createdAt")),
            "deadline": "Rolling",
        })
    return jobs


def ashby_endpoint(token: str) -> str:
    return f"https://api.ashbyhq.com/posting-api/job-board/{token}"


def read_ashby(employer: dict, timeout: int, max_jobs: int) -> list[dict]:
    token = employer["board_token"]
    payload = http_get_json(ashby_endpoint(token), timeout)
    raw_jobs = payload.get("jobs") if isinstance(payload, dict) else None
    if raw_jobs is None:
        raise SourceError(
            f"Ashby board '{token}' returned no 'jobs' key. "
            "Check the board token in config/sources.yaml."
        )
    jobs = []
    for raw in raw_jobs[:max_jobs]:
        if raw.get("isListed") is False:
            continue
        places = [raw.get("location") or ""]
        for extra in raw.get("secondaryLocations") or []:
            if isinstance(extra, dict) and extra.get("location"):
                places.append(extra["location"])
        if raw.get("isRemote"):
            places.append("Remote")
        jobs.append({
            "source_job_id": str(raw.get("id", "")),
            "title": (raw.get("title") or "").strip(),
            "company": employer["name"],
            "location": ", ".join(p for p in places if p),
            "url": raw.get("jobUrl") or raw.get("applyUrl", ""),
            "posted": _iso_date(raw.get("publishedAt")),
            "deadline": "Rolling",
        })
    return jobs


def smartrecruiters_endpoint(token: str, country: str = "", offset: int = 0,
                             limit: int = 100) -> str:
    url = (
        f"https://api.smartrecruiters.com/v1/companies/{token}/postings"
        f"?limit={limit}&offset={offset}"
    )
    if country:
        url += f"&country={country.lower()}"
    return url


def read_smartrecruiters(employer: dict, timeout: int, max_jobs: int) -> list[dict]:
    token = employer["board_token"]
    country = employer.get("country", "")
    page_size = 100
    jobs: list[dict] = []
    offset = 0
    while len(jobs) < max_jobs:
        payload = http_get_json(
            smartrecruiters_endpoint(token, country, offset, page_size), timeout
        )
        if not isinstance(payload, dict) or "content" not in payload:
            raise SourceError(
                f"SmartRecruiters company '{token}' returned no 'content' key. "
                "The token is case-sensitive; check it in config/sources.yaml."
            )
        page = payload.get("content") or []
        for raw in page:
            place = raw.get("location") or {}
            parts = [place.get("city", ""), (place.get("country") or "").upper()]
            location = ", ".join(p for p in parts if p)
            if place.get("remote"):
                location = f"{location}, Remote".lstrip(", ")
            job_id = str(raw.get("id", ""))
            jobs.append({
                "source_job_id": job_id,
                "title": (raw.get("name") or "").strip(),
                "company": employer["name"],
                "location": location,
                "url": f"https://jobs.smartrecruiters.com/{token}/{job_id}",
                "posted": _iso_date(raw.get("releasedDate")),
                "deadline": "Rolling",
            })
        total_found = payload.get("totalFound", len(jobs))
        offset += page_size
        if len(page) < page_size or offset >= total_found:
            break
    return jobs[:max_jobs]


ATS_READERS = {
    "greenhouse": read_greenhouse,
    "lever": read_lever,
    "ashby": read_ashby,
    "smartrecruiters": read_smartrecruiters,
}

ATS_ENDPOINT_LABELS = {
    "greenhouse": "Greenhouse API",
    "lever": "Lever API",
    "ashby": "Ashby API",
    "smartrecruiters": "SmartRecruiters API",
}


# ------------------------------------------------------- aggregator readers --

def build_search_url(url_template: str, query: str) -> str:
    """Substitute a search term into an aggregator URL template."""
    return url_template.replace("{query}", quote_plus(query))


# Jobindex renders each result inside `<div class="jobsearch-result">`. Within
# a result, the headline anchor carries the job URL and title, a toolbar anchor
# carries the employer, and a tracking attribute carries a stable Jobindex id.
_JOBINDEX_RESULT_SPLIT = '<div class="jobsearch-result">'
_JOBINDEX_TITLE_RE = re.compile(
    r"<h4[^>]*>\s*<a\s+href=\"([^\"]+)\"[^>]*>(.*?)</a>", re.IGNORECASE | re.DOTALL
)
_JOBINDEX_COMPANY_RE = re.compile(
    r"jix-toolbar-top__company\"?>\s*<a[^>]*>(.*?)</a>", re.IGNORECASE | re.DOTALL
)
_JOBINDEX_ID_RE = re.compile(r"data-click=\"/c\?t=(h\d+)", re.IGNORECASE)


def _strip_html(fragment: str) -> str:
    """Turn a snippet of markup into readable plain text."""
    text = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def parse_jobindex(html: str, source_name: str) -> list[dict]:
    """Read job results out of a Jobindex search page.

    Conservative on purpose. Anything the patterns cannot read is skipped
    rather than guessed at, so a layout change makes the source look empty
    instead of filling the board with rubbish.
    """
    # Part of the page arrives inside a JavaScript object, where the markup is
    # JSON-escaped. Undo that first so one set of patterns covers both halves.
    document = html.replace("\\/", "/").replace('\\"', '"').replace("\\n", "\n")
    jobs = []
    seen_ids = set()
    for block in document.split(_JOBINDEX_RESULT_SPLIT)[1:]:
        title_match = _JOBINDEX_TITLE_RE.search(block)
        if not title_match:
            continue
        url = unescape(title_match.group(1)).strip()
        title = _strip_html(title_match.group(2))
        if not url.startswith("http") or not title:
            continue
        id_match = _JOBINDEX_ID_RE.search(block)
        job_id = id_match.group(1) if id_match else url
        if job_id in seen_ids:
            continue
        seen_ids.add(job_id)
        company_match = _JOBINDEX_COMPANY_RE.search(block)
        jobs.append({
            "source_job_id": job_id,
            "title": title,
            "company": _strip_html(company_match.group(1)) if company_match else source_name,
            # Jobindex search results carry no structured location field.
            # Left empty on purpose; see `allow_unknown_location` in keywords.yaml.
            "location": "",
            "url": url,
            "posted": "",
            "deadline": "Rolling",
        })
    return jobs


AGGREGATOR_PARSERS = {"jobindex": parse_jobindex}


# ------------------------------------------------------------------ scoring --

def _term_pattern(term: str) -> re.Pattern:
    """Whole-word, case-insensitive match. Handles multi-word phrases."""
    return re.compile(r"(?<!\w)" + re.escape(str(term).strip()) + r"(?!\w)", re.IGNORECASE)


class ScoringRules:
    """The compiled form of keywords.yaml. Built once, reused for every job."""

    def __init__(self, keywords: dict):
        self.minimum_score = float(keywords.get("minimum_score", 0))
        self.title_terms = self._compile_weighted(keywords.get("title_terms"), "title_terms")
        self.seniority_terms = self._compile_weighted(
            keywords.get("seniority_terms"), "seniority_terms"
        )
        self.location_terms = self._compile_weighted(
            keywords.get("location_terms"), "location_terms"
        )
        self.exclude_terms = [
            (str(t), _term_pattern(t)) for t in (keywords.get("exclude_terms") or [])
        ]
        self.require_location_match = bool(keywords.get("require_location_match", True))
        self.allow_unknown_location = bool(keywords.get("allow_unknown_location", True))
        self.aggregator_queries = [
            str(q) for q in (keywords.get("aggregator_queries") or []) if str(q).strip()
        ]

    @staticmethod
    def _compile_weighted(mapping, field_name: str) -> list[tuple[str, float, re.Pattern]]:
        if not mapping:
            return []
        if not isinstance(mapping, dict):
            raise ConfigError(
                f"{config.KEYWORDS_PATH}: '{field_name}' must be a mapping of "
                f"`term: weight`, not a {type(mapping).__name__}."
            )
        compiled = []
        for term, weight in mapping.items():
            try:
                compiled.append((str(term), float(weight), _term_pattern(term)))
            except (TypeError, ValueError) as exc:
                raise ConfigError(
                    f"{config.KEYWORDS_PATH}: weight for '{term}' in '{field_name}' "
                    f"is not a number ({weight!r})."
                ) from exc
        return compiled


class ScoreResult:
    """Why a job was kept or dropped, and what the dashboard should show."""

    def __init__(self, kept: bool, score: float = 0.0, reason: str = "",
                 role_family: str = "", seniority: str = "", region: str = ""):
        self.kept = kept
        self.score = score
        self.reason = reason
        self.role_family = role_family
        self.seniority = seniority
        self.region = region


def score_job(job: dict, rules: ScoringRules) -> ScoreResult:
    """Score one job. Pure arithmetic over keyword matches, no side effects."""
    title = job.get("title") or ""
    location = job.get("location") or ""

    for term, pattern in rules.exclude_terms:
        if pattern.search(title):
            return ScoreResult(False, reason=f"excluded by term '{term}'")

    title_hits = [(term, weight) for term, weight, pattern in rules.title_terms
                  if pattern.search(title)]
    if not title_hits:
        return ScoreResult(False, reason="no title term matched")
    # Only the strongest title match counts, so overlapping phrases such as
    # "product manager" and "manager" cannot double-score the same job.
    best_title_term, best_title_weight = max(title_hits, key=lambda hit: hit[1])

    seniority_hits = [(term, weight) for term, weight, pattern in rules.seniority_terms
                      if pattern.search(title)]
    seniority_points = sum(weight for _, weight in seniority_hits)
    seniority_label = ""
    if seniority_hits:
        seniority_label = max(seniority_hits, key=lambda hit: hit[1])[0].title()

    location_hits = [(term, weight) for term, weight, pattern in rules.location_terms
                     if pattern.search(location)]
    location_points = 0.0
    region = ""
    if location_hits:
        best_location_term, location_points = max(location_hits, key=lambda hit: hit[1])
        region = best_location_term.title()
    elif not location.strip():
        if not rules.allow_unknown_location:
            return ScoreResult(False, reason="location missing and unknown locations not allowed")
        region = "Unknown"
    elif rules.require_location_match:
        return ScoreResult(False, reason=f"location '{location}' matched no location term")
    else:
        region = "Other"

    total = best_title_weight + seniority_points + location_points
    if total < rules.minimum_score:
        return ScoreResult(
            False,
            score=total,
            reason=f"score {total:g} below minimum {rules.minimum_score:g}",
        )
    return ScoreResult(
        True,
        score=total,
        reason=(
            f"title '{best_title_term}' +{best_title_weight:g}"
            + (f", seniority {seniority_points:+g}" if seniority_hits else "")
            + (f", location '{region}' +{location_points:g}" if location_hits else "")
        ),
        role_family=best_title_term.title(),
        seniority=seniority_label,
        region=region,
    )


# --------------------------------------------------------------- de-duping ---

def url_key(url: str) -> str:
    """A comparable form of a job URL: no scheme, no www, no query, no slash."""
    if not url:
        return ""
    parts = urlsplit(url.strip())
    host = (parts.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = (parts.path or "").rstrip("/").lower()
    return f"{host}{path}" if host else url.strip().lower()


def company_title_key(company: str, title: str) -> str:
    """A comparable form of company + title, immune to spacing and punctuation."""
    blob = f"{company or ''}|{title or ''}".lower()
    return re.sub(r"[^\w|]+", "", blob, flags=re.UNICODE)


def load_seen_keys() -> tuple[set[str], set[str]]:
    """Collect the URL and company+title keys of jobs you have already handled.

    Sources are the tracker (things you applied to or shortlisted) and the
    dismissed list (things you actively said no to). Both files are optional
    and both are read defensively: a job board is not worth crashing over.
    """
    urls: set[str] = set()
    pairs: set[str] = set()

    def absorb(record: dict) -> None:
        if not isinstance(record, dict):
            return
        for field in ("apply_url", "url", "job_url", "link"):
            if record.get(field):
                urls.add(url_key(str(record[field])))
        title = record.get("role") or record.get("title") or ""
        company = record.get("company") or ""
        if title and company:
            pairs.add(company_title_key(company, title))

    try:
        for record in config.load_tracker().get("records", []):
            absorb(record)
    except (OSError, ValueError):
        pass  # An unreadable tracker means no de-duping, not a failed scan.

    if config.DISMISSED_PATH.exists():
        try:
            with open(config.DISMISSED_PATH) as handle:
                dismissed = json.load(handle)
            entries = dismissed.get("dismissed", []) if isinstance(dismissed, dict) else dismissed
            for entry in entries or []:
                if isinstance(entry, str):
                    urls.add(url_key(entry))
                else:
                    absorb(entry)
        except (OSError, ValueError):
            pass

    urls.discard("")
    pairs.discard("")
    return urls, pairs


# ------------------------------------------------------- previous scan state --

def load_previous_scan() -> dict:
    """The last scan, used for `first_seen` dates and the `is_new` flag."""
    if not config.SCAN_PATH.exists():
        return {}
    try:
        with open(config.SCAN_PATH) as handle:
            return json.load(handle) or {}
    except (OSError, ValueError):
        return {}


# ---------------------------------------------------------------- the scan ---

def _settings(sources: dict) -> dict:
    raw = sources.get("settings") or {}
    return {
        "timeout": int(raw.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)),
        "max_jobs": int(raw.get("max_jobs_per_source", DEFAULT_MAX_JOBS_PER_SOURCE)),
        "delay": float(raw.get("delay_between_requests", DEFAULT_DELAY_BETWEEN_REQUESTS)),
    }


def validate_config(sources: dict, keywords: dict) -> list[str]:
    """Return a list of human-readable problems. An empty list means all good."""
    problems: list[str] = []

    employers = sources.get("employers") or []
    if not isinstance(employers, list):
        problems.append("sources.yaml: 'employers' must be a list.")
        employers = []
    for index, employer in enumerate(employers, start=1):
        where = f"sources.yaml employer #{index}"
        if not isinstance(employer, dict):
            problems.append(f"{where}: entry is not a mapping.")
            continue
        name = employer.get("name") or f"(unnamed, #{index})"
        if not employer.get("name"):
            problems.append(f"{where}: missing 'name'.")
        ats = str(employer.get("ats", "")).lower()
        if ats not in SUPPORTED_ATS:
            problems.append(
                f"{where} '{name}': ats is '{employer.get('ats')}', "
                f"expected one of {', '.join(SUPPORTED_ATS)}."
            )
        if not employer.get("board_token"):
            problems.append(f"{where} '{name}': missing 'board_token'.")

    aggregators = sources.get("aggregators") or []
    if not isinstance(aggregators, list):
        problems.append("sources.yaml: 'aggregators' must be a list.")
        aggregators = []
    for index, board in enumerate(aggregators, start=1):
        where = f"sources.yaml aggregator #{index}"
        if not isinstance(board, dict):
            problems.append(f"{where}: entry is not a mapping.")
            continue
        name = board.get("name") or f"(unnamed, #{index})"
        if "{query}" not in str(board.get("url_template", "")):
            problems.append(f"{where} '{name}': 'url_template' must contain {{query}}.")
        mode = str(board.get("mode", "manual")).lower()
        if mode not in ("parse", "manual"):
            problems.append(f"{where} '{name}': mode is '{mode}', expected 'parse' or 'manual'.")
        if mode == "parse" and str(board.get("parser", "")).lower() not in SUPPORTED_PARSERS:
            problems.append(
                f"{where} '{name}': parser is '{board.get('parser')}', "
                f"but the only parser available is {', '.join(SUPPORTED_PARSERS)}."
            )

    if not employers and not aggregators:
        problems.append("sources.yaml lists no employers and no aggregators; nothing to scan.")

    try:
        rules = ScoringRules(keywords)
    except ConfigError as exc:
        problems.append(str(exc))
        return problems

    if not rules.title_terms:
        problems.append(
            "keywords.yaml: 'title_terms' is empty. Without it every job is dropped."
        )
    if aggregators and not rules.aggregator_queries:
        problems.append(
            "keywords.yaml: 'aggregator_queries' is empty, so the aggregator boards "
            "in sources.yaml will be skipped."
        )
    return problems


def _make_job_id(prefix: str, source_job_id: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", str(prefix).lower()).strip("-")
    return f"{slug}-{source_job_id}"


def _collect_employer_jobs(employer: dict, settings: dict) -> tuple[list[dict], dict]:
    """Fetch one employer. Returns (jobs, source_record). Never raises."""
    name = employer.get("name", "(unnamed)")
    ats = str(employer.get("ats", "")).lower()
    source_record = {
        "name": name,
        "type": employer.get("category", "employer"),
        "industries": employer.get("industries") or [],
        "status": "ok",
        "jobs_returned": 0,
        "jobs_qualified": 0,
        "last_fetched": _now_iso(),
        "endpoint": ATS_ENDPOINT_LABELS.get(ats, ats or "unknown"),
        "careers_url": employer.get("careers_url", ""),
        "note": employer.get("note", ""),
    }
    reader = ATS_READERS.get(ats)
    if reader is None:
        source_record["status"] = "failed"
        source_record["error"] = (
            f"Unknown ats '{employer.get('ats')}'. Expected one of {', '.join(SUPPORTED_ATS)}."
        )
        return [], source_record
    try:
        jobs = reader(employer, settings["timeout"], settings["max_jobs"])
    except SourceError as exc:
        source_record["status"] = "failed"
        source_record["error"] = str(exc)
        return [], source_record
    except Exception as exc:  # a malformed payload must not stop the scan
        source_record["status"] = "failed"
        source_record["error"] = f"Unexpected error reading {name} ({ats}): {exc}"
        return [], source_record

    for job in jobs:
        job["source"] = name
        job["source_type"] = source_record["type"]
        job["industries"] = source_record["industries"]
        job["id"] = _make_job_id(name, job["source_job_id"])
    source_record["jobs_returned"] = len(jobs)
    if not jobs:
        source_record["status"] = "empty"
    return jobs, source_record


def _collect_aggregator_jobs(board: dict, queries: list[str],
                             settings: dict) -> tuple[list[dict], dict]:
    """Search one aggregator across all queries. Returns (jobs, source_record)."""
    name = board.get("name", "(unnamed)")
    template = str(board.get("url_template", ""))
    mode = str(board.get("mode", "manual")).lower()
    search_urls = [build_search_url(template, query) for query in queries]
    source_record = {
        "name": name,
        "type": "aggregator",
        "industries": [],
        "status": "ok",
        "jobs_returned": 0,
        "jobs_qualified": 0,
        "last_fetched": _now_iso(),
        "endpoint": board.get("parser", "search page") if mode == "parse" else "manual search",
        "search_urls": search_urls,
        "note": board.get("note", ""),
    }

    if mode != "parse":
        # Not scanned, and saying so is the point. The dashboard turns these
        # into one-click search links.
        source_record["status"] = "manual"
        return [], source_record

    parser = AGGREGATOR_PARSERS.get(str(board.get("parser", "")).lower())
    if parser is None:
        source_record["status"] = "failed"
        source_record["error"] = (
            f"No parser named '{board.get('parser')}'. "
            f"Available parsers: {', '.join(SUPPORTED_PARSERS)}."
        )
        return [], source_record

    jobs: list[dict] = []
    seen_ids: set[str] = set()
    errors: list[str] = []
    for query, url in zip(queries, search_urls):
        try:
            html = http_get_text(url, settings["timeout"])
            found = parser(html, name)
        except SourceError as exc:
            errors.append(f"query '{query}': {exc}")
            continue
        except Exception as exc:
            errors.append(f"query '{query}': unexpected error: {exc}")
            continue
        for job in found:
            job_id = _make_job_id(name, job["source_job_id"])
            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)
            job["id"] = job_id
            job["source"] = name
            job["source_type"] = "aggregator"
            job["industries"] = []
            job["query"] = query
            jobs.append(job)
        if settings["delay"]:
            time.sleep(settings["delay"])

    source_record["jobs_returned"] = len(jobs)
    if errors and not jobs:
        source_record["status"] = "failed"
        source_record["error"] = "; ".join(errors)
    elif errors:
        source_record["status"] = "ok"
        source_record["error"] = "; ".join(errors)
    elif not jobs:
        source_record["status"] = "empty"
    return jobs, source_record


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run_scan(sources: dict, keywords: dict) -> dict:
    """Fetch every source, score everything, and return the scan document."""
    rules = ScoringRules(keywords)
    settings = _settings(sources)
    seen_urls, seen_pairs = load_seen_keys()

    previous = load_previous_scan()
    previous_jobs = {job.get("id"): job for job in previous.get("jobs", []) if job.get("id")}
    had_previous_scan = bool(previous_jobs)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    source_records: list[dict] = []
    all_raw_jobs: list[tuple[dict, dict]] = []  # (job, its source record)

    for employer in sources.get("employers") or []:
        if not isinstance(employer, dict):
            continue
        jobs, record = _collect_employer_jobs(employer, settings)
        source_records.append(record)
        all_raw_jobs.extend((job, record) for job in jobs)
        if settings["delay"]:
            time.sleep(settings["delay"])

    for board in sources.get("aggregators") or []:
        if not isinstance(board, dict):
            continue
        jobs, record = _collect_aggregator_jobs(board, rules.aggregator_queries, settings)
        source_records.append(record)
        all_raw_jobs.extend((job, record) for job in jobs)

    qualified: list[dict] = []
    emitted_ids: set[str] = set()
    dropped_as_duplicate = 0

    for raw, record in all_raw_jobs:
        result = score_job(raw, rules)
        if not result.kept:
            continue
        if url_key(raw.get("url", "")) in seen_urls or \
                company_title_key(raw.get("company", ""), raw.get("title", "")) in seen_pairs:
            dropped_as_duplicate += 1
            continue
        if raw["id"] in emitted_ids:
            continue
        emitted_ids.add(raw["id"])

        previous_job = previous_jobs.get(raw["id"], {})
        first_seen = previous_job.get("first_seen") or raw.get("posted") or today
        qualified.append({
            "id": raw["id"],
            "company": raw.get("company", ""),
            "title": raw.get("title", ""),
            "location": raw.get("location", ""),
            "region": result.region,
            "source_type": raw.get("source_type", ""),
            "industries": raw.get("industries") or [],
            "role_family": result.role_family,
            "seniority": result.seniority,
            "url": raw.get("url", ""),
            "posted": raw.get("posted", ""),
            "deadline": raw.get("deadline", "Rolling"),
            "source": raw.get("source", ""),
            "score": round(result.score, 2),
            "score_reason": result.reason,
            "first_seen": first_seen,
            # On the very first scan everything is new; after that, new means
            # "was not in the previous scan".
            "is_new": (raw["id"] not in previous_jobs) if had_previous_scan else True,
        })
        record["jobs_qualified"] = record.get("jobs_qualified", 0) + 1

    qualified.sort(key=lambda job: (-job["score"], job["company"], job["title"]))

    failed = [r for r in source_records if r["status"] == "failed"]
    manual = [r for r in source_records if r["status"] == "manual"]
    return {
        "scan_timestamp": _now_iso(),
        "scan_mode": "full",
        "sources_attempted": len(source_records),
        "sources_succeeded": len(source_records) - len(failed),
        "sources_failed": len(failed),
        "sources_manual": len(manual),
        "total_jobs_seen": len(all_raw_jobs),
        "total_jobs_qualified": len(qualified),
        "duplicates_skipped": dropped_as_duplicate,
        "sources": source_records,
        "jobs": qualified,
    }


def write_scan(scan: dict) -> Path:
    """Write latest_scan.json and archive a timestamped copy in data/history."""
    config.ensure_runtime_dirs()
    payload = json.dumps(scan, ensure_ascii=False, indent=2)
    config.SCAN_PATH.write_text(payload, encoding="utf-8")
    stamp = scan["scan_timestamp"].replace(":", "").replace("-", "")
    archive = config.HISTORY_DIR / f"scan_{stamp}.json"
    archive.write_text(payload, encoding="utf-8")
    return archive


# ---------------------------------------------------------------------- CLI --

MISSING_CONFIG_ADVICE = (
    "Create it by copying the example:\n"
    "    cp {example} {target}\n"
    "Then edit {target} and run the scan again."
)


def load_user_config() -> tuple[dict, dict]:
    """Load both config files, or explain exactly what is missing."""
    missing = []
    for path, example in ((config.SOURCES_PATH, "config/sources.example.yaml"),
                          (config.KEYWORDS_PATH, "config/keywords.example.yaml")):
        if not path.exists():
            missing.append(
                f"Missing {path}.\n" + MISSING_CONFIG_ADVICE.format(
                    example=example,
                    target=path.relative_to(config.ROOT),
                )
            )
    if missing:
        raise ConfigError("\n\n".join(missing))

    try:
        sources = config.load_yaml(config.SOURCES_PATH)
        keywords = config.load_yaml(config.KEYWORDS_PATH)
    except Exception as exc:
        raise ConfigError(f"Could not read the configuration files: {exc}") from exc
    if not isinstance(sources, dict):
        raise ConfigError(f"{config.SOURCES_PATH} is not a YAML mapping.")
    if not isinstance(keywords, dict):
        raise ConfigError(f"{config.KEYWORDS_PATH} is not a YAML mapping.")
    return sources, keywords


def _print_dry_run(sources: dict, keywords: dict) -> None:
    rules = ScoringRules(keywords)
    employers = [e for e in (sources.get("employers") or []) if isinstance(e, dict)]
    aggregators = [a for a in (sources.get("aggregators") or []) if isinstance(a, dict)]
    settings = _settings(sources)

    print("Configuration is valid. Nothing was fetched.\n")
    print(f"Employers ({len(employers)}):")
    for employer in employers:
        ats = str(employer.get("ats", "")).lower()
        endpoint = {
            "greenhouse": lambda e: greenhouse_endpoint(e["board_token"]),
            "lever": lambda e: lever_endpoint(e["board_token"], e.get("region", "")),
            "ashby": lambda e: ashby_endpoint(e["board_token"]),
            "smartrecruiters": lambda e: smartrecruiters_endpoint(
                e["board_token"], e.get("country", "")
            ),
        }.get(ats, lambda e: "(unknown ats)")(employer)
        print(f"  - {employer.get('name')} [{ats}]  {endpoint}")

    print(f"\nAggregator searches ({len(aggregators)} boards "
          f"x {len(rules.aggregator_queries)} queries):")
    for board in aggregators:
        mode = str(board.get("mode", "manual")).lower()
        label = "parsed" if mode == "parse" else "manual link only"
        print(f"  - {board.get('name')} [{label}]")
        for query in rules.aggregator_queries[:2]:
            print(f"      {build_search_url(str(board.get('url_template', '')), query)}")
        if len(rules.aggregator_queries) > 2:
            print(f"      ... and {len(rules.aggregator_queries) - 2} more")

    print("\nScoring:")
    print(f"  minimum_score           {rules.minimum_score:g}")
    print(f"  title terms             {len(rules.title_terms)}")
    print(f"  seniority terms         {len(rules.seniority_terms)}")
    print(f"  location terms          {len(rules.location_terms)}")
    print(f"  exclude terms           {len(rules.exclude_terms)}")
    print(f"  require_location_match  {rules.require_location_match}")
    print(f"  allow_unknown_location  {rules.allow_unknown_location}")

    seen_urls, seen_pairs = load_seen_keys()
    print(f"\nDe-duping against {len(seen_urls)} known URLs "
          f"and {len(seen_pairs)} company+title pairs.")
    print(f"Timeout {settings['timeout']}s, "
          f"max {settings['max_jobs']} jobs per source, "
          f"{settings['delay']}s between requests.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="scanner",
        description="Scan configured employers and job boards for relevant vacancies.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate the configuration and print what would be scanned. No network access.",
    )
    args = parser.parse_args(argv)

    try:
        sources, keywords = load_user_config()
    except ConfigError as exc:
        print(f"Configuration error.\n\n{exc}", file=sys.stderr)
        return 2

    problems = validate_config(sources, keywords)
    if problems:
        print("Configuration error. Fix the following and try again:\n", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2

    if args.dry_run:
        _print_dry_run(sources, keywords)
        return 0

    scan = run_scan(sources, keywords)
    archive = write_scan(scan)

    print(f"Scan finished {scan['scan_timestamp']}")
    print(f"  Sources:     {scan['sources_succeeded']} of {scan['sources_attempted']} succeeded"
          f" ({scan['sources_manual']} manual, {scan['sources_failed']} failed)")
    print(f"  Jobs seen:   {scan['total_jobs_seen']}")
    print(f"  Qualified:   {scan['total_jobs_qualified']}"
          f" ({sum(1 for j in scan['jobs'] if j['is_new'])} new)")
    print(f"  Duplicates:  {scan['duplicates_skipped']} already in tracker or dismissed")
    print(f"  Written to:  {config.SCAN_PATH}")
    print(f"  Archived to: {archive}")

    for record in scan["sources"]:
        if record["status"] == "failed":
            print(f"  FAILED  {record['name']}: {record.get('error', 'unknown error')}")
        elif record["status"] == "manual":
            print(f"  MANUAL  {record['name']}: not scanned, "
                  f"{len(record.get('search_urls', []))} search links recorded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

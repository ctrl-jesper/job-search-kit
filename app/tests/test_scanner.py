"""Tests for app/scanner.py.

Nothing here touches the network. Every test that needs a fetch replaces
scanner.http_get_json or scanner.http_get_text with a stub that serves the
fixture files in app/tests/fixtures/, so the suite runs the same on a plane as
it does at a desk.

Run from the repository root:
    .venv/bin/python -m pytest app/tests -v
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import config, scanner

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str):
    text = (FIXTURES / name).read_text(encoding="utf-8")
    return json.loads(text) if name.endswith(".json") else text


# ------------------------------------------------------------ test config ----

# A small, self-contained scoring config. Deliberately not the shipped example
# file: the tests are about the mechanism, not about the seed terms.
TEST_KEYWORDS = {
    "minimum_score": 8,
    "title_terms": {
        "product manager": 10,
        "business analyst": 10,
        "data analyst": 10,
        "operations manager": 10,
        "head of operations": 10,
        "analytiker": 10,
        "manager": 4,
    },
    "seniority_terms": {"head of": 4, "lead": 3, "senior": 3, "manager": 2, "junior": -3},
    "location_terms": {
        "denmark": 5,
        "copenhagen": 5,
        "københavn": 5,
        "aarhus": 4,
        "odense": 4,
        "remote": 3,
    },
    "exclude_terms": ["intern", "praktikant", "studentermedhjælper"],
    "require_location_match": True,
    "allow_unknown_location": True,
    "aggregator_queries": ["operations manager"],
}

TEST_SOURCES = {
    "employers": [
        {
            "name": "Nordlys Software",
            "ats": "greenhouse",
            "board_token": "nordlys",
            "category": "tech",
            "industries": ["Software"],
        },
        {
            "name": "Havbo Gruppen",
            "ats": "lever",
            "board_token": "havbo",
            "region": "eu",
            "category": "industry",
        },
    ],
    "aggregators": [
        {
            "name": "Jobindex",
            "url_template": "https://www.jobindex.dk/jobsoegning?q={query}",
            "mode": "parse",
            "parser": "jobindex",
        },
        {
            "name": "Jobnet",
            "url_template": "https://job.jobnet.dk/CV/FindWork?SearchString={query}",
            "mode": "manual",
        },
    ],
    "settings": {"timeout_seconds": 5, "max_jobs_per_source": 100,
                 "delay_between_requests": 0},
}


@pytest.fixture
def rules() -> scanner.ScoringRules:
    return scanner.ScoringRules(TEST_KEYWORDS)


@pytest.fixture
def isolated_data(tmp_path, monkeypatch):
    """Point every data path at a temporary directory.

    Without this, running the suite would read and overwrite the user's real
    tracker and scan files.
    """
    data = tmp_path / "data"
    history = data / "history"
    history.mkdir(parents=True)
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", data)
    monkeypatch.setattr(config, "HISTORY_DIR", history)
    monkeypatch.setattr(config, "JDS_DIR", data / "jds")
    monkeypatch.setattr(config, "OUTPUTS_DIR", tmp_path / "outputs")
    monkeypatch.setattr(config, "CV_INPUT_DIR", tmp_path / "my-cvs")
    monkeypatch.setattr(config, "TRACKER_PATH", data / "tracker.json")
    monkeypatch.setattr(config, "TRACKER_SEED_PATH", data / "tracker.seed.json")
    monkeypatch.setattr(config, "SCAN_PATH", data / "latest_scan.json")
    monkeypatch.setattr(config, "DISMISSED_PATH", data / "dismissed.json")
    return data


def stub_fetchers(monkeypatch, json_routes: dict, text_routes: dict | None = None):
    """Replace the two network functions with fixture-backed lookups.

    A route value may be an exception instance, in which case it is raised.
    That is how the dead-source tests simulate an unreachable board.
    """
    text_routes = text_routes or {}

    def fake_json(url, timeout=0):
        for fragment, payload in json_routes.items():
            if fragment in url:
                if isinstance(payload, Exception):
                    raise payload
                return payload
        raise scanner.SourceError(f"No stub route for {url}")

    def fake_text(url, timeout=0):
        for fragment, payload in text_routes.items():
            if fragment in url:
                if isinstance(payload, Exception):
                    raise payload
                return payload
        raise scanner.SourceError(f"No stub route for {url}")

    monkeypatch.setattr(scanner, "http_get_json", fake_json)
    monkeypatch.setattr(scanner, "http_get_text", fake_text)


# =============================================================== scoring =====

def test_matching_job_is_kept_and_scored(rules):
    result = scanner.score_job(
        {"title": "Senior Product Manager", "location": "Copenhagen, Denmark"}, rules
    )
    assert result.kept
    # product manager 10, senior +3, manager +2, best location (copenhagen or
    # denmark, both 5) +5.
    assert result.score == 20
    assert result.role_family == "Product Manager"
    assert result.seniority == "Senior"  # 'senior' outweighs 'manager'
    assert result.region in ("Copenhagen", "Denmark")  # both weigh 5


def test_only_the_strongest_title_term_counts(rules):
    """'product manager' (10) and 'manager' (4) both match; only 10 is used."""
    result = scanner.score_job(
        {"title": "Product Manager", "location": "Aarhus"}, rules
    )
    # 10 (title) + 2 (seniority 'manager') + 4 (aarhus) = 16, not 20.
    assert result.score == 16
    assert result.role_family == "Product Manager"


def test_excluded_term_drops_the_job_before_scoring(rules):
    result = scanner.score_job(
        {"title": "Product Manager Intern", "location": "Copenhagen"}, rules
    )
    assert not result.kept
    assert "excluded by term 'intern'" in result.reason


def test_danish_excluded_term_with_non_ascii_letters(rules):
    result = scanner.score_job(
        {"title": "Studentermedhjælper til data", "location": "København"}, rules
    )
    assert not result.kept
    assert "excluded" in result.reason


def test_job_with_no_title_term_is_dropped(rules):
    result = scanner.score_job(
        {"title": "Warehouse Operative", "location": "Aarhus, Denmark"}, rules
    )
    assert not result.kept
    assert result.reason == "no title term matched"


def test_terms_match_whole_words_only(rules):
    """'analytiker' is a configured term; 'Dataanalytikerelev' must not match it."""
    assert not scanner.score_job(
        {"title": "Dataanalytikerelev", "location": "Copenhagen"}, rules
    ).kept
    assert scanner.score_job(
        {"title": "Analytiker", "location": "Copenhagen"}, rules
    ).kept


def test_foreign_location_is_dropped_when_location_is_required(rules):
    result = scanner.score_job(
        {"title": "Product Manager, Payments", "location": "New York, NY, United States"},
        rules,
    )
    assert not result.kept
    assert "matched no location term" in result.reason


def test_missing_location_is_kept_when_unknown_locations_are_allowed(rules):
    result = scanner.score_job({"title": "Business Analyst", "location": ""}, rules)
    assert result.kept
    assert result.region == "Unknown"
    assert result.score == 10  # title only, no location points


def test_missing_location_is_dropped_when_unknown_locations_are_not_allowed():
    strict = scanner.ScoringRules({**TEST_KEYWORDS, "allow_unknown_location": False})
    result = scanner.score_job({"title": "Business Analyst", "location": ""}, strict)
    assert not result.kept
    assert "location missing" in result.reason


def test_score_below_minimum_is_dropped():
    """Raising the bar above a job's score removes it, with the score in the reason."""
    quiet = scanner.ScoringRules({**TEST_KEYWORDS, "minimum_score": 25})
    result = scanner.score_job(
        {"title": "Product Manager", "location": "Aarhus"}, quiet
    )
    assert not result.kept
    assert "below minimum" in result.reason


def test_negative_seniority_weight_pushes_a_job_under_the_bar(rules):
    result = scanner.score_job(
        {"title": "Junior Data Analyst", "location": ""}, rules
    )
    # 10 (data analyst) - 3 (junior) = 7, below the minimum of 8.
    assert not result.kept
    assert "below minimum" in result.reason


def test_non_numeric_weight_is_a_clear_config_error():
    with pytest.raises(scanner.ConfigError) as excinfo:
        scanner.ScoringRules({"title_terms": {"product manager": "ten"}})
    assert "is not a number" in str(excinfo.value)


# ================================================= ATS response normalising ==

def test_greenhouse_fixture_is_normalised(monkeypatch):
    stub_fetchers(monkeypatch, {"boards-api.greenhouse.io": load_fixture("greenhouse_jobs.json")})
    employer = {"name": "Nordlys Software", "ats": "greenhouse", "board_token": "nordlys"}
    jobs = scanner.read_greenhouse(employer, timeout=5, max_jobs=100)

    assert len(jobs) == 4
    first = jobs[0]
    assert first["title"] == "Senior Product Manager"
    assert first["company"] == "Nordlys Software"
    assert first["location"] == "Copenhagen, Denmark"
    assert first["url"] == "https://boards.greenhouse.io/nordlys/jobs/4100001"
    assert first["posted"] == "2026-08-01"
    assert first["deadline"] == "Rolling"
    assert jobs[1]["deadline"] == "2026-09-30"


def test_lever_fixture_is_normalised(monkeypatch):
    stub_fetchers(monkeypatch, {"api.eu.lever.co": load_fixture("lever_postings.json")})
    employer = {"name": "Havbo Gruppen", "ats": "lever", "board_token": "havbo", "region": "eu"}
    jobs = scanner.read_lever(employer, timeout=5, max_jobs=100)

    assert len(jobs) == 4
    assert jobs[0]["title"] == "Lead Business Analyst"
    assert jobs[0]["location"] == "Copenhagen"
    assert jobs[0]["posted"] == "2026-07-29"  # epoch milliseconds converted
    assert jobs[1]["location"] == "London, Manchester"  # allLocations joined
    assert jobs[2]["location"] == "Aarhus, Remote"      # workplaceType remote appended


def test_lever_eu_and_us_endpoints_differ():
    assert scanner.lever_endpoint("havbo") == "https://api.lever.co/v0/postings/havbo?mode=json"
    assert scanner.lever_endpoint("havbo", "eu") == \
        "https://api.eu.lever.co/v0/postings/havbo?mode=json"


def test_ashby_fixture_skips_unlisted_postings(monkeypatch):
    stub_fetchers(monkeypatch, {"api.ashbyhq.com": load_fixture("ashby_jobs.json")})
    employer = {"name": "Fjordbank", "ats": "ashby", "board_token": "fjordbank"}
    jobs = scanner.read_ashby(employer, timeout=5, max_jobs=100)

    assert len(jobs) == 2  # the third posting has isListed: false
    assert jobs[0]["location"] == "Copenhagen, Aarhus"
    assert jobs[1]["location"] == "Lisbon, Remote"


def test_smartrecruiters_fixture_is_normalised(monkeypatch):
    stub_fetchers(monkeypatch,
                  {"api.smartrecruiters.com": load_fixture("smartrecruiters_postings.json")})
    employer = {"name": "Kildevang", "ats": "smartrecruiters",
                "board_token": "Kildevang", "country": "dk"}
    jobs = scanner.read_smartrecruiters(employer, timeout=5, max_jobs=100)

    assert len(jobs) == 2
    assert jobs[0]["title"] == "Operations Manager"
    assert jobs[0]["location"] == "Odense, DK"
    assert jobs[0]["url"] == "https://jobs.smartrecruiters.com/Kildevang/744000100000001"
    assert jobs[0]["posted"] == "2026-08-11"


def test_smartrecruiters_endpoint_carries_country_and_offset():
    url = scanner.smartrecruiters_endpoint("Kildevang", country="DK", offset=200, limit=100)
    assert "limit=100" in url and "offset=200" in url and "country=dk" in url
    assert "country=" not in scanner.smartrecruiters_endpoint("Kildevang")


def test_greenhouse_wrong_shape_gives_an_actionable_error(monkeypatch):
    stub_fetchers(monkeypatch, {"greenhouse": {"unexpected": True}})
    with pytest.raises(scanner.SourceError) as excinfo:
        scanner.read_greenhouse(
            {"name": "X", "ats": "greenhouse", "board_token": "typo"}, 5, 100
        )
    assert "typo" in str(excinfo.value)
    assert "config/sources.yaml" in str(excinfo.value)


# ============================================================ HTML parsing ===

def test_jobindex_parser_reads_plain_and_json_escaped_results():
    jobs = scanner.parse_jobindex(load_fixture("jobindex_search.html"), "Jobindex")

    by_id = {job["source_job_id"]: job for job in jobs}
    assert set(by_id) == {"h2000001", "h2000002", "h2000003"}

    assert by_id["h2000001"]["title"] == "Operations Manager til Norden"
    assert by_id["h2000001"]["company"] == "Kildevang A/S"
    assert by_id["h2000001"]["url"] == \
        "https://www.jobindex.dk/jobannonce/h2000001/operations-manager-til-norden"

    # The third result only exists inside the page's JavaScript object, with the
    # markup JSON-escaped. Reading it proves the un-escaping step works.
    assert by_id["h2000003"]["title"] == "Senior Analytiker"
    assert by_id["h2000003"]["company"] == "Nordlys Software"

    # Jobindex search results carry no location, and that must stay empty
    # rather than being guessed at.
    assert all(job["location"] == "" for job in jobs)


def test_jobindex_parser_skips_results_it_cannot_read():
    """The fixture contains a result with no link. It must be dropped, silently."""
    jobs = scanner.parse_jobindex(load_fixture("jobindex_search.html"), "Jobindex")
    assert all(job["url"].startswith("http") for job in jobs)
    assert "Ingen ledige stillinger" not in {job["title"] for job in jobs}


def test_jobindex_parser_returns_nothing_for_unrecognised_markup():
    assert scanner.parse_jobindex("<html><body>Ingen resultater</body></html>", "Jobindex") == []


def test_search_url_encodes_the_query():
    url = scanner.build_search_url("https://example.dk/s?q={query}", "projektleder i høj klasse")
    assert url == "https://example.dk/s?q=projektleder+i+h%C3%B8j+klasse"


# ================================================================ de-duping ==

def test_url_key_ignores_scheme_www_query_and_trailing_slash():
    variants = [
        "https://www.jobindex.dk/jobannonce/h1/foo",
        "http://jobindex.dk/jobannonce/h1/foo/",
        "https://jobindex.dk/jobannonce/h1/foo?utm_source=news",
    ]
    assert len({scanner.url_key(v) for v in variants}) == 1


def test_company_title_key_ignores_spacing_and_punctuation():
    assert scanner.company_title_key("Nordlys Software", "Senior Product Manager") == \
        scanner.company_title_key("nordlys  software", "Senior, Product-Manager")


def test_tracker_and_dismissed_entries_are_removed_from_the_scan(
        isolated_data, monkeypatch):
    # Already applied to the Greenhouse job, by URL.
    (isolated_data / "tracker.json").write_text(json.dumps({
        "records": [{
            "company": "Nordlys Software",
            "role": "Senior Product Manager",
            "apply_url": "https://boards.greenhouse.io/nordlys/jobs/4100001",
            "status": "Submitted",
        }],
        "next_entry_number": 2,
    }))
    # Actively said no to the Lever job, by company and title.
    (isolated_data / "dismissed.json").write_text(json.dumps({
        "dismissed": [{
            "id": "havbo-gruppen-aaaaaaa1-1111-4111-8111-111111111111",
            "company": "Havbo Gruppen",
            "title": "Lead Business Analyst",
            "url": "https://jobs.eu.lever.co/havbo/somewhere-else",
        }],
    }))

    stub_fetchers(
        monkeypatch,
        {
            "boards-api.greenhouse.io": load_fixture("greenhouse_jobs.json"),
            "api.eu.lever.co": load_fixture("lever_postings.json"),
        },
        {"jobindex.dk": load_fixture("jobindex_search.html")},
    )

    scan = scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)
    titles = {job["title"] for job in scan["jobs"]}

    assert "Senior Product Manager" not in titles   # matched by tracker URL
    assert "Lead Business Analyst" not in titles    # matched by company + title
    assert scan["duplicates_skipped"] == 2
    assert "Operations Manager" in titles           # unrelated job survives


# =============================================== graceful failure of sources ==

def test_one_dead_source_does_not_stop_the_scan(isolated_data, monkeypatch):
    stub_fetchers(
        monkeypatch,
        {
            "boards-api.greenhouse.io": scanner.SourceError(
                "https://boards-api.greenhouse.io/v1/boards/nordlys/jobs returned HTTP 503"
            ),
            "api.eu.lever.co": load_fixture("lever_postings.json"),
        },
        {"jobindex.dk": load_fixture("jobindex_search.html")},
    )

    scan = scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)
    sources = {record["name"]: record for record in scan["sources"]}

    assert sources["Nordlys Software"]["status"] == "failed"
    assert "503" in sources["Nordlys Software"]["error"]
    assert sources["Havbo Gruppen"]["status"] == "ok"
    assert scan["sources_failed"] == 1
    assert scan["sources_succeeded"] == 3  # Lever, Jobindex, and the manual Jobnet

    # The healthy sources still produced jobs.
    assert any(job["source"] == "Havbo Gruppen" for job in scan["jobs"])


def test_an_unexpected_exception_in_a_reader_is_contained(isolated_data, monkeypatch):
    """A malformed payload raises something that is not a SourceError. It must
    still be caught, because a crash here loses the whole scan."""
    def exploding_json(url, timeout=0):
        if "greenhouse" in url:
            raise ValueError("payload was not what anyone expected")
        return load_fixture("lever_postings.json")

    monkeypatch.setattr(scanner, "http_get_json", exploding_json)
    monkeypatch.setattr(scanner, "http_get_text",
                        lambda url, timeout=0: load_fixture("jobindex_search.html"))

    scan = scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)
    nordlys = next(r for r in scan["sources"] if r["name"] == "Nordlys Software")
    assert nordlys["status"] == "failed"
    assert "payload was not what anyone expected" in nordlys["error"]
    assert scan["total_jobs_qualified"] > 0


def test_a_dead_aggregator_query_is_recorded_not_raised(isolated_data, monkeypatch):
    stub_fetchers(
        monkeypatch,
        {
            "boards-api.greenhouse.io": load_fixture("greenhouse_jobs.json"),
            "api.eu.lever.co": load_fixture("lever_postings.json"),
        },
        {"jobindex.dk": scanner.SourceError("timed out after 5s")},
    )

    scan = scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)
    jobindex = next(r for r in scan["sources"] if r["name"] == "Jobindex")
    assert jobindex["status"] == "failed"
    assert "timed out" in jobindex["error"]


def test_manual_aggregator_is_reported_as_manual_with_search_links(
        isolated_data, monkeypatch):
    stub_fetchers(
        monkeypatch,
        {
            "boards-api.greenhouse.io": load_fixture("greenhouse_jobs.json"),
            "api.eu.lever.co": load_fixture("lever_postings.json"),
        },
        {"jobindex.dk": load_fixture("jobindex_search.html")},
    )

    scan = scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)
    jobnet = next(r for r in scan["sources"] if r["name"] == "Jobnet")

    assert jobnet["status"] == "manual"
    assert jobnet["jobs_returned"] == 0
    assert jobnet["search_urls"] == [
        "https://job.jobnet.dk/CV/FindWork?SearchString=operations+manager"
    ]
    assert scan["sources_manual"] == 1


# ============================================== output shape and scan state ==

DASHBOARD_REQUIRED_SCAN_FIELDS = [
    "scan_timestamp", "sources_attempted", "sources_succeeded", "sources", "jobs",
]
DASHBOARD_REQUIRED_JOB_FIELDS = [
    "id", "company", "title", "location", "region", "source_type", "industries",
    "role_family", "seniority", "url", "posted", "deadline", "source", "is_new",
]
DASHBOARD_REQUIRED_SOURCE_FIELDS = [
    "name", "type", "status", "jobs_returned", "jobs_qualified", "last_fetched", "endpoint",
]


@pytest.fixture
def healthy_scan(isolated_data, monkeypatch):
    stub_fetchers(
        monkeypatch,
        {
            "boards-api.greenhouse.io": load_fixture("greenhouse_jobs.json"),
            "api.eu.lever.co": load_fixture("lever_postings.json"),
        },
        {"jobindex.dk": load_fixture("jobindex_search.html")},
    )
    return scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)


def test_scan_output_carries_every_field_the_dashboard_reads(healthy_scan):
    for field in DASHBOARD_REQUIRED_SCAN_FIELDS:
        assert field in healthy_scan, f"scan is missing '{field}'"
    assert healthy_scan["jobs"], "expected the fixtures to qualify at least one job"
    for job in healthy_scan["jobs"]:
        for field in DASHBOARD_REQUIRED_JOB_FIELDS:
            assert field in job, f"job {job.get('id')} is missing '{field}'"
        assert isinstance(job["industries"], list)
    for record in healthy_scan["sources"]:
        for field in DASHBOARD_REQUIRED_SOURCE_FIELDS:
            assert field in record, f"source {record.get('name')} is missing '{field}'"


def test_jobs_are_sorted_by_descending_score(healthy_scan):
    scores = [job["score"] for job in healthy_scan["jobs"]]
    assert scores == sorted(scores, reverse=True)


def test_job_ids_are_stable_and_namespaced(healthy_scan):
    ids = [job["id"] for job in healthy_scan["jobs"]]
    assert len(ids) == len(set(ids)), "job ids must be unique within a scan"
    assert any(job_id.startswith("havbo-gruppen-") for job_id in ids)


def test_first_scan_marks_everything_new_and_records_first_seen(healthy_scan):
    assert all(job["is_new"] for job in healthy_scan["jobs"])
    assert all(job["first_seen"] for job in healthy_scan["jobs"])


def test_second_scan_only_marks_genuinely_new_jobs(isolated_data, monkeypatch):
    """Scan once with two employers, then again with an extra job present."""
    greenhouse = load_fixture("greenhouse_jobs.json")
    lever = load_fixture("lever_postings.json")

    trimmed = {"jobs": greenhouse["jobs"][1:]}  # first scan without the PM role
    stub_fetchers(monkeypatch,
                  {"greenhouse": trimmed, "lever": lever},
                  {"jobindex.dk": load_fixture("jobindex_search.html")})
    first = scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)
    scanner.write_scan(first)
    assert not any(job["title"] == "Senior Product Manager" for job in first["jobs"])
    known_first_seen = {job["id"]: job["first_seen"] for job in first["jobs"]}

    stub_fetchers(monkeypatch,
                  {"greenhouse": greenhouse, "lever": lever},
                  {"jobindex.dk": load_fixture("jobindex_search.html")})
    second = scanner.run_scan(TEST_SOURCES, TEST_KEYWORDS)

    new_titles = {job["title"] for job in second["jobs"] if job["is_new"]}
    assert new_titles == {"Senior Product Manager"}
    for job in second["jobs"]:
        if job["id"] in known_first_seen:
            assert job["first_seen"] == known_first_seen[job["id"]], \
                "first_seen must not move once a job has been seen"


def test_write_scan_updates_latest_and_archives_a_timestamped_copy(
        isolated_data, healthy_scan):
    archive = scanner.write_scan(healthy_scan)

    assert config.SCAN_PATH.exists()
    assert json.loads(config.SCAN_PATH.read_text())["jobs"] == healthy_scan["jobs"]
    assert archive.parent == config.HISTORY_DIR
    assert archive.name.startswith("scan_") and archive.name.endswith(".json")
    assert json.loads(archive.read_text()) == json.loads(config.SCAN_PATH.read_text())


# ========================================================= config validation ==

def test_validate_config_accepts_the_shipped_examples():
    sources = config.load_yaml(Path(config.CONFIG_DIR) / "sources.example.yaml")
    keywords = config.load_yaml(Path(config.CONFIG_DIR) / "keywords.example.yaml")
    assert scanner.validate_config(sources, keywords) == []


def test_validate_config_names_the_broken_entry():
    broken = {
        "employers": [{"name": "Nordlys", "ats": "workday", "board_token": "x"},
                      {"ats": "greenhouse"}],
        "aggregators": [{"name": "Jobindex", "url_template": "https://x.dk/s",
                         "mode": "parse", "parser": "nonesuch"}],
    }
    problems = scanner.validate_config(broken, TEST_KEYWORDS)
    joined = "\n".join(problems)
    assert "workday" in joined
    assert "missing 'name'" in joined
    assert "missing 'board_token'" in joined
    assert "{query}" in joined
    assert "nonesuch" in joined


def test_validate_config_flags_empty_title_terms():
    problems = scanner.validate_config(TEST_SOURCES, {"title_terms": {}})
    assert any("title_terms" in problem for problem in problems)


def test_missing_config_exits_with_code_two_and_says_what_to_copy(
        isolated_data, monkeypatch, capsys):
    monkeypatch.setattr(config, "SOURCES_PATH", isolated_data / "sources.yaml")
    monkeypatch.setattr(config, "KEYWORDS_PATH", isolated_data / "keywords.yaml")

    exit_code = scanner.main([])
    assert exit_code == 2
    stderr = capsys.readouterr().err
    assert "cp config/sources.example.yaml" in stderr
    assert "cp config/keywords.example.yaml" in stderr


def test_dry_run_validates_without_any_network_access(
        isolated_data, monkeypatch, capsys):
    sources_file = isolated_data / "sources.yaml"
    keywords_file = isolated_data / "keywords.yaml"
    import yaml
    sources_file.write_text(yaml.safe_dump(TEST_SOURCES), encoding="utf-8")
    keywords_file.write_text(yaml.safe_dump(TEST_KEYWORDS, allow_unicode=True),
                             encoding="utf-8")
    monkeypatch.setattr(config, "SOURCES_PATH", sources_file)
    monkeypatch.setattr(config, "KEYWORDS_PATH", keywords_file)

    def forbidden(*args, **kwargs):
        raise AssertionError("--dry-run must not touch the network")

    monkeypatch.setattr(scanner, "_request", forbidden)
    monkeypatch.setattr(scanner, "http_get_json", forbidden)
    monkeypatch.setattr(scanner, "http_get_text", forbidden)

    assert scanner.main(["--dry-run"]) == 0
    stdout = capsys.readouterr().out
    assert "Configuration is valid" in stdout
    assert "boards-api.greenhouse.io/v1/boards/nordlys" in stdout
    assert "api.eu.lever.co/v0/postings/havbo" in stdout
    assert not config.SCAN_PATH.exists()

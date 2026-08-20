# Configuration reference

Three files in `config/` decide everything: who you are, where the scanner looks, and what counts as a fit. `/setup` writes all three from a conversation, which is the easy route. Editing them by hand afterwards is expected, not risky. They are yours, they are gitignored, and nothing else in the kit holds a copy.

Each file has a commented `.example` version beside it, which is what the installer copies. Those examples are the fullest documentation there is, and they stay in the repo, so `config/keywords.example.yaml` is always available as a reference even after you have rewritten your own.

After editing either YAML file, check it without touching the network:

```bash
source .venv/bin/activate
python3 app/scanner.py --dry-run
```

That validates both files, prints exactly what would be fetched, and lists any problem in plain language. Fix and rerun until it is clean.

- [config/profile.md](#configprofilemd)
- [config/sources.yaml](#configsourcesyaml)
- [config/keywords.yaml](#configkeywordsyaml)
- [Environment variables](#environment-variables)

---

## `config/profile.md`

Who you are. Simple `Key: value` lines, one per line. Lines starting with `#` are comments. Keys are read case-insensitively and lowercased internally, so `Board Title` becomes `board_title`.

The renderers substitute `{{TOKEN}}` placeholders in the templates from this file, matching the token name against the key: `{{NAME}}` takes `Name`, `{{LINKEDIN}}` takes `LinkedIn`. A key that is missing or empty renders as an empty string with a warning on the terminal, never as a literal `{{NAME}}` in a document.

| Key | Used for |
|---|---|
| `Name` | The heading of the CV and the cover letter, and the signature block. |
| `Email` | The contact line. |
| `Phone` | The contact line. |
| `Location` | The contact line, and the fit gate's location and work-authorisation check. |
| `LinkedIn` | The contact line, and the cover letter's signature block. |
| `Language` | The language you apply in by default, as a short code you pick yourself (`en`, `da`, `de`, and so on). Nothing validates it. A single advert always overrides it: the application is written in the language of the advert, with no default. |
| `Languages` | The languages you speak, with a level each. Read by the fit gate when an advert demands professional fluency, and by the CV's Languages section. |
| `Work Authorisation` | Your right to work where you are applying. Read by the fit gate, and stated in the cover letter's closing paragraph. |
| `Initials` | The end of every generated filename, as in `CV_Nordisk_Firma_Operations_Lead_JD.docx`. See the note below. |
| `Board Title` | The name in the browser tab and at the top of the dashboard. Anything you like. Leave it out and the dashboard falls back to "Job Board". |

Notes:

- **Leave a key out rather than guessing at it.** A missing phone number is a small gap. A wrong one costs you an interview.
- **`Initials` names your files.** The renderers build each filename from the output folder and this key, so `outputs/Nordisk Firma - Operations Lead/` produces `CV_Nordisk_Firma_Operations_Lead_JD.docx`, `CoverLetter_Nordisk_Firma_Operations_Lead_JD.docx`, and the two matching PDFs, whatever the Markdown sources are called. Spaces become underscores and characters a filesystem rejects are dropped. Leave the key out and the filenames simply end with the role, after a note on the terminal.
- **You can add your own keys.** Any `Key: value` line is read, and the renderers will substitute a matching `{{TOKEN}}` for it, so a template of your own can carry fields the example file never mentions.
- **The example values are refused, by name.** `Jane Doe` and any address ending in `@example.com` are treated as an unfinished install: the renderers stop with a message pointing at `/setup`, and the prompts run the same test before drafting. It is a check on those two specific values, not a general "does this look filled in" test, so a real profile of your own never trips it.

---

## `config/sources.yaml`

Where the scanner looks. Three top-level keys: `employers`, `aggregators`, and `settings`. The scanner never guesses, so this file is the only lever that decides what your board contains.

### `employers`

Companies whose vacancy list is read straight from their applicant tracking system. This is the reliable half of the scan: a data feed, not a scraped page.

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Display name on the dashboard. Anything you like; it is also what the job records show as their source. |
| `ats` | yes | One of `greenhouse`, `lever`, `ashby`, `smartrecruiters`. Anything else fails that source with an explanation. |
| `board_token` | yes | The company's identifier inside that system. |
| `category` | no | A free-text tag. Defaults to `employer`. |
| `industries` | no | A list of tags, shown as chips on the dashboard. |
| `careers_url` | no | The human careers page. Used only as a link when a fetch fails. |
| `region` | Lever only | Set to `eu` for companies on Lever's EU-hosted service. |
| `country` | SmartRecruiters only | A two-letter code such as `dk`, appended to the request as `country=dk`. |

**Finding the `board_token`.** Open the company's careers page and read the address bar:

| Careers URL | `ats` | `board_token` |
|---|---|---|
| `boards.greenhouse.io/COMPANY` | `greenhouse` | `COMPANY` |
| `job-boards.greenhouse.io/COMPANY` | `greenhouse` | `COMPANY` |
| `jobs.lever.co/COMPANY` | `lever` | `COMPANY` |
| `jobs.eu.lever.co/COMPANY` | `lever`, plus `region: eu` | `COMPANY` |
| `jobs.ashbyhq.com/COMPANY` | `ashby` | `COMPANY` |
| `jobs.smartrecruiters.com/COMPANY` | `smartrecruiters` | `COMPANY` |

Many companies host their careers page on their own domain and load the jobs from one of these. Click through to a single advert and look at where the Apply button sends you. Never derive a token from the company name: a token that looks right and is wrong is a permanently failing source.

**Two traps worth knowing.**

*Lever's EU service.* Companies with European data residency sit on `jobs.eu.lever.co`, and the scanner has to call `api.eu.lever.co` rather than `api.lever.co`. Without `region: eu` the fetch fails and the error says exactly this.

*SmartRecruiters case sensitivity and silent zeros.* The token is case-sensitive, so `JYSK` and `jysk` are not the same thing. Worse, SmartRecruiters answers HTTP 200 for a company it has never heard of, with a tiny body containing `"totalFound":0`. A wrong token therefore looks like a working source that happens to have no jobs. Read the number, not the status code. Adding `country: dk` also matters for large employers, which otherwise return several thousand postings from across Europe and make the scan slow for no benefit.

### `aggregators`

Job boards searched by keyword rather than company by company. The scanner builds one search per term in `aggregator_queries` and substitutes it into `url_template` at `{query}`. The term is URL-encoded for you, so Danish letters are fine.

| Field | Required | Meaning |
|---|---|---|
| `name` | yes | Display name. |
| `url_template` | yes | A search URL containing `{query}`. Validation fails without it. |
| `mode` | yes | `parse` or `manual`. |
| `parser` | when `mode: parse` | The only parser that ships is `jobindex`. |
| `note` | no | Free text, carried into the scan record. |

**What `manual` means.** A board is set to `parse` only when its results can be read reliably. Where that is not true, the scanner records the search URLs, marks the source `manual` in the scan, and contributes no jobs. Reporting "0 jobs found" for a board that was never readable would be worse than saying so.

Two boards ship as `manual` and should stay that way:

- **Jobnet** redirects its search to MitID login, so there is nothing to read.
- **TheHub** renders results in the browser after the page loads, so the page the scanner receives holds almost no jobs.

Those sources appear on the Sources tab with status `manual` and endpoint `manual search`. Their search URLs are stored under `search_urls` in `data/latest_scan.json`, and the Sources tab renders them as Search links beside the endpoint, one per query, each opening in a new tab. Reading the results and tracking anything worth keeping stays your job.

Adding a new `parse` board means writing a parser in `app/scanner.py`. Leave `parser` alone unless you are editing that file.

### `settings`

| Key | Default | Meaning |
|---|---|---|
| `timeout_seconds` | 25 | Per-request timeout. Raise it on a slow connection. |
| `max_jobs_per_source` | 400 | A safety valve so one very large board cannot dominate a scan. Applied before scoring. |
| `delay_between_requests` | 0.5 | Seconds between requests. Being polite costs nothing and avoids rate limits. |

---

## `config/keywords.yaml`

How the scanner decides what to show you. There is no language model in the scoring. Every job gets a number by adding up the rules below, so two scans of the same job always agree and you can always work out why something did or did not appear.

**The score, in order.**

1. If any `exclude_terms` phrase appears in the title, the job is dropped immediately. Nothing else is considered.
2. If no `title_terms` phrase appears in the title, the job is dropped. This is the gate that keeps the board small.
3. Points are added: the single highest-weighted title match, plus every seniority match found, plus the best location match.
4. The location rules are applied.
5. Jobs scoring `minimum_score` or above are kept.

Matching is whole-word and case-insensitive throughout, and it handles multi-word phrases. `analyst` matches "Senior Analyst" but not "analytical".

### `minimum_score`

A single number, the cut-off. Start where `/setup` left it and adjust after your first real scan. Too many irrelevant roles: raise it, or tighten `title_terms`. Too few: lower it, or add terms.

### `title_terms`

The heart of the file, written as `phrase: weight`. Only the single highest-weighted match counts, so listing overlapping phrases such as `product manager` and `manager` cannot double-score the same job. The matched phrase also becomes the job's family on the dashboard, and the Family filter chips are built from the phrases the latest scan actually matched, so the row changes as this list does.

A useful scale:

| Weight | Meaning |
|---|---|
| 10 | Exactly the job you are looking for |
| 7 | A close neighbour you would seriously consider |
| 4 | Adjacent, worth seeing, not what you are hunting |

Ten to twenty terms that genuinely describe your targets beats a hundred that do not. Include the Danish and the English wording for each title, since Danish employers advertise in both.

An empty `title_terms` drops every job, and validation says so.

### `seniority_terms`

Points added on top when the title carries a level. Unlike title terms, **every** match counts, so "Senior Manager" scores both lines. Negative weights push a level down the board without excluding it outright, which is usually better than a hard veto because you still see what is there. The highest-weighted match is shown as the job's seniority on the dashboard.

### `location_terms`

Points for where the job is, scored against whatever location string the hiring system supplied. That is sometimes a city, sometimes a country, and sometimes nothing at all. The best single match counts, and it becomes the job's region on the dashboard, which is where the Region filter chips come from: they list the regions present in the latest scan, with "Other" and "Unknown" last.

Two switches sit with it, and they divide the work by whether the job states a location at all. Only one of them ever applies to a given job:

| Key | Default | Effect |
|---|---|---|
| `require_location_match` | `true` | Applies to jobs that state a location, which in practice means the jobs read from an employer's own hiring system. Such a job is dropped when its location matches no term, even with a perfect title, so a New York posting from a Copenhagen company stays off your board. Set to `false` to see everything, in which case unmatched locations are labelled "Other". |
| `allow_unknown_location` | `true` | Applies to jobs that state no location, and decides them alone: the switch above never sees them. A kept job is scored with no location points and labelled "Unknown". Jobindex search results carry no location field, so every aggregator job reaches your board through this switch, and setting it `false` removes almost all of them. Recommended `true`, because a missing location is usually a data gap rather than a foreign job. |

Set a neighbouring city to `0` to keep it visible without it scoring. Delete it to have it fail the location rule.

### `exclude_terms`

A plain list, and a hard veto: any match in the title drops the job before scoring. Keep it short. An over-eager veto is invisible, because you never see what it removed.

### `aggregator_queries`

The search terms sent to every `aggregator` board in `sources.yaml`. One search per term per board, so keep the list short: five to ten broad terms works better than fifty narrow ones. The boards do the broad search, and the scoring rules above do the narrowing. Search in both languages, since Danish employers advertise in both.

If you have aggregators configured and this list is empty, validation warns you that those boards will be skipped.

---

## Environment variables

Set these only if you need to. Nothing else in the kit reads a path, a port, or a setting from anywhere but `app/config.py`.

| Variable | Default | Effect |
|---|---|---|
| `JOBKIT_HOST` | `127.0.0.1` | The address the local server binds. Only loopback names are accepted (`127.0.0.1`, `localhost`, `::1`); the server refuses anything else, because it holds personal data and has no login. |
| `JOBKIT_PORT` | `8765` | The port. Change it when something else on your machine already uses 8765. |
| `JOBKIT_AGENT_CLI` | `codex` | The command the dashboard buttons launch. Set it to `claude` or any other agent CLI to use that instead. |

To set one for a single run, give it to the dashboard generator as well as the server, because `dashboard.html` bakes in the server address at generation time and shows the read-only banner when the two disagree:

```bash
JOBKIT_PORT=8790 python3 app/dashboard.py && JOBKIT_PORT=8790 python3 app/server.py
```

Exporting the variable once in the shell has the same effect for every later command in that window. [TROUBLESHOOTING.md](TROUBLESHOOTING.md) covers what the mismatch looks like.

The server also takes `--host` and `--port` flags, which override the variables. They do not reach the dashboard generator, so a port set that way still needs `JOBKIT_PORT` when you rebuild the page.

# job-search-kit: project instructions

You are working in a job-search toolkit. It scans job sources, keeps one tracker of everything applied to, and turns a job ad plus the user's master CV into a tailored CV and cover letter.

**Before any CV or cover-letter work, read `codex/methodology.md` in full.** It is the authoritative workflow, including the honesty rules and the five Winnability levers. Nothing in this file overrides it.

---

## Folder map

```
config/          user-editable configuration (see the contract below)
my-cvs/          the user's master CVs (PDF, DOCX, or Markdown). Source of all facts.
templates/       cv_template.md and cl_template.md, copied into each output folder
outputs/         one folder per application: "outputs/<Company> - <Role>/"
data/            runtime state, gitignored apart from the seed
  tracker.json     the tracker DB, single source of truth for status
  tracker.seed.json the empty schema the tracker is created from. Ships with the repo.
  latest_scan.json most recent scan result
  dismissed.json   scan records the user rejected during scan review
  jds/<n>.md       captured job description for tracker entry <n>
  history/         archived scans
app/             the Python tools
codex/           methodology and the prompts installed as slash commands
chatgpt-fallback/ optional guide for drafting in plain ChatGPT when away from this machine
dashboard.html   generated browser view of the tracker
```

## The config contract

`app/config.py` is the only place that resolves paths, ports, and settings. Never hardcode a path, a port, or a personal detail anywhere else, and never read a path from memory when `config.py` exposes it.

Three user-editable files, created by the installer from their `.example` counterparts:

| File | Holds |
|---|---|
| `config/profile.md` | Name, contact block, initials, languages, location, work authorisation |
| `config/sources.yaml` | Employers, ATS boards, and aggregators to scan |
| `config/keywords.yaml` | Scoring terms for the scanner |

The example profile carries realistic-looking values, not obvious blanks, so test it the same way `/setup` does rather than by eye:

```bash
grep -c "Jane Doe\|jane.doe@example.com" config/profile.md
```

A count above 0, or a missing file, means the install has not been personalised. Stop and ask the user to run `/setup` or fill the file in by hand before drafting anything. `app/md_parse.py` refuses to render in that state as well, so a draft that slips past this check still cannot become a document.

The prompts in `codex/prompts/` become slash commands once copied into the Codex prompts directory:

```bash
mkdir -p ~/.codex/prompts && cp codex/prompts/*.md ~/.codex/prompts/
```

That gives `/setup` (first-run configuration: profile, keywords, employers), `/apply`, `/track-job`, `/scan-review`, and `/status`. Re-copy after editing a prompt.

Status values, defined in `config.py` as `STATUS_ENUM`:

`Pipeline` → `Review` → `Reviewed` → `Submitted` → `Interview` → `Offer` → `Closed` / `Lost`

`Pipeline` means tracked but not drafted. `Review` means documents exist and are waiting on the user. Only the user moves anything to `Submitted`.

---

## Running the Python tools

All commands run from the repo root with the virtual environment active.

```bash
cd /path/to/job-search-kit
source .venv/bin/activate            # first time: python3 -m venv .venv && pip install -r app/requirements.txt
```

| Purpose | Command |
|---|---|
| Scan configured sources | `python3 app/scanner.py` |
| Add a job by URL | `python3 app/track_job_cli.py "<url>"` |
| Add a job manually | `python3 app/track_job_cli.py --manual --url "<url>" --role "<role>" --company "<company>"` |
| Attach JD and contact | `python3 app/track_job_cli.py --enrich --entry <n> --jd-src <file> --jd-status ok` |
| Dismiss a scanned job | `python3 app/track_job_cli.py --dismiss <scan-id>` |
| Undo a dismissal | `python3 app/track_job_cli.py --undismiss "<url>"` |
| Style gate before rendering | `python3 app/style_check.py "outputs/<Company> - <Role>"` |
| Render DOCX | `python3 app/render_docx.py "outputs/<Company> - <Role>"` |
| Render PDF | `python3 app/render_pdf.py "outputs/<Company> - <Role>"` |
| Rebuild the dashboard | `python3 app/dashboard.py` |
| Pipeline statistics | `python3 app/tracker_stats.py` |

The table is the intended contract. If a command is not found, run `ls app/` and `python3 app/<file> --help` rather than guessing; the module that exists wins over this table, and tell the user about the mismatch.

Status changes go through `app/tracker_core.py`, never by hand-editing the JSON:

```bash
python3 -c "
from app import tracker_core
tracker_core.patch_entry(12, {'status': 'Review'})
"
```

Confirm the signature before first use in a session:

```bash
python3 -c "from app import tracker_core; help(tracker_core.patch_entry)"
```

**Rebuild the dashboard at the end of anything that changed the tracker.** The browser view is stale otherwise.

---

## Tracker rules

- `data/tracker.json` is the single source of truth for status, outcomes, and history. Read status only from it. Never keep a parallel status list in a Markdown file, and never trust one you find.
- Change only the entry you were asked to change, and only the fields the task calls for. Never bulk-rewrite statuses.
- Never move an entry to `Submitted`, `Interview`, `Offer`, or `Lost` on your own initiative. Those reflect real-world events only the user knows about.
- Every write goes through `app/track_job_cli.py` or `app/tracker_core.py` so the schema and history stay valid.

## Honesty rules, short form

The full versions are in `codex/methodology.md`. They are not negotiable.

1. Never invent experience, employers, clients, metrics, certifications, tools, or contacts. Every fact traces to `my-cvs/`, `config/profile.md`, or the user's own answer.
2. Full-ownership verbs (Built, Led, Designed, Owned) only for work the user did or directed. Shared work gets Contributed, Supported, Advised. When in doubt, hedge.
3. Numbers are copied verbatim from the user's own CV. Do not recompute, round, or restyle them.
4. When the fit gate returns STOP, do not draft. Report the disqualifier and the honest ceiling, and let the user decide.
5. When a claim needs a number or a source you do not have, write `[NEEDS INPUT: what and from where]` and raise it, rather than approximating.
6. The application is written in the language of the job ad. There is no default language.
7. Never submit an application anywhere. You produce files; the user sends them.

## Working style

- Write in calm peer-level prose. No hype adjectives.
- No em dashes in prose. That covers the generated CVs and cover letters, which `app/style_check.py` enforces, the repo's Markdown files, and the sentences the tools print to the terminal. Code is not prose and is exempt: the dashboard uses an em dash as its glyph for an empty table cell, and comments in several files use one to separate a filename from its description. Leave those alone; the rule is about what a reader sees in a document, not about the character.
- Ask only the questions that change the output, and ask them in one batch rather than one at a time.
- Author documents in Markdown, generate DOCX and PDF once at the end, and never edit a generated DOCX directly.
- The user's private contact details go in the generated documents and nowhere else. Do not put them in commit messages, logs, URLs, or any request body.
- The runtime files in `data/` are gitignored, because they hold real personal data: `tracker.json`, `latest_scan.json`, `dismissed.json`, `history/`, and `jds/`. Keep it that way. `data/tracker.seed.json` is the one file there that ships with the repo, by design, and it holds no personal data.

# Troubleshooting

Ordered roughly by when you would hit them. Every entry names the message you actually see, what causes it, and what to do. Run every command from the repo folder.

Most commands below need the kit's Python environment active. If a command fails with `ModuleNotFoundError: No module named 'requests'` or similar, you forgot this line:

```bash
source .venv/bin/activate
```

- [Installing](#installing)
- [Starting the dashboard](#starting-the-dashboard)
- [Scanning](#scanning)
- [The dashboard looks empty](#the-dashboard-looks-empty)
- [Codex commands](#codex-commands)
- [Rendering documents](#rendering-documents)
- [Tracking jobs](#tracking-jobs)
- [Not on a Mac](#not-on-a-mac)

---

## Installing

### `python3 is not installed`

The full message names a version:

> Setup stopped: python3 is not installed. Install Python 3.10 or newer from python.org, then run this again.

Install from [python.org/downloads](https://www.python.org/downloads/), then close Terminal, open a new window, and run `bash install.sh` again. A new window matters: the old one still has the old settings.

### `Python 3.9 is too old`

> Setup stopped: Python 3.9 is too old. This kit needs 3.10 or newer.

Same fix. Note that macOS keeps its own system Python and a newer one can sit beside it. After installing, `python3 --version` in a fresh window should show the new number. If it does not, the installer put it somewhere your shell does not look, and reinstalling from the python.org package (not from a code editor's bundled Python) usually settles it.

### `package installation failed`

Almost always the network. Check your connection and run `bash install.sh` again. The installer is safe to run any number of times: it reuses the environment it already made, and it never overwrites a config file you already have.

### The Codex commands did not appear

`install.sh` copies every `.md` file in `codex/prompts/`, which is five files: `/setup`, `/apply`, `/track-job`, `/scan-review`, and `/status`. If you answered `n` to the question, or Codex was open while they were copied, copy them and restart Codex:

```bash
mkdir -p ~/.codex/prompts && cp codex/prompts/*.md ~/.codex/prompts/
```

---

## Starting the dashboard

### `the Python environment is missing`

`start.command` could not find `.venv/bin/python3`. The installer never finished, or the folder was moved and repacked without it. Open Terminal in the folder and run `bash install.sh`.

### `the server did not come up within 10s`

`start.command` waits ten seconds for the server to write its PID file, then gives up and tells you where the log is. Read the last lines of it:

```bash
tail -20 "${TMPDIR:-/tmp}/job-search-kit-server.log"
```

The two usual causes are below.

### `Could not start on 127.0.0.1:8765 ... Another copy of the server is probably already running`

Something already holds the port. Either an earlier server of your own that lost its PID file, or an unrelated program.

Find out which process it is:

```bash
lsof -i :8765
```

If it is a stray copy of this kit, stop it:

```bash
kill $(cat .server.pid) 2>/dev/null || pkill -f "app/server.py"
```

If it is something else you need, move the kit instead:

```bash
JOBKIT_PORT=8790 bash start.command
```

Set `JOBKIT_PORT` the same way every time afterwards, or the dashboard's editing mode will not recognise the origin.

### The dashboard says the server is already running, but the page will not load

`start.command` accepts a running server only when the recorded process is alive **and** `/api/health` answers on the configured port, so a stale `.server.pid` no longer fools it: it deletes the file and starts a fresh server. If you still see the message, something is answering on that port and it is not this kit, or a hung copy of the server is holding it. Find out which:

```bash
lsof -i :8765
```

Then stop the stray copy and start again:

```bash
pkill -f "app/server.py"
bash start.command
```

### macOS refuses to open `start.command`

Gatekeeper blocks files that came from the internet. Right-click the file, choose Open, and confirm in the dialog. macOS remembers the decision for that file.

---

## Scanning

### `Configuration error. Missing config/sources.yaml`

The scanner will not invent a configuration. It prints the exact copy command:

```bash
cp config/sources.example.yaml config/sources.yaml
cp config/keywords.example.yaml config/keywords.yaml
```

Then run `/setup` in your agent to fill them in properly, or edit them by hand using [CONFIGURATION.md](CONFIGURATION.md).

### `Configuration error. Fix the following and try again:`

A list of specific problems: an unknown `ats` value, a missing `board_token`, a `url_template` with no `{query}`, a weight that is not a number, an empty `title_terms`. Each line names the file and the entry. Fix them, then check without touching the network:

```bash
python3 app/scanner.py --dry-run
```

### A source shows `failed` on the Sources tab

Click through to the reason, or read it in the scan output. A failure never stops the scan: the other sources still ran.

| Reason it gives | What it means | Fix |
|---|---|---|
| `returned HTTP 404` | The board token is wrong, or the company left that system. | Open their careers page and read the token out of the URL again. See the token table in [CONFIGURATION.md](CONFIGURATION.md). |
| `returned dict, expected a list. If this company is on Lever's EU service, add region: eu` | Exactly that. | Add `region: eu` under that employer in `config/sources.yaml`. |
| `returned no 'jobs' key` | Greenhouse or Ashby answered, but not with a job board. Usually a wrong token. | Recheck the token. |
| `Request to ... failed` | Network, DNS, or a timeout. | Try again. If one source times out repeatedly, raise `timeout_seconds` in `settings`. |
| `Unknown ats 'workday'` | Only `greenhouse`, `lever`, `ashby`, and `smartrecruiters` are supported. | Remove the entry and track that employer's roles by hand with `/track-job`. |

### A SmartRecruiters source shows `empty` and never has jobs

This is the trap worth knowing. SmartRecruiters answers HTTP 200 for a company it has never heard of, returning about 50 bytes containing `"totalFound":0`. The scanner sees a valid, empty response and honestly records `empty`, not `failed`. A wrong token therefore looks like a real company that happens to be hiring nobody, forever.

Check the token by hand. The token is case-sensitive, so `Nordisk` and `nordisk` are different:

```bash
curl -s "https://api.smartrecruiters.com/v1/companies/<token>/postings?limit=1&country=dk" | head -c 200
```

A real company returns a `totalFound` above zero and several hundred bytes of job data. `"totalFound":0` with a very short body means the token is wrong. Take the exact spelling from the address bar of `jobs.smartrecruiters.com/COMPANY`.

### Jobnet and TheHub always say `manual`

Correct and permanent. Neither can be read honestly, so the scanner records their search URLs instead of pretending to scan them. See "What `manual` means" in [CONFIGURATION.md](CONFIGURATION.md). Their search links live under `search_urls` in `data/latest_scan.json`, and the Sources tab shows them as Search links in the Endpoint column, so those two boards are one click away in your browser.

### The scan qualifies almost nothing

Read the numbers it printed. `Jobs seen` high and `Qualified` near zero means the scoring is too tight, not that there is nothing out there. In `config/keywords.yaml`, in this order:

1. Lower `minimum_score` by two or three and rerun.
2. Add title wording you actually see in adverts, in both Danish and English.
3. Check `exclude_terms` for something too broad. A veto is invisible: you never see what it removed.
4. If Jobindex contributes nothing, confirm `allow_unknown_location: true`. Jobindex results carry no location field, so `false` drops every one of them.

`Jobs seen` near zero instead means the sources are not returning anything, which is the `failed` and `empty` section above.

### The scan qualifies far too much

Raise `minimum_score`, cut the weight-4 title terms, or add a seniority term with a negative weight for the levels below you. Then run `/scan-review`, which is the judgment pass the arithmetic cannot do.

---

## The dashboard looks empty

### Yellow banner: "Stats require the local server"

You opened `dashboard.html` from Finder, so the page is running from a `file://` address and cannot call the API. The funnel, duration, and aging analytics are computed by the server.

Double-click `start.command` instead, and check the browser address bar reads `127.0.0.1:8765`.

The same cause explains a banner on the Tracker tab, disabled status dropdowns, disabled Author buttons, and a Refresh button that copies a command to your clipboard rather than launching anything. The command it copies is `python3 app/scanner.py && python3 app/dashboard.py`: paste it into Terminal in the repo folder with the environment active, then reload the page and run `/scan-review` in your agent.

### "No roles match the current filters"

Filters are active on the Jobs tab. Click any highlighted chip to clear it, and empty the search box. If it persists with no filters, the scan itself qualified nothing; see the scanning section above.

### "No tracked applications yet"

Nothing has been tracked. Add something with `/scan-review`, `/track-job`, or the Track button on the Jobs tab. The Sankey on the Sources tab shows the same message for the same reason.

### The dashboard shows old data

It is a generated file. Rebuild it after anything that changed the tracker:

```bash
python3 app/dashboard.py
```

`start.command` does this for you on every launch, so quitting the browser tab and double-clicking it again is the non-technical route.

### The Files column shows dashes even though the documents exist

The Files column reads four fields on the tracker record: `cv_docx`, `cv_pdf`, `cl_docx`, and `cl_pdf`. `/apply` writes all four, along with `cv_folder`, in the same step that moves the entry to `Review`. A dash means the documents were rendered outside that flow, or the entry was patched before the files existed. The files themselves are fine, in `outputs/<Company> - <Role>/`.

To fill them in by hand, give the repo-relative paths, which is what the server serves under `/outputs/`:

```bash
python3 -c "
from app import tracker_core
folder = 'outputs/Nordisk Firma - Operations Lead'
tracker_core.patch_entry(12, {
    'cv_folder': folder,
    'cv_docx':   folder + '/CV_Nordisk_Firma_Operations_Lead_JD.docx',
    'cv_pdf':    folder + '/CV_Nordisk_Firma_Operations_Lead_JD.pdf',
    'cl_docx':   folder + '/CoverLetter_Nordisk_Firma_Operations_Lead_JD.docx',
    'cl_pdf':    folder + '/CoverLetter_Nordisk_Firma_Operations_Lead_JD.pdf',
})
"
python3 app/dashboard.py
```

Use the filenames the renderers actually printed. `JD` there is the `Initials` value from `config/profile.md`, so yours will differ.

---

## Codex commands

### `/apply` and the others are not in the list

The prompt files were never copied into Codex's prompts folder, or Codex was not restarted afterwards. Check what is there:

```bash
ls ~/.codex/prompts/
```

You want `apply.md`, `scan-review.md`, `setup.md`, `status.md`, and `track-job.md`. If they are missing:

```bash
mkdir -p ~/.codex/prompts && cp codex/prompts/*.md ~/.codex/prompts/
```

Then quit Codex and start it again. It reads that folder at startup.

Re-copy after editing any prompt in `codex/prompts/`, since the copy is what runs, not the original.

### The agent says the toolkit is not installed

`/setup` checks for `.venv` and the three config files before it does anything, and stops if any are missing rather than working around them. Run `bash install.sh`, then start `/setup` again.

### The agent will not draft, and asks you to fill in the profile

`config/profile.md` still holds the example identity, or the file is missing. The check is a literal one, for `Jane Doe` and for an email ending in `@example.com`, so you can run it yourself:

```bash
grep -c "Jane Doe\|jane.doe@example.com" config/profile.md
```

Anything above `0` is an unfinished install. Run `/setup`, or open the file and replace the values by hand. See [CONFIGURATION.md](CONFIGURATION.md).

### `python3 app/render_docx.py` stops with a message about the example identity

Same cause, one step later. The renderers repeat the check themselves, so a draft written before the profile was finished cannot quietly become a Word file in someone else's name. Fix the profile and rerun the render; the Markdown sources you already wrote are untouched.

### The agent stops at the fit gate with STOP

Working as intended. The advert carries a hard requirement your record does not meet, and no CV can close it, so it reports the disqualifier and the honest ceiling rather than spending an application. You can tell it to draft anyway. Read its reason first: it is usually right, and it is telling you something a rejection email would not.

---

## Rendering documents

### A warning about a missing profile key

The renderer prints one line per token it could not fill, naming the key and the token, for example a warning that the profile is missing `phone`, leaving `{{PHONE}}` blank.

The template asked for a value `config/profile.md` does not have. The document still renders, with an empty space where that value should be, and a literal `{{PHONE}}` never reaches the file. That is the point of the warning: it is a silent gap otherwise.

Add the key to `config/profile.md`, in `Key: value` form, and re-render:

```bash
python3 app/render_docx.py "outputs/Nordisk Firma - Operations Lead"
python3 app/render_pdf.py  "outputs/Nordisk Firma - Operations Lead"
```

If you deliberately do not want that value in your documents, delete the `{{TOKEN}}` from the Markdown source instead of leaving the warning to repeat.

### The generated file is named after the Markdown source

The renderers build the filename from the output folder, which the workflow names `outputs/<Company> - <Role>/`, so `cv_x.md` in `outputs/Acme Bank - Analyst/` renders as `CV_Acme_Bank_Analyst_JD.docx`. A folder name with no ` - ` separator in it gives them nothing to work from, so they fall back to naming each output after its source. Rename the folder to the `<Company> - <Role>` shape and re-render.

A note that your profile has no `Initials` key means the same filenames, minus the initials at the end. Add `Initials: JD` to `config/profile.md` and re-render.

### `No CV or cover-letter markdown sources found in: ...`

The renderer looks inside a folder for `.md` files whose names start with `cv`, `cl`, or `cover`, in any case. A file called `application.md` or `draft_final.md` is ignored. Rename it, or pass the file directly:

```bash
python3 app/render_docx.py "outputs/Nordisk Firma - Operations Lead/cv_nordisk_firma_operations_lead.md"
```

Also check the path you typed. Folder names contain spaces and a hyphen, so they need the quotation marks.

### Asterisks or stray `**` appear in the Word file

The Markdown parser is deliberately narrow, and anything outside its dialect prints literally. It supports headers `#` through `####`, an italic line alone on its line as `_text_`, a bold lead-in line that **starts** with `**Label:** value`, dash bullets, and `|||` alone on a line to split a run of bullets into two columns. There is no mid-sentence bold, no tables, no links, and no block quotes. The prompts tell your agent to keep dash bullets to list sections such as Highlights and Core Competencies, which is a style rule rather than a parser limit.

The most common single mistake is writing `- **Label:** value`. The leading dash disables the lead-in rule and the asterisks print. Remove the dash.

Check any generated file:

```bash
python3 - <<'PY'
import zipfile, glob
for f in glob.glob("outputs/Nordisk Firma - Operations Lead/*.docx"):
    xml = zipfile.ZipFile(f).read("word/document.xml").decode()
    print(f, "literal asterisks:", xml.count("*"))
PY
```

The count must be zero.

### The PDF is not in Garamond

The PDF renderer looks for a Garamond TrueType file in the usual font folders and falls back to Times when it finds none, so the document still renders cleanly everywhere. It says so when it happens, printing `Garamond not found, using Times.` before the render. Installing a Garamond or EB Garamond font and re-rendering fixes it; [SETUP.md](../SETUP.md) names a free one. The DOCX is unaffected: it names Garamond and lets Word substitute on the reader's machine.

---

## Tracking jobs

`app/track_job_cli.py` communicates by exit code, which is what your agent reads.

| Exit | Meaning | What to do |
|---|---|---|
| 0 | Added or enriched | Nothing. The message names the entry number. |
| 1 | Already tracked | The message names the existing entry. |
| 2 | Bad input, or entry not found | Read the message; usually a missing `--role` or a wrong entry number. |
| 3 | Internal error | Read the message. Worth reporting. |
| 4 | `NOT_IN_SCAN` | The URL is not in the latest scan, which is normal for a job you found yourself. Add it in manual mode. |

Manual mode:

```bash
python3 app/track_job_cli.py --manual \
  --url "https://example.com/jobs/12345" \
  --role "Operations Lead" \
  --company "Nordisk Firma"
```

Never hand-edit `data/tracker.json`. Every write goes through the CLI or `app/tracker_core.py`, which is what keeps the history array valid, and the history is what the Stats tab and the Sankey are computed from.

If a status is genuinely wrong, change it in the dashboard dropdown or through the tracker module:

```bash
python3 -c "
from app import tracker_core
tracker_core.patch_entry(12, {'status': 'Submitted'})
"
python3 app/dashboard.py
```

---

## Not on a Mac

### A dashboard button returns "Opening a terminal automatically only works on macOS"

The response includes the exact shell command to run instead. Copy it into a terminal in the repo folder. This affects the Refresh button and the two Author buttons; everything else on the dashboard works normally.

### Starting the server

```bash
source .venv/bin/activate
python3 app/server.py
```

On Windows, use `.venv\Scripts\activate` in place of the `source` line. Leave the window open and visit `http://127.0.0.1:8765/`. Stop it with Control and C, which cleans up the PID file on its way out.

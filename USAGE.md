# Using the kit

A job search works better as a routine than as a burst. The kit is built around one loop you run about once a week, plus applying whenever a role is worth the effort. This page is that loop.

Everything below assumes the setup in [SETUP.md](SETUP.md) is done.

- [The weekly loop](#the-weekly-loop)
- [1. Scan](#1-scan)
- [2. Triage with /scan-review](#2-triage-with-scan-review)
- [3. Track anything you found yourself](#3-track-anything-you-found-yourself)
- [4. Tailor with /apply](#4-tailor-with-apply)
- [5. Read the documents, then submit them yourself](#5-read-the-documents-then-submit-them-yourself)
- [6. Keep statuses current](#6-keep-statuses-current)
- [7. Read the Sankey](#7-read-the-sankey)
- [The five commands](#the-five-commands)
- [Running the tools by hand](#running-the-tools-by-hand)
- [What the kit will never do](#what-the-kit-will-never-do)

---

## The weekly loop

```
   scan  ->  triage  ->  track  ->  tailor  ->  read and submit  ->  update status
    ^                                                                     |
    +---------------------------------------------------------------------+
```

Scanning is free and takes a few minutes. Triage is a short conversation. Tailoring is the expensive part, in your time and your agent's, so it happens once per role you actually want.

---

## 1. Scan

Two ways, same result.

**From the dashboard.** Click **Refresh from all boards**, top right. A terminal window opens, runs the scan, rebuilds the dashboard, and hands over to your agent for the triage in step 2. Reload the dashboard in your browser when it finishes.

**From Terminal**, in the repo folder:

```bash
source .venv/bin/activate
python3 app/scanner.py
```

Either way the scan reads every employer in `config/sources.yaml`, searches Jobindex for each term in `aggregator_queries`, scores everything against `config/keywords.yaml`, drops anything already in your tracker or on your dismissed list, and writes the survivors to `data/latest_scan.json`. A timestamped copy goes into `data/history/`.

The summary it prints is worth reading:

```
Scan finished 2026-08-20T19:39:05Z
  Sources:     11 of 11 succeeded (2 manual, 0 failed)
  Jobs seen:   612
  Qualified:   47 (12 new)
  Duplicates:  9 already in tracker or dismissed
```

`manual` sources are the ones that cannot be read honestly and were not scanned. They still count towards the succeeded total, which only means no source errored. The Sources tab shows each of them with Search links, one per query, that open the search you would have run. `failed` sources are worth a look in [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md), though a failure never stops the rest of the scan.

To check your configuration without touching the network, for instance after editing `keywords.yaml`:

```bash
python3 app/scanner.py --dry-run
```

---

## 2. Triage with `/scan-review`

The scanner matches words in job titles. It cannot tell a real fit from a coincidence, so this step is where the judgment happens. Start your agent in the repo folder and run:

```
/scan-review
```

It reads the scan, drops anything already tracked or dismissed, reads your profile and your master CV for what you actually are, and gives every remaining hit a KEEP or a DISMISS with a one-clause reason. Wrong seniority, wrong function behind a matching title, a location you cannot take, the same posting seen twice on different boards: all of it goes.

It shows you the table and stops. Nothing is written until you reply. Change any row you disagree with, then approve. Keepers are added to the tracker at status `Pipeline`. Dismissals are recorded in `data/dismissed.json` so the same role never reaches you twice.

You can also do this by hand on the Jobs tab: **Track** adds a role, **Disregard** dismisses it, and **Show dismissed** with **Undo** reverses a mistake. Both buttons need the local server running.

---

## 3. Track anything you found yourself

For a role you saw on LinkedIn, heard about from someone, or found on Jobnet:

```
/track-job https://example.com/jobs/12345
```

It fetches the posting, extracts the role, the company, the location, and the deadline, saves the full job description to `data/jds/<n>.md`, and captures a named hiring contact only when the posting actually names one. A guessed email is worse than no email, so it never guesses one.

When the page needs a login, which is common on LinkedIn, it asks you to paste the text instead of quietly saving an empty record.

A LinkedIn saved-search link that carries several job IDs is handled in one go, one entry per role.

---

## 4. Tailor with `/apply`

For one role at a time, using its tracker entry number:

```
/apply 12
```

A job URL works too, and so does no argument at all, in which case it offers your current `Pipeline` entries. From the dashboard you can instead press one of the two buttons in the Author column of the Tracker tab: **CV+CL (full)** runs the same workflow, **CV+CL (quick)** runs it with a shorter question round. Both open a terminal session and need an apply link on the record.

What happens, in order:

1. **The fit gate.** Before any writing, it checks the advert's hard requirements against your real record: a carried revenue quota, language fluency, domain tenure, location and work authorisation, seniority band, and any mandatory licence. It returns PASS, CONDITIONAL, or STOP. A STOP means no CV can close the gap, and it will tell you the honest ceiling and stop there rather than spending an application on it. Overriding a STOP is your call, not its own.
2. **Analysis.** Keyword map, an ideal-candidate profile, a gap map against your real evidence, and one positioning thesis. None of this reaches the documents.
3. **Two or three questions.** Only about gaps that would change the draft, all in one message. Answer them properly; this is usually where experience your master CV never captured comes out.
4. **Drafting.** It creates `outputs/<Company> - <Role>/`, copies the two templates in, and writes `cv_<slug>.md` and `cl_<slug>.md` in the language of the advert.
5. **Twenty-five consistency checks**, run against the Markdown before anything is generated. The ones that catch the most: no volunteered weakness anywhere in either document, no em dashes, one single identity across the tagline, the profile, and the letter opening, and no leftover planning comments.
6. **Rendering.** Each source file produces a DOCX and a PDF beside it, at 11pt with 1.5 cm margins, named `CV_<Company>_<Role>_<INITIALS>` and `CoverLetter_<Company>_<Role>_<INITIALS>` from the folder name and the initials in your profile. A CV is at most two pages, a cover letter at most one. The DOCX always asks for Garamond. The PDF uses Garamond when a Garamond font is installed on your machine, and a standard serif otherwise, printing a note on screen when it falls back.
7. **Scoring.** A recruiter-style craft score per dimension with a quote as evidence, plus a Winnability score out of five: fit gate, no concession, correct language, a warm hook, and a single identity. High-impact fixes are applied without asking and the files are regenerated.
8. **Tracker update.** The entry moves to `Review`, which means the documents exist and are waiting on you, the four file paths are written to the record so the Files column links them, and the dashboard is rebuilt.

If it writes `[NEEDS INPUT: ...]` anywhere, that is deliberate. It needed a number or a source it did not have and refused to approximate. Resolve those before you send anything.

---

## 5. Read the documents, then submit them yourself

Open the four files in `outputs/<Company> - <Role>/`. Read the PDFs, since that is closest to what a recruiter sees.

Read for three things:

- **Facts.** Every number, employer, client, tool, and certification should be something you recognise. If you do not recognise it, cut it and say so.
- **Verbs.** "Led", "Built", and "Owned" belong to work you did or directed. Shared work should read "Contributed" or "Supported".
- **Voice.** Read it aloud. Anything you would not say in an interview should not be in a document you sign.

For a change, edit the `.md` file, never the DOCX, then re-render:

```bash
source .venv/bin/activate
python3 app/render_docx.py "outputs/Nordisk Firma - Operations Lead"
python3 app/render_pdf.py  "outputs/Nordisk Firma - Operations Lead"
```

Then apply on the employer's own site, in your own name, with the PDF unless they ask for Word.

---

## 6. Keep statuses current

The tracker is only useful if it is true. On the Tracker tab, the Status dropdown writes straight to `data/tracker.json` and records the change in that record's history, which is what the Stats and Sources tabs are computed from.

| Status | Means |
|---|---|
| `Pipeline` | Tracked, nothing drafted. |
| `Review` | Documents exist and are waiting on you. `/apply` sets this. |
| `Reviewed` | You have read them. Not sent. |
| `Submitted` | You sent it. Only you can set this. |
| `Interview` | In process. |
| `Offer` | An offer is on the table. |
| `Closed` | Ended without a rejection, for instance you withdrew or the role was pulled. |
| `Lost` | Rejected. |

Also on that tab: **Rank** for a manual priority order across everything still at `Pipeline`, `Review`, or `Reviewed` (sort by Rank ascending first, then use the arrows, or click a rank number to type one), a **Todo** field that saves when you click away, and a **Files** column linking the generated documents.

To see where things stand without opening the browser:

```
/status
```

It reads the tracker, gives you counts by status, the entries where the next move is yours, and anything that has been sitting too long: documents waiting at `Review`, more than three weeks at `Submitted` with no reply, or a deadline inside a week. It changes nothing.

---

## 7. Read the Sankey

The Sources tab opens with the pipeline flow diagram. Each tracked role is counted once, at the furthest stage it ever reached, so moving a record backwards does not distort it.

Read it left to right. Four stages across the top, `Pipeline`, `Review`, `Submitted`, `Interview` (`Reviewed` is folded into `Review`), and four outcomes down the right: Offer, Open, Lost, and Closed. Each node shows its count, its share of everything you have tracked, and the step-through rate from the stage before it.

What to look for:

- **A thick band exiting at `Pipeline`.** You are tracking roles you never write for. Either your keyword rules are too loose or you are hoarding.
- **A thick band exiting at `Review`.** Documents are being written and never sent. That is the most expensive leak in the diagram.
- **A thin band from `Submitted` to `Interview`.** The applications are going out and not landing. That is a positioning problem, not a volume problem, and more applications will not fix it.
- **Everything Open.** Too early to read anything. Come back after a dozen submissions.

The Stats tab underneath has the same pipeline as numbers: the funnel, median days per transition, and an aging list flagging records past their threshold.

---

## The five commands

Type these inside your agent, in the repo folder. They come from `codex/prompts/`, and re-copying that folder is how you update them after an edit.

| Command | Argument | What it does | Writes |
|---|---|---|---|
| `/setup` | none | Interviews you, finds and verifies employers, writes your three config files, runs the first scan. Shows the full plan and waits for a yes. | `config/profile.md`, `config/sources.yaml`, `config/keywords.yaml` |
| `/scan-review` | none | Triages the latest scan with judgment, presents a KEEP or DISMISS table, waits for your approval. | `data/tracker.json`, `data/dismissed.json` |
| `/track-job` | a job URL | Fetches the posting, captures the description and any named contact, adds one tracker entry at `Pipeline`. | `data/tracker.json`, `data/jds/<n>.md` |
| `/apply` | entry number, URL, or nothing | Fit gate, analysis, questions, both documents, 25 checks, render, score, entry to `Review`. | `outputs/<Company> - <Role>/`, one tracker entry |
| `/status` | none | Reads the pipeline and reports it. Changes nothing. | nothing |

---

## Running the tools by hand

You never have to, but the dashboard buttons are only shortcuts to these. Run them from the repo folder with the environment active:

```bash
source .venv/bin/activate
```

| Purpose | Command |
|---|---|
| Scan the configured sources | `python3 app/scanner.py` |
| Check the config, no network | `python3 app/scanner.py --dry-run` |
| Add a job by URL | `python3 app/track_job_cli.py "<url>"` |
| Add a job the scan never saw | `python3 app/track_job_cli.py --manual --url "<url>" --role "<role>" --company "<company>"` |
| Disregard a job the scan found | `python3 app/track_job_cli.py --dismiss "<scan-id>"` |
| Put a disregarded job back | `python3 app/track_job_cli.py --undismiss "<url>"` |
| Check a draft before rendering | `python3 app/style_check.py "outputs/<Company> - <Role>"` |
| Render DOCX | `python3 app/render_docx.py "outputs/<Company> - <Role>"` |
| Render PDF | `python3 app/render_pdf.py "outputs/<Company> - <Role>"` |
| Rebuild the dashboard | `python3 app/dashboard.py` |
| Print pipeline statistics as JSON | `python3 app/tracker_stats.py` |
| Start the server manually | `python3 app/server.py` |
| Stop the server | `kill $(cat .server.pid)` |

Rebuild the dashboard after anything that changed the tracker, or the browser view is stale.

---

## What the kit will never do

These are not settings. They are built into the method and into the prompts, and they are the reason it is safe to let an agent near a job search.

- **It will never submit an application.** Not to a job board, not by email, not anywhere. It produces four files and hands them to you. Every application is sent by you, in your name, after you have read it.
- **It will never invent experience.** No employer, client, project, metric, certification, or tool that is not in `my-cvs/`, in `config/profile.md`, or in something you said in the session. Where a number is needed and not available, it writes `[NEEDS INPUT: ...]` and raises it instead of estimating.
- **It will never invent a contact.** A named hiring manager or recruiter is used only when the posting, the tracker record, or you names one. It does not reconstruct an email address from a name and a company domain.
- **It will never contact anyone.** No emails, no messages, no follow-ups, no connection requests.
- **It will never move an entry to `Submitted`, `Interview`, `Offer`, or `Lost` on its own.** Those reflect events in the real world that only you know about.
- **It will never draft past a STOP from the fit gate.** When a hard requirement cannot be met, it says so and stops. You can override that, but the default is honesty about the ceiling.
- **It will never overstate your role in shared work.** Full-ownership verbs are reserved for work you did or directed. When in doubt, it hedges.

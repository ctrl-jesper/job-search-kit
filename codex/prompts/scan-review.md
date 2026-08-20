# /scan-review

Triage the results of the latest job scan. The scanner matches keywords and cannot tell a real fit from a coincidence, so this prompt is the relevance filter. Your judgment is the product here, not the score column.

Run from the repo root with the environment active:

```bash
source .venv/bin/activate
```

## Step 1: load the scan

Read `data/latest_scan.json`. Inspect its keys before assuming a shape:

```bash
python3 -c "
import json
d = json.load(open('data/latest_scan.json'))
print(type(d), list(d)[:10] if isinstance(d, dict) else len(d))
"
```

If the file is missing, tell the user to run `python3 app/scanner.py` first, and stop.

Report the scan timestamp and the number of hits. If the scan is more than a few days old, say so and offer to rerun it before triaging.

Then load the two dedup sources so you never re-present something already handled:

- `data/tracker.json`: URLs already tracked.
- `data/dismissed.json`: URLs already rejected.

Drop any hit whose URL appears in either. Say how many you dropped.

## Step 2: triage with judgment

For each remaining hit, decide KEEP or DISMISS. Read `config/profile.md` and the user's master CVs in `my-cvs/` for what the user actually is, and `config/keywords.yaml` for what they said they want.

Dismiss without ceremony:

- Wrong seniority in either direction. A role three levels below the user's record is noise, not an opportunity.
- Keyword coincidence. "Product" in a manufacturing role, "risk" in an insurance claims role, a term matching the job's industry rather than the user's function.
- Wrong function behind a matching title.
- A location or work-authorisation requirement the profile cannot meet, unless the ad is explicit about remote or relocation support.
- Duplicate postings of the same role on different boards. Keep the one on the employer's own site.
- Expired or closed postings.

Keep when the role is a plausible fit even if imperfect. The scan is cheap; a missed real role is expensive. When you are genuinely unsure, keep it and mark it as uncertain in the table.

Where the title alone does not settle it, fetch the posting before deciding:

```bash
curl -sL --compressed -A "Mozilla/5.0" "<url>" -o /tmp/hit.html
```

## Step 3: present the table

Do not write anything yet. Show the user:

| # | Role | Company | Location | Score | Verdict | Why |
|---|---|---|---|---|---|---|

One short clause in "Why", stating the actual reason ("BD role, but the quota requirement is hard and the record has none", "same posting as row 3, employer site version kept"). List keeps first, then dismissals. If a verdict is a close call, say so in that row rather than hiding it behind a clean KEEP or DISMISS.

Then ask the user to confirm, adjust individual rows, or cancel. Wait for a reply. Do not proceed on silence, and do not treat "looks good" on a subset as approval for the whole table.

## Step 4: apply the decisions

For each approved keeper, add it to the tracker:

```bash
python3 app/track_job_cli.py "<url>"
```

Exit code 1 means it was already there; report and move on. Exit code 4 means it was not in the scan, which should not happen here; add it manually with `--manual --url --role --company` as in `/track-job`.

For each confirmed dismissal, use the CLI, one call per job, passing the job's scan `id` from `data/latest_scan.json` rather than its URL:

```bash
python3 app/track_job_cli.py --dismiss "<scan-id>"
```

It looks the job up in the latest scan and files the whole scan record in `data/dismissed.json`, which is the shape the dashboard's dismissed rows read. Never write that file by hand: a `{url, date, reason}` stub parses but renders as a blank row with no title, company, or link, and the user cannot undo what they cannot see.

Exit code 2 means the scan ID is not in the latest scan; check the ID against the file rather than retrying. Exit code 1 means the job is already tracked, so it is a keeper the user decided on earlier; report it and leave it alone.

If the user changes their mind about a row, the inverse takes a URL:

```bash
python3 app/track_job_cli.py --undismiss "<url>"
```

## Step 5: rebuild the dashboard

```bash
python3 app/dashboard.py
```

## Guardrails

- Nothing is written before the user approves the table. Presenting and applying are two separate steps.
- Keepers enter at status `Pipeline`. This prompt sets no other status and touches no existing entry.
- Dismissing only files a scan record in `data/dismissed.json`, through `python3 app/track_job_cli.py --dismiss "<scan-id>"`. It never deletes a tracker record, and it is reversible with `--undismiss "<url>"` or the Undo button on the dashboard's Show dismissed view.
- Never invent a role, a company, or a location that is not in the scan record or the fetched posting.
- When a verdict is genuinely uncertain, keep the hit and say why, rather than quietly deciding for the user.

## Report

Scan timestamp, hits reviewed, dropped as already known, kept and added with their entry numbers, dismissed, and anything the user overrode.

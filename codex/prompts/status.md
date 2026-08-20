# /status

Show where the job search stands. Read-only apart from rebuilding the dashboard.

Run from the repo root with the environment active:

```bash
source .venv/bin/activate
python3 app/tracker_stats.py
```

The module takes no arguments; it prints the whole picture in one pass. If the tracker is empty, say so and point at `/track-job` and `/scan-review` rather than printing an empty table.

## What to present

Do not paste raw output. Read it, then write a short summary in this shape.

**Headline.** One line: how many applications are live, how many are waiting on the user, and the single most time-sensitive thing.

**By status.** A compact count per status in the pipeline order defined in `app/config.py`:

| Status | Count | Meaning |
|---|---|---|
| Pipeline | | tracked, not drafted |
| Review | | documents ready, waiting on the user |
| Reviewed | | user has read them, not sent |
| Submitted | | sent |
| Interview | | in process |
| Offer | | |
| Closed / Lost | | |

**Needs attention.** The entries where the next move belongs to the user, newest first:

| # | Role | Company | Status | Deadline | Waiting since | Next move |
|---|---|---|---|---|---|---|

Include an entry here when it is at `Review` (documents are sitting unsent), when a deadline is within seven days, or when it has been at `Submitted` for more than three weeks with no reply, which is worth a follow-up. Read deadlines and timestamps from the tracker records; if a record has no deadline, leave the cell empty rather than estimating one.

**Movement.** What changed since the last week: added, drafted, submitted, replies received. If the tracker carries no history for a record, say the history is thin rather than reconstructing it.

Close with one sentence on the pipeline's shape, for example that everything live sits in one sector, or that nothing has been added in two weeks. Say it plainly, without pep talk.

## Guardrails

- Read status from `data/tracker.json` only, through `app/tracker_stats.py`. There is no other status list, and any you find elsewhere in the repo is stale.
- This prompt changes no records. It does not advance, close, or clean up anything, even when a record looks obviously stale. Suggest the change instead and let the user decide.
- Do not compute rates or projections from numbers the tracker does not hold. If a figure is not in the data, leave it out.
- Never state an outcome the tracker does not record. An entry with no response logged is exactly that, not a rejection.

## Finish

```bash
python3 app/dashboard.py
```

Then give the user the path to `dashboard.html` so the browser view matches what you just reported.

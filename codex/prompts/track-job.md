# /track-job

Add a job to the tracker from its URL, capturing the job description and any named contact.

Argument `$ARGUMENTS`: one job URL. If your Codex version does not substitute it, use the text of the user's message.

Run from the repo root with the environment active:

```bash
source .venv/bin/activate
```

## Step 1: validate

If no URL was given, ask for one and stop. Do not add an entry from a company name alone.

If the URL is a LinkedIn saved-search or alert link (it contains `linkedin.com/jobs/search/` and `originToLandingJobPostings=`), it carries several job IDs. Parse the comma-separated IDs from that parameter (`%2C` is the delimiter), add `currentJobId=` if present, deduplicate, tell the user how many you found, then run Steps 2 to 4 once per ID against `https://www.linkedin.com/jobs/view/<id>/`. Print one consolidated summary at the end.

## Step 2: fetch the posting

```bash
curl -sL --compressed -A "Mozilla/5.0" "<url>" -o /tmp/jd_raw.html
```

Strip the tags and read the text. Extract:

- `role`: the job title.
- `company`: the hiring company, in its common form ("Nordisk Firma", not "Nordisk Firma A/S Holding").
- `location` and `deadline` if stated, otherwise null.
- `jd_text`: the full visible job description, verbatim.
- `contact`: name, title, email, phone, **only if the posting explicitly names a hiring manager, recruiter, or contact person.** Never guess, never infer from the company domain, never reconstruct an email from a name pattern. No named contact is the correct, honest result for most large-employer portals.

Judge the result:

- Substantial text: keep it. Set `jd_status` to `partial` if it is clearly cut off, otherwise `ok`.
- Login wall, error page, or near-empty body (common on LinkedIn and JS-rendered ATS pages): ask the user, "I could not pull the description automatically, the page needs a login. Paste the text from the site, or reply skip." A paste is treated as `ok` and the same contact rule applies to it. A skip sets `jd_text` to null and `jd_status` to `failed`.

If `role` or `company` is still unknown after that, ask the user before writing anything.

## Step 3: add the record

```bash
python3 app/track_job_cli.py "<url>"
```

Read the exit code and act on it:

| Exit | Meaning | Action |
|---|---|---|
| 0 | Added, matched against the latest scan | Take `Added #<n>` from stdout, continue |
| 1 | Duplicate | The entry exists. If it has no JD or contact, still enrich it using the `#<n>` in stderr. Otherwise report it and stop. |
| 2 | Invalid argument | Report stderr, stop |
| 3 | Internal error | Report stderr, stop |
| 4 | URL not in the latest scan | Add it manually, below, then continue |

```bash
python3 app/track_job_cli.py --manual \
  --url "<url>" \
  --role "<role>" \
  --company "<company>" \
  --location "<location>" \
  --deadline "<deadline>"
```

Omit any flag whose value you do not have. Take `Added #<n>` from stdout.

If a flag in the table above is rejected, run `python3 app/track_job_cli.py --help` and follow what the tool actually accepts, then tell the user the prompt is out of date.

## Step 4: attach the JD and contact

With no JD captured:

```bash
python3 app/track_job_cli.py --enrich --entry <n> --jd-status failed
```

Otherwise write the description to a temp file first, then enrich and clean up:

```bash
python3 app/track_job_cli.py --enrich --entry <n> \
  --jd-src "/tmp/track_jd_<n>.md" \
  --jd-status "<ok|partial>" \
  --contact-name "<name>" \
  --contact-title "<title>" \
  --contact-email "<email>" \
  --contact-source job_description
rm -f "/tmp/track_jd_<n>.md"
```

Omit every `--contact-*` flag you have no value for. Pass `--contact-source` only when at least one contact field is set.

## Step 5: rebuild the dashboard

```bash
python3 app/dashboard.py
```

## Guardrails

- Never invent a field. If the role or company cannot be extracted, ask.
- Never guess a contact, an email, or a phone number. A named contact is a warm-hook asset only when it is real.
- Always attempt the fetch, on every add, even when the entry already exists.
- When the fetch yields nothing usable, ask for a paste before falling back to `failed`. Do not silently skip.
- New entries land at status `Pipeline` and stay there. This prompt never sets any other status.
- Write only through `app/track_job_cli.py`. Never hand-edit `data/tracker.json`.

## Report

```
Added #<n>: <role> at <company>, status Pipeline.
Source: matched scan id <id> | extracted from URL, not in the latest scan.
JD: captured (ok|partial) | not captured, page needed a login and the user skipped.
Contact: <name>, <title>, <email> | none named in the posting.
```

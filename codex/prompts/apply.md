# /apply

Produce a tailored CV and cover letter for one job. Argument: a tracker entry number, or a job URL, or nothing.

`$ARGUMENTS` is what the user typed after the command. If your Codex version does not substitute it, use the text of the user's message instead.

Run from the repo root with the environment active:

```bash
source .venv/bin/activate
```

## Before you start

1. Read `codex/methodology.md` in full. It is the authoritative workflow and it wins over anything in this prompt.
2. Read `config/profile.md`, and check it is the user's own identity rather than the shipped example. The example values look real, so test them rather than judging by eye:
   ```bash
   grep -c "Jane Doe\|jane.doe@example.com" config/profile.md
   ```
   A count above 0, or a missing file, means setup is unfinished. Stop and ask the user to run `/setup` or fill the file in by hand. The renderers refuse to run in that state too, so drafting first only wastes the work.
3. Check `my-cvs/` holds at least one master CV. If it is empty, stop and ask for one.

One job per run. If the user hands you more than one ad, ask them to run `/apply` once per role.

## Step 1: load the job description

- **Argument is a number `<n>`:** read `data/jds/<n>.md` and the entry's record in `data/tracker.json`. If the JD file is missing or thin, fall back to the record's URL and fetch it.
- **Argument is a URL:** fetch it in the shell.
  ```bash
  curl -sL --compressed -A "Mozilla/5.0" "<url>" -o /tmp/jd_raw.html
  ```
  Strip the tags and read the text. LinkedIn and many JS-rendered career pages return a login wall or an empty shell; when that happens, look for the same posting on the employer's own careers site or its applicant tracking system.
- **No argument:** ask which job, offering the current `Pipeline` entries from the tracker.
- **Nothing usable:** ask the user to paste the ad text. Never start on truncated text, and never reconstruct a job ad from memory or from the company's general description.

Confirm the company and role title back to the user in one line before drafting.

## Step 2: fit gate

Run Step 0 of the methodology against the ad's hard requirements and the user's real record. Output PASS, CONDITIONAL, or STOP.

On **STOP**, do not draft. Report the specific disqualifier, the honest ceiling, and stop there. The user decides whether to override. Do not soften a STOP into a CONDITIONAL to keep the workflow moving.

## Step 3: analysis

Work through methodology Steps 1 to 4: keyword map, ideal candidate profile, gap map, drafting brief, archetype, positioning thesis, and the warm hook (or an explicit COLD). Set LOCALE to the language of the ad. Keep this analysis in the chat; none of it enters the documents.

## Step 4: ask two or three questions

Ask the user at most three targeted questions, all in one message, and only about gaps that would change the draft. Wait for the answers. Do not draft around a gap you could have asked about.

## Step 5: draft

Create `outputs/<Company> - <Role>/`, copy `templates/cv_template.md` and `templates/cl_template.md` into it, and rename them `cv_<slug>.md` and `cl_<slug>.md`. The slug is lowercase company and role joined by underscores.

Write both documents per methodology Steps 6 and 7, in the LOCALE language.

The renderer supports a narrow Markdown dialect. Anything else prints as literal characters in the DOCX:

- Headers `#`, `##`, `###`, `####`.
- An italic subtitle alone on its line: `_text_`.
- A bold lead-in line `**Label:** value`, which must start with `**`. Never write `- **Label:** value`; the dash makes the asterisks print.
- Dash bullets `- item` render as bullets anywhere. Keep them to the list sections (Core Competencies, Certifications, Tools and Skills, Highlights) as a style rule, not because the parser objects.
- No general inline bold or italic, no tables, no links, no block quotes.

Delete the planning block from the top of each template before generating.

## Step 6: consistency check

Run all 25 checks in methodology Step 8 against the two `.md` files. The no-concession scan (13), the em-dash audit (16), the single-identity check (23), and the planning-block removal (25) are the ones that most often fail. Fix everything before generating.

Three of those checks are mechanical, so run them rather than reading for them. This is mandatory, and it comes before the render:

```bash
python3 app/style_check.py "outputs/<Company> - <Role>"
```

It fails on em dashes (16), on the stock phrases recruiters read as generated (14), and on concessions (13), and it prints file and line for each. Fix every `FAIL` line and rerun until it exits 0. A `REVIEW` line is not a failure: it names a word from check 14 that needs a proof point beside it, so either confirm one is there or rewrite the sentence. Exit 0 clears the mechanical checks only. The other 22 still need your reading.

## Step 7: render

```bash
python3 app/render_docx.py "outputs/<Company> - <Role>"
python3 app/render_pdf.py  "outputs/<Company> - <Role>"
```

Confirm both commands report success and that the DOCX contains zero literal asterisks (the check is in methodology Step 9). For a revision, edit the `.md` source and rerun both. Never edit a DOCX directly.

Each renderer prints the path it wrote. The names come from the folder and the initials in `config/profile.md`, so they read `CV_<Company>_<Role>_<INITIALS>.docx` and `CoverLetter_<Company>_<Role>_<INITIALS>.docx` plus the two PDFs. Note the four exact paths; Step 9 writes them to the tracker.

## Step 8: review and score

Run methodology Step 10. Report the craft score with a quote as evidence per dimension, and the Winnability score out of 5. Fix Winnability failures before craft failures. Apply the high-impact fixes yourself and rerender. If the evidence base genuinely caps the score, say so instead of inflating it.

## Step 9: update the tracker and the dashboard

Set the entry to `Review`, which means documents exist and are waiting on the user, and record the four files in the same call so the dashboard's Files column links to them. The paths are repo-relative, exactly as the renderers printed them:

```bash
python3 -c "
from app import tracker_core
folder = 'outputs/<Company> - <Role>'
tracker_core.patch_entry(<n>, {
    'status': 'Review',
    'cv_folder': folder,
    'cv_docx': folder + '/CV_<Company>_<Role>_<INITIALS>.docx',
    'cv_pdf':  folder + '/CV_<Company>_<Role>_<INITIALS>.pdf',
    'cl_docx': folder + '/CoverLetter_<Company>_<Role>_<INITIALS>.docx',
    'cl_pdf':  folder + '/CoverLetter_<Company>_<Role>_<INITIALS>.pdf',
})
"
```

Substitute the real filenames from Step 7 rather than typing the placeholders. `patch_entry` accepts `cv_folder`, `cv_docx`, `cv_pdf`, `cl_docx`, and `cl_pdf`; a path that does not match a file on disk shows in the dashboard as a dead link, so copy them from the renderer output.

If the job came from a URL and has no tracker entry, add it first with `python3 app/track_job_cli.py "<url>"`, then patch the new entry number.

Then rebuild the dashboard:

```bash
python3 app/dashboard.py
```

## Guardrails

- Never invent experience, metrics, clients, tools, or a named contact. Everything traces to `my-cvs/`, `config/profile.md`, or the user's own answers in Step 4.
- Full-ownership verbs only for work the user did or directed. Shared work gets hedged verbs.
- Numbers are copied verbatim from the user's own CV.
- Touch only this application's tracker entry, and only the status and the five file-path fields. Never advance an entry to `Submitted` or beyond; that is the user's call after they actually send it.
- Write the package in the language of the job ad, both documents in the same language.
- Never submit the application anywhere. Hand over the four files and the score, then stop.
- When anything is ambiguous, ask rather than assume.

## Report

Close with: the output folder path, the four filenames, LOCALE, the fit gate result, Winnability out of 5, the craft score, whether the application is warm or COLD, and any `[NEEDS INPUT]` markers the user must resolve before sending.

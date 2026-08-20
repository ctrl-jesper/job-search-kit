# /setup

Turn a freshly installed toolkit into the user's own job board: their details, the roles they are hunting, and the employers worth watching. Run once after installing, and again whenever the target changes.

The output is three files: `config/profile.md`, `config/keywords.yaml`, and `config/sources.yaml`. Everything else in the kit reads them.

The user is not a developer. Explain what you are doing in plain language, never in the file's own vocabulary, and keep the shell noise to yourself.

Run from the repo root with the environment active:

```bash
source .venv/bin/activate
```

## Step 1: preflight

```bash
ls -d .venv 2>&1
ls config/profile.md config/sources.yaml config/keywords.yaml 2>&1
```

If `.venv` is missing, or any of the three config files is missing, stop there and say:

> The toolkit is not installed yet. Open Terminal in this folder, run `bash install.sh`, then start `/setup` again.

Do not create the missing files yourself and do not work around the venv. `install.sh` copies the three config files from their `.example` counterparts, and those copies are what this prompt edits.

Then decide whether this is a first run or a re-run:

```bash
grep -c "Jane Doe\|jane.doe@example.com" config/profile.md
```

A hit means the file is still the untouched example, so this is a first run. No hit means real values are already in place, so this is a re-run and Step 5 has to show the user what would change before anything is written.

## Step 2: read the master CV

```bash
ls -la my-cvs/
```

If the folder is empty, ask the user to put their CV in it, in whatever format they have, and to say when it is there. Wait for the reply. If they would rather not, continue without it: the interview still works, the questions just come without suggested answers.

Read what is there:

| Format | How to read it |
|---|---|
| PDF | `pdftotext "my-cvs/<file>.pdf" -` |
| DOCX | `python3 -c "from docx import Document; print('\n'.join(p.text for p in Document('my-cvs/<file>.docx').paragraphs))"` |
| MD, TXT | read the file directly |

`pdftotext` is not on every Mac. If the shell answers `command not found`, do not install anything. Ask the user to save the CV as .docx or .md into the same folder, or to describe their background in five or six lines. Both are acceptable inputs.

From the CV, note for your own use: the current and previous job titles, the sector, roughly how many years, the city, the language the CV is written in, and the skills and tools that recur. Write none of it anywhere yet. It exists to give the next step sensible defaults.

## Step 3: one round of questions

Ask everything in a single message. Give each question a suggested answer taken from the CV where there is one, so the user can reply "all fine" and be finished. Where the CV gave you nothing, say so rather than inventing a suggestion.

1. **Job titles you would apply for**, two to five. Suggest the titles their CV points at, including the Danish and the English wording where both are in use.
2. **Industry or sector**, and any second sector they would also consider.
3. **Level**: junior, mid, senior, or leadership. Suggest the one their years and titles indicate.
4. **Country or job market you are hunting in.** Default: Denmark. Suggest the country the CV points at, from its location, its employers, or its language, and say which of those you read it from. This answer decides which job boards the kit scans in Step 6, so ask it even when the answer looks obvious.
5. **Where within that country**: which cities or region, and whether fully remote roles should be included.
6. **Language for applications**, the language you apply in by default when an ad does not settle it. Suggest the main working language of the country from question 4.
7. **Languages you speak and your right to work**, the languages with a level each, and your work authorisation in the countries from questions 4 and 5. Suggest the languages the CV lists, and the authorisation only if the CV states it outright. Both go into `config/profile.md`: the fit gate reads them before drafting, and the cover letter's closing paragraph states the authorisation.
8. **A name for the board**, shown in the browser tab. Default: Job Board.
9. **Anything you do not want to see**, for example agency postings, roles at consultancies, or sales jobs. It is fine for this to be empty.

Wait for the answers. If some questions come back unanswered, fill those from your suggestions and say plainly which ones you did that for.

## Step 4: build the employer list

The aggregator boards shipped in `config/sources.yaml` cover the open Danish market. For a user hunting elsewhere they are dead weight, and Step 6 replaces them. The employer list is what makes the board specific to this user either way, so it is worth the effort.

Identify 8 to 15 real employers that match the sector, the level, and the geography from Step 3. Use what you know, and web search if you have it. Find each company's applicant tracking system and its board token in the careers page URL, or by opening one job ad and looking at where the Apply button points. The patterns are documented in `config/sources.example.yaml`:

| Careers URL | `ats` | `board_token` |
|---|---|---|
| `boards.greenhouse.io/COMPANY` | greenhouse | COMPANY |
| `jobs.lever.co/COMPANY` | lever | COMPANY |
| `jobs.eu.lever.co/COMPANY` | lever, plus `region: eu` | COMPANY |
| `jobs.ashbyhq.com/COMPANY` | ashby | COMPANY |
| `jobs.smartrecruiters.com/COMPANY` | smartrecruiters | COMPANY |

Never derive a token from the company name. A token that looks right and is wrong costs the user a permanently failing source they will not know how to fix.

Probe every candidate before it goes into the file:

```bash
probe() {
  code=$(curl -s -m 20 -o /tmp/ats_probe.json -w "%{http_code}" "$1")
  echo "$code  $(wc -c < /tmp/ats_probe.json) bytes  $1"
}

probe "https://boards-api.greenhouse.io/v1/boards/<token>/jobs?content=true"
probe "https://api.lever.co/v0/postings/<token>?mode=json"
probe "https://api.eu.lever.co/v0/postings/<token>?mode=json"
probe "https://api.ashbyhq.com/posting-api/job-board/<token>"
probe "https://api.smartrecruiters.com/v1/companies/<token>/postings?limit=1&country=dk"
```

Reading the result, as these endpoints behaved when this prompt was written:

- Greenhouse, Lever, and Ashby answer `404` on a token they do not recognise. Find the right one or drop the company.
- `200` with a body of a few kilobytes or more means real postings came back. That entry is verified.
- SmartRecruiters answers `200` even for a company it has never heard of, with a body of about 50 bytes containing `"totalFound":0`. Read the number, not the status code.
- Lever runs a separate EU service. A `404` on `api.lever.co` and a `200` on `api.eu.lever.co` means the entry needs `region: eu`.
- The SmartRecruiters probe above ends in `country=dk`. Change that to the two-letter code for the country from question 4, or the probe reports zero for a company that is hiring.

Get at least 8 verified entries. Where a company clearly uses one of these systems but you cannot confirm the token, keep it and add `verified: no` with a one-line comment saying what is unconfirmed. The scanner ignores keys it does not recognise, so that marker is a note for the user and for the next `/setup`, not a setting. An entry that fails is reported as one failed source in the scan and on the dashboard; it does not stop the scan.

## Step 5: show the plan before writing

Nothing is written yet. Show three compact blocks and ask for a yes.

**Profile.** The fields you are about to write, values included.

**What the board will look for.** The role titles with their weights, the level, the locations, and the exclusions, in plain words.

**Employers.** Name, system, token, and verified yes or no, one row each. Where the country from question 4 is not Denmark, add the job boards you propose to put in `aggregators`, with the mode each will carry.

On a re-run, put the current value next to the new one and mark only the rows that move:

```
config/profile.md
  Board Title    Job Board            ->  Annas jobtavle      changed
  Location       Aarhus, Denmark          Aarhus, Denmark     unchanged
config/keywords.yaml
  title_terms    12 terms             ->  9 terms             changed
  employers      8 entries            ->  14 entries          changed
```

Wait for the reply. Do not write on silence, and do not treat approval of the employer list as approval of the profile. If the user wants one row different, change that row and show the block again.

## Step 6: write the three files

**`config/profile.md`.** Keys: Name, Email, Phone, Location, LinkedIn, Language, Languages, Work Authorisation, Initials, Board Title. Keep the comment lines from the example. The contact details are whatever the user typed, verbatim. Never take an email or a phone number from anywhere else, including the CV you read in Step 2, without reading it back and having them confirm it. Leave a key out entirely rather than filling it with a guess; a missing phone number is a small gap, a wrong one loses an interview.

**`config/keywords.yaml`.** Edit the installed copy in place and keep its comments, since they are what the user will read when they later want to change something. Fill in:

- `title_terms`: the Step 3 titles at weight 10, close neighbours at 7, adjacent roles at 4. Add the synonyms the sector actually uses, and where the market advertises in two languages, as Denmark does, the counterpart of each title in both. Ten to twenty terms, not a hundred.
- `seniority_terms`: positive weights on the band the user chose, negative on the bands below it. Keep the Danish forms already in the file.
- `location_terms`: their cities first, then the rest of the country, then remote and hybrid according to their answer.
- `exclude_terms`: keep the existing student and internship vetoes, add what they named in question 9. Keep the list short. An over-eager veto is invisible, because they never see what it removed.
- `aggregator_queries`: five to ten broad searches, in the local language of the country from question 4 and in English. Broad here, narrow in the scoring.

**`config/sources.yaml`.** Leave the `settings` section exactly as it is; those are fetch defaults and they suit any country. Replace the example employers with the Step 4 list, keeping the file's field names and its comment structure, and giving each entry a `category` and `industries` so the dashboard filters have something to group by.

The `aggregators` section depends on the answer to question 4:

- **Denmark.** Leave the three entries as they are. Jobindex, Jobnet, and TheHub are the right boards, and the `mode` each carries was tested.
- **Anywhere else.** Replace all three with that country's equivalent general job boards, three to five of them, plus a regional startup board if one is widely used. Keep the field names from `config/sources.example.yaml`.

For each board you add, decide `mode` the way the example file explains it. A board is only `mode: parse` when its results can be read reliably from the page it returns, and `parse` also requires a `parser`, of which `jobindex` is the only one that ships. So in practice a new board goes in as `mode: manual` with a `note` saying why in one clause, for example that it needs a login or renders its results in the browser. A manual source is not a failure: the scanner records the search URL and the dashboard turns it into a Search link the user clicks, which is the honest result rather than a false zero. Do not set `parser: jobindex` on a board that is not Jobindex; it will not parse and the source will report failed.

Say plainly in Step 5 which boards you are proposing, and that they will appear as search links rather than scanned rows.

Then check the result without touching the network:

```bash
python3 app/scanner.py --dry-run
```

Fix whatever it reports and rerun it until it is clean.

## Step 7: first scan and open the board

```bash
python3 app/scanner.py
python3 app/dashboard.py
```

Read the scan output rather than pasting it. Say how many roles qualified and name any source that failed, with the reason in one clause.

If the board comes back nearly empty, the usual causes are `minimum_score` set too high or `title_terms` too narrow. Offer the specific one-line change, apply it on a yes, and rerun the scan.

Tell the user how to open the board: double-click `start.command` in this folder, or open `dashboard.html` in a browser. The first opens it with the local server running, which is what makes the tracker editable in the page.

## Guardrails

- Never invent a contact detail. Name, email, phone, and LinkedIn come from the user typing them in this conversation, nowhere else.
- Store nothing the user did not confirm in Step 5. That includes employers you are confident about and titles that seem obvious.
- Never guess an ATS token. Verified, or `verified: no` with a comment, or not in the file.
- The three config files belong to the user. Say so at the end, and say that editing them by hand later is expected, not a risk.
- `/setup` can be run again at any time. It always shows the diff first and always waits for a yes, so a re-run cannot quietly overwrite work the user did by hand.
- This prompt writes configuration only. It does not add tracker entries, does not draft anything, and does not touch `data/`.
- Do not install packages, and do not edit anything under `app/`. When a tool is missing, say which one and offer the route that avoids it.

## Report

Close with the three file paths and a table:

| What | Configured |
|---|---|
| Name and contact | fields written, any left blank |
| Board title | |
| Target roles | the weight-10 titles |
| Level | |
| Country or market | |
| Locations | including remote yes or no |
| Application language | |
| Languages and work authorisation | as written, or left blank |
| Exclusions | |
| Employers | n entries, m verified |
| Aggregators | the boards in the file, and the mode each carries |
| First scan | n roles qualified, m sources failed |

Then one line on where the board is and how to open it, and one line on what to run next: `/scan-review` to triage what the scan found, or `/apply` once there is a role worth writing for.

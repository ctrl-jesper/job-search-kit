# job-search-kit

A local job-search workbench for one person. It watches the employers and job boards you choose, keeps every role you are interested in in a single tracker, shows the whole pipeline in a browser dashboard, and turns a job advert plus your own master CV into a tailored CV and cover letter as Word and PDF files. Everything runs on your own machine. The Python side never uploads anything, and the writing is done by your AI agent (OpenAI Codex CLI by default) working from files you control, under honesty rules that forbid inventing experience.

## Documentation

| File | Read it when |
|---|---|
| [SETUP.md](SETUP.md) | Installing for the first time |
| [USAGE.md](USAGE.md) | Running the weekly loop |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Changing what gets scanned and scored |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Something failed or looks empty |
| [docs/FAQ.md](docs/FAQ.md) | Cost, privacy, other agents, your data |
| [AGENTS.md](AGENTS.md) | You are the agent, not the job seeker |
| [codex/methodology.md](codex/methodology.md) | You want the full tailoring method |

## What it does

**Scans job sources without a language model.** `app/scanner.py` reads the employer boards listed in `config/sources.yaml` straight from their applicant tracking systems (Greenhouse, Lever, Ashby, and SmartRecruiters), and searches Jobindex by keyword. Every vacancy is scored by arithmetic over the keyword rules in `config/keywords.yaml`, so two scans of the same job always give the same answer and every hit can be traced back to the rule that produced it. One unreachable source is recorded as a failure in the scan output instead of stopping the scan.

**Keeps one tracker.** `data/tracker.json` is the single source of truth for status. Each record carries the role, the company, the apply link, a tier, a rank, a note, a todo, the captured job description, any named contact, and a history array. Status moves through `Pipeline`, `Review`, `Reviewed`, `Submitted`, `Interview`, `Offer`, and then `Closed` or `Lost`. Every write goes through `app/tracker_core.py`, which is what keeps the history valid.

**Shows the pipeline in a browser.** `app/dashboard.py` generates `dashboard.html` with four tabs: Jobs (the latest scan, with filters, search, Track, and Disregard), Tracker (every record, with an inline status dropdown, manual ranking, and links to the generated files), Stats (funnel, stage durations, and an aging list that flags records sitting too long), and Sources (a Sankey diagram of how tracked roles progress and where they exit, plus a per-source scan report).

**Tailors the application.** `codex/methodology.md` is a ten-step method: a fit gate that stops the work when a hard requirement cannot be met, a keyword-to-evidence map, an ideal-candidate gap map, a positioning thesis, one round of targeted questions, then the CV and the cover letter, twenty-five consistency checks, and a recruiter-style score. Honesty rules run underneath all of it. Nothing enters a document that does not trace to your own CV, your profile, or an answer you gave.

**Produces Word and PDF.** `app/render_docx.py` and `app/render_pdf.py` render the Markdown sources to 11pt body text, 1.5 cm margins, A4. Both read the same narrow Markdown parser, so the DOCX and the PDF look the same. Both ask for Garamond; the PDF uses it when a Garamond font is installed on the machine and a standard serif otherwise, saying which on screen. They name each file for the deliverable, `CV_<Company>_<Role>_<INITIALS>.docx` and `CoverLetter_<Company>_<Role>_<INITIALS>.pdf`, taking the company and the role from the output folder and the initials from `config/profile.md`.

## How the pieces fit

```
    YOU                       CONFIG (yours, gitignored)
     |                        config/profile.md      who you are
     |                        config/sources.yaml    where to look
     |                        config/keywords.yaml   what counts as a fit
     |                              |
     |                              v
     |   +----------------------------------------------------------+
     +-->|  PYTHON WORKBENCH  (deterministic, no language model)     |
     |   |                                                          |
     |   |  scanner.py  ->  data/latest_scan.json                   |
     |   |  tracker_core.py <-> data/tracker.json                   |
     |   |  dashboard.py -> dashboard.html                          |
     |   |  server.py    -> http://127.0.0.1:8765 (loopback only)   |
     |   |  render_docx.py / render_pdf.py -> outputs/<folder>/     |
     |   +----------------------------------------------------------+
     |                              ^
     |                              | reads and writes the same files
     |                              |
     |   +----------------------------------------------------------+
     +-->|  AGENT  (Codex CLI, reading AGENTS.md and methodology.md) |
         |                                                          |
         |  /setup  /scan-review  /track-job  /apply  /status        |
         +----------------------------------------------------------+
```

The split is deliberate. Anything that can be decided by a rule is done in Python, costs no agent tokens, and gives the same result every time. Anything that needs judgment, which is triage and writing, is done by the agent. The two halves meet only in files.

## Quick start

Five steps. [SETUP.md](SETUP.md) walks through each one in detail, including what to do when a step fails.

1. **Install the prerequisites.** Python 3.10 or newer, and the Codex CLI signed in with your ChatGPT account.
2. **Get the repo** onto your machine, by `git clone` or by downloading the ZIP.
3. **Run the installer** once, from Terminal, in the repo folder:
   ```bash
   bash install.sh
   ```
4. **Put your current CV in `my-cvs/`**, then start Codex in the repo folder and run `/setup`. It interviews you, writes your three config files, and runs the first scan.
5. **Double-click `start.command`.** The dashboard opens in your browser.

## Repo layout

| Path | What it holds |
|---|---|
| `install.sh` | One-time installer. Safe to run again; it never overwrites your files. |
| `start.command` | Double-click launcher for macOS. Starts the server, rebuilds the dashboard, opens the browser. |
| `AGENTS.md` | The instructions your agent reads first: folder map, config contract, tracker rules, honesty rules. |
| `codex/methodology.md` | The tailoring method, in full. The authoritative document for any CV or cover-letter work. |
| `codex/prompts/` | The five slash commands, copied into `~/.codex/prompts/` by the installer. |
| `app/` | The Python tools, plus `app/tests/`. |
| `config/` | Your three config files, and the commented `.example` versions they are copied from. |
| `my-cvs/` | Your master CVs. PDF, DOCX, or Markdown. The source of every fact. |
| `outputs/` | One folder per application: `outputs/<Company> - <Role>/`. |
| `templates/` | `cv_template.md` and `cl_template.md`, copied into each output folder as a starting point. |
| `data/` | Runtime state: `tracker.json`, `latest_scan.json`, `dismissed.json`, `jds/`, `history/`. |
| `dashboard.html` | The generated dashboard. Rebuilt by `python3 app/dashboard.py`. |
| `chatgpt-fallback/` | How to draft in plain ChatGPT when you are away from this machine. |

## Privacy

Everything personal stays on your machine, and everything personal is gitignored. From `.gitignore`:

- `my-cvs/` and `outputs/`, so your CVs and your finished applications are never committed.
- `config/profile.md`, `config/sources.yaml`, and `config/keywords.yaml`, so your name, contact details, and your target list are never committed. The `.example` files are committed; your copies are not.
- `data/tracker.json`, `data/latest_scan.json`, `data/dismissed.json`, `data/history/`, `data/jds/`, and `dashboard.html`, which are derived from real adverts and real applications.

The local web server binds `127.0.0.1` and refuses to start on any address that is not loopback, because it holds personal data and has no login. Nobody else on your network can reach it.

Three things do leave the machine, and only these:

1. **Scanner requests.** The scanner fetches public job-board endpoints. It sends your search terms from `config/keywords.yaml` as part of the search URL. It sends nothing about you.
2. **Whatever your agent reads.** When Codex drafts an application, it reads your master CV and your profile, and that content goes to OpenAI as part of the session, the same as if you had pasted it into ChatGPT.
3. **Whatever you paste.** Job adverts you paste into a session, and anything you upload if you use the ChatGPT fallback path. `chatgpt-fallback/CUSTOM-GPT-SETUP.md` recommends stripping the contact block from any CV you upload there.

## Honest limitations

- **The scanner is noisier than a human.** It matches words in job titles. It cannot tell "Product Manager" in a software company from "Product Manager" in a factory, and it cannot read a description. That is why `/scan-review` exists: an agent pass that reads the hits with judgment before anything reaches your tracker. Expect to dismiss a good share of every scan.
- **Jobnet and TheHub are link-only.** Jobnet redirects its search to MitID login and TheHub renders results in the browser, so neither can be read honestly. They are configured as `manual` sources: the scanner records the search URLs in `data/latest_scan.json` and marks the source `manual` rather than reporting a false zero, and the Sources tab turns those URLs into Search links. Reading the results is still a manual job in your browser.
- **Four ATS types, one aggregator parser.** Greenhouse, Lever, Ashby, and SmartRecruiters are read directly. Jobindex is parsed. An employer on any other system has to be added by hand with `/track-job`.
- **macOS first.** `start.command` and the dashboard buttons that open a terminal session use macOS only. On Linux or Windows everything else works, but you start the server yourself with `python3 app/server.py`, and the terminal-launching buttons return the command for you to paste instead.
- **The Stats tab needs the server.** Opened straight from disk, `dashboard.html` shows the Jobs, Tracker, and Sources tabs from the data baked into the file, and a banner in place of the Stats analytics.
- **Nothing is ever submitted for you.** By design. See "What the kit will never do" in [USAGE.md](USAGE.md).

## License

MIT, see [LICENSE](LICENSE). Use it, change it, share it. Provided as is, with no support obligation.

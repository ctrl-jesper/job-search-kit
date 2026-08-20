# FAQ

Short answers. Longer ones are in [SETUP.md](../SETUP.md), [USAGE.md](../USAGE.md), [CONFIGURATION.md](CONFIGURATION.md), and [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## What does it cost to run?

Nothing beyond the ChatGPT subscription you already have.

The Python side is free: scanning, the tracker, the dashboard, and the DOCX and PDF rendering all run on your own machine with four open-source packages and no paid service anywhere.

The agent side draws on your ChatGPT Plus usage limits, the same as any other Codex session. Roughly, `/apply` is the expensive command because it reads your CV and the advert and writes two documents. `/scan-review` is moderate. `/track-job` and `/status` are small.

The scan itself deliberately costs zero agent tokens. It is arithmetic over keyword rules, run by Python, which is why you can scan as often as you like and why two scans of the same job always agree.

## What leaves my machine?

Three things, and only these.

1. **Scanner requests.** `app/scanner.py` fetches public job-board endpoints and Jobindex searches. Your search terms from `config/keywords.yaml` travel in the search URL. Nothing about you does.
2. **What your agent reads.** When Codex works on an application it reads `config/profile.md` and your master CV in `my-cvs/`, and that content becomes part of the session with OpenAI, exactly as if you had pasted it into ChatGPT. If that matters to you, keep the CV you leave in `my-cvs/` to what you would put in front of a recruiter anyway.
3. **What you paste.** Job adverts, answers to the agent's questions, and anything you upload if you use the ChatGPT fallback path.

Nothing else is uploaded. The Python side never sends your CV, your tracker, or your documents anywhere. The local server binds `127.0.0.1` and refuses to start on any address that is not loopback, so nobody else on your network can open your board.

Everything personal is gitignored: `my-cvs/`, `outputs/`, all three files in `config/` you actually use, and everything under `data/`, plus the generated `dashboard.html`. Only the commented `.example` config files are committed.

If you use the ChatGPT fallback in `chatgpt-fallback/CUSTOM-GPT-SETUP.md`, read its privacy note first. Uploading your CV to a custom GPT puts your name, contact details, employers, and client names into a third-party account, so it recommends deleting the contact block from the copy you upload, and any client name under a confidentiality obligation. Those details are added back locally from `config/profile.md` when you render.

## Can I use Claude Code instead of Codex?

Yes. Nothing in the Python side knows or cares which agent you use. `AGENTS.md` is a plain instruction file that any agent CLI can read, and `codex/methodology.md` is method, not tooling.

Two things to change:

```bash
export JOBKIT_AGENT_CLI=claude
```

That is what the dashboard's Refresh and Author buttons launch. Set it in your shell profile if you want it to stick.

Second, the five commands in `codex/prompts/` are Codex prompt files. Copy them wherever your agent keeps its commands, or simply open the relevant file and paste its contents into a session; they are readable instructions, not code. Everything they invoke is a plain `python3 app/...` command you can run yourself.

## Can I use it for more than one job market?

Yes, with one caveat: there is one configuration and one tracker, so a scan is one target profile at a time.

For a second country, add employers with that country's ATS tokens to `config/sources.yaml`, add the local-language job titles to `title_terms`, and add the cities to `location_terms`. The aggregator boards that ship are Danish, so a different market needs either a `manual` entry for the local board, giving you a search link, or a new parser in `app/scanner.py`.

If the two searches have nothing in common, running two separate copies of the whole folder is simpler than fighting one configuration into serving both. Nothing outside the folder is shared, so a second copy is genuinely independent.

Note that language is not a configuration problem. Every application is written in the language of its advert, whatever `Language` in your profile says.

## Can I run `/setup` again?

Yes, whenever your target changes. It detects that your files hold real values rather than the examples, shows you a line-by-line diff of what would change before writing anything, and waits for a yes. It cannot quietly overwrite work you did by hand.

It only touches the three config files. It never adds tracker entries, never drafts, and never touches `data/`.

You can also just edit the files. See [CONFIGURATION.md](CONFIGURATION.md), and check your edit with `python3 app/scanner.py --dry-run`.

## Where does my data live, and how do I back it up?

Everything is in the repo folder. Nothing is in a database, a cloud account, or a hidden system folder.

| Path | What it is |
|---|---|
| `data/tracker.json` | Every tracked role, its status, its history, its notes. The one that matters. |
| `data/jds/<n>.md` | The captured job description for tracker entry `<n>`. |
| `data/latest_scan.json` | The most recent scan. |
| `data/history/` | Timestamped copies of every past scan. |
| `data/dismissed.json` | Roles you rejected, so they never come back. |
| `outputs/` | Every application: the Markdown sources and the generated DOCX and PDF. |
| `my-cvs/` | Your master CVs. |
| `config/` | Your profile and your scanning rules. |

To back it up, copy the whole folder to an external disk or a private cloud folder. That is the whole procedure. You can skip `.venv/`, which the installer can rebuild in a minute.

`data/tracker.json` is written atomically, so an interrupted write cannot truncate it, but a copy of the folder once a week is still worth the ten seconds. If you sync it to a cloud service, remember what is in it: real contact details, real job descriptions, and your finished applications.

## Does it apply for jobs on my behalf?

No, and it cannot be made to. It produces files and hands them to you. Every application is submitted by you, in your name, after you have read it. The full list of what it will never do is at the end of [USAGE.md](../USAGE.md).

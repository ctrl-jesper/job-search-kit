# Setup

This assumes you have never opened Terminal. Nothing here requires you to understand the commands, only to copy them one at a time and read what comes back. Setting up takes about half an hour, most of which is the `/setup` conversation in step 6.

Work through the steps in order. Each terminal command is in its own grey block. Copy the whole block, paste it into Terminal, and press Return.

- [Step 1: open Terminal](#step-1-open-terminal)
- [Step 2: check Python](#step-2-check-python)
- [Step 3: install the Codex CLI](#step-3-install-the-codex-cli)
- [Step 4: get the repo](#step-4-get-the-repo)
- [Step 5: run the installer](#step-5-run-the-installer)
- [Step 6: your CV and `/setup`](#step-6-your-cv-and-setup)
- [Step 7: open the dashboard](#step-7-open-the-dashboard)
- [Did it work?](#did-it-work)
- [If you are not on a Mac](#if-you-are-not-on-a-mac)

---

## Step 1: open Terminal

Press Command and Space together, type `Terminal`, press Return. A window opens with a line of text and a blinking cursor. That is where every command in this guide goes.

Terminal always has a current folder. When a command below has to run inside the kit's folder, the guide says so.

---

## Step 2: check Python

Python is the programming language the kit's tools are written in. Macs ship with a version, but it may be too old. Check:

```bash
python3 --version
```

You want `Python 3.10` or higher. `Python 3.12.4` is fine. `Python 3.9.6` is not.

If the version is too old, or Terminal answers `command not found`, download the current release from [python.org/downloads](https://www.python.org/downloads/), run the installer, then close Terminal, open it again, and check the version once more.

You do not need to install anything else. The installer in step 5 puts the kit's own packages in a private folder inside the repo, so nothing on your Mac changes.

---

## Step 3: install the Codex CLI

Codex CLI is OpenAI's agent that runs in Terminal. It is what reads your CV, writes your applications, and triages your scan results. It is included in a ChatGPT Plus subscription.

Follow the install instructions at [github.com/openai/codex](https://github.com/openai/codex). When it is installed, start it once:

```bash
codex
```

The first run asks you to sign in. Choose the ChatGPT sign-in, which opens your browser, and log in with the account that holds your Plus subscription. When you are back at the Codex prompt, type `/quit` or press Control and C twice to leave.

You only sign in once. Codex remembers.

---

## Step 4: get the repo

Two routes. Use whichever you have.

**With git.** Replace `<repo-url>` with the address you were given:

```bash
cd ~/Documents
git clone <repo-url> job-search-kit
cd job-search-kit
```

**Without git.** Download the ZIP from the repo's page on GitHub (the green Code button, then Download ZIP). Double-click the downloaded file to unpack it, then drag the unpacked folder into your Documents folder. To move Terminal into it, type `cd `, including the trailing space, then drag the folder from Finder onto the Terminal window and press Return:

```bash
cd 
```

Either way, check you are in the right place:

```bash
ls
```

You should see `install.sh`, `start.command`, `AGENTS.md`, `app`, `codex`, `config`, and `templates` in the list. If you do not, you are in the wrong folder.

---

## Step 5: run the installer

From inside the repo folder:

```bash
bash install.sh
```

It prints what it is doing, step by step. This is what the steps mean:

| What it prints | What is happening |
|---|---|
| Checking Python | It confirms you have 3.10 or newer, and stops with an explanation if not. |
| Preparing the private Python environment | It creates a `.venv` folder inside the repo and installs five packages there. Nothing outside the repo is touched. This is the slow part, up to a minute. |
| Creating your configuration files | It copies `config/profile.example.md`, `config/sources.example.yaml`, and `config/keywords.example.yaml` to the real filenames. If you already have real ones, it leaves them alone and says so. |
| Creating the working folders | It creates `my-cvs/`, `outputs/`, and `data/`. |
| Codex slash commands | It asks a yes or no question. See below. |
| Building the dashboard | It generates a first, empty `dashboard.html`. |

**The yes or no question.** It asks whether to install the Codex commands now, and shows `[Y/n]`. Answer `y`, or press Return, which means the same thing. That copies the five files in `codex/prompts/` into `~/.codex/prompts/`, which is what turns them into the `/setup`, `/apply`, `/track-job`, `/scan-review`, and `/status` commands you type inside Codex. Answering `n` is not fatal; the installer prints the command to run later.

If you answered `n` and want them now:

```bash
mkdir -p ~/.codex/prompts && cp codex/prompts/*.md ~/.codex/prompts/
```

Restart Codex after copying them, or it will not see the new commands.

The installer finishes with a short list of what is left to do. That list is steps 6 and 7 here.

**Optional: install Garamond.** The kit's Word files always ask for Garamond, but the PDF renderer can only use it if a Garamond TrueType font is installed on your Mac; without one it falls back to Times and says so on screen. If you want Garamond in your PDFs, download the free EB Garamond family from [fonts.google.com/specimen/EB+Garamond](https://fonts.google.com/specimen/EB+Garamond), unzip it, and install `EBGaramond-Regular.ttf` and `EBGaramond-Bold.ttf` from the `static` folder inside the download by double-clicking each one, which opens Font Book.

---

## Step 6: your CV and `/setup`

**First, put your CV in the kit.** Open the repo folder in Finder and drop your current CV into the `my-cvs/` folder. PDF, Word, or Markdown all work. It does not have to be tailored or recent, it has to be complete: everything the kit ever writes about you is traced back to this file, and it cannot use what is not there. More than one CV is fine.

**Then run the setup conversation.** From the repo folder in Terminal:

```bash
codex
```

At the Codex prompt, type:

```
/setup
```

It runs a short interview. It reads your CV first so it can suggest answers, then asks everything in one message. You can reply "all fine" to most of it. It asks about:

1. The job titles you would apply for, two to five of them, in Danish and English where both are used.
2. Your industry or sector, and a second one you would also consider.
3. Your level: junior, mid, senior, or leadership.
4. The country you are hunting in. It defaults to Denmark, and the shipped job boards are Danish. Say so if you are looking elsewhere, and it swaps them for that country's boards.
5. Where within that country: which cities or region, and whether to include fully remote roles.
6. The language you apply in by default. A single advert always overrides this, because the application is written in the language of the advert.
7. The languages you speak with a level for each, and your right to work in the places from questions 4 and 5. Both go in your profile: the fit gate checks them before drafting, and the cover letter states your work authorisation in its closing paragraph.
8. A name for your board, which is what appears in the browser tab.
9. Anything you do not want to see, for example agency postings or sales roles. Leaving this empty is fine.

Then it goes and finds 8 to 15 real employers that match, checks each one's job board actually answers, and shows you the whole plan before writing anything. Nothing is saved until you say yes. When you do, it writes your three config files and runs the first scan.

Expect 15 to 25 minutes, most of it waiting while it verifies employers. It is a conversation, so you can push back on any row: say which employers to drop or add, and it will show you the plan again.

You can run `/setup` again whenever your target changes. It always shows you what would change before it writes.

**If you would rather configure it by hand**, two files need your attention, not one. `config/profile.md` takes your name, contact details, languages, and work authorisation, replacing the Jane Doe example values. `config/sources.yaml` takes the employers to scan, and the shipped list is examples from technology and fintech: replace them with real employers in your own industry, looking up each one's job board, or the scan returns nothing you can use. [docs/CONFIGURATION.md](docs/CONFIGURATION.md) documents every field in both files.

**If Codex says the toolkit is not installed**, step 5 did not finish. Run `bash install.sh` again and read what it says before continuing.

---

## Step 7: open the dashboard

Leave Terminal. In Finder, open the repo folder and double-click **`start.command`**.

A small Terminal window opens, prints a few lines, and your browser opens your board. You can close the window it opened; the server keeps running in the background.

The first time, macOS may refuse to open the file because it was downloaded from the internet. If that happens, right-click `start.command`, choose Open, and confirm in the dialog. macOS remembers the decision.

`start.command` does three things: it starts the local server if it is not already running, it rebuilds `dashboard.html` from your current tracker, and it opens the browser at `http://127.0.0.1:8765/`. Running it twice does not start a second server: it checks both that the recorded process is alive and that the server answers on its health address, so a server left behind by a crash or a forced restart is replaced rather than trusted.

To stop the server later:

```bash
kill $(cat .server.pid)
```

---

## Did it work?

Go through this list. Each line has an expected result.

| Check | Expected |
|---|---|
| The browser is open at `http://127.0.0.1:8765/` | The address bar shows `127.0.0.1:8765`, not a `file://` path. If it shows `file://`, the Tracker tab is read-only and the Stats tab is empty. |
| The page title and the heading | Your board name from `/setup`, not "Job Board". |
| The Jobs tab | A list of roles from the first scan. Some will be wrong; that is expected, and `/scan-review` is the fix. |
| The Sources tab | The pipeline flow diagram at the top, saying it has nothing to show yet, and below it one row per employer. Most rows should say `ok` or `empty`. Jobnet and TheHub say `manual`, which is correct and permanent. |
| The Tracker tab | Empty, with the message "No tracked applications yet". Nothing is tracked until you track it. |
| The Stats tab | Headings for Outcomes, Funnel, Stage durations, and Aging, all with no data yet. If it shows a yellow banner instead, you opened the file from disk rather than through the server. |
| Codex knows the commands | Start `codex`, type `/`, and check that `apply`, `scan-review`, `setup`, `status`, and `track-job` appear in the list. |
| Your config is real | Open `config/profile.md` in a text editor. It should hold your name, not `Jane Doe`. That exact name and any `@example.com` address are what the renderers refuse to print, so if either is still there, no document will generate. |

If two or three sources say `failed`, that is normal and not your fault: a company changed hiring system, or a token is wrong. The scan carries on regardless. [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) explains how to read the reason.

When all of this looks right, go to [USAGE.md](USAGE.md) for the weekly loop.

---

## If you are not on a Mac

Everything works except two conveniences: `start.command` (a macOS double-click file) and the dashboard buttons that open a new terminal window running your agent. The server's terminal-launching endpoints return an error that includes the exact command to paste instead, so nothing is lost, it is just a copy and paste.

Install and configure exactly as above through step 6, using `bash install.sh` in your shell. Then start the server yourself, from the repo folder:

```bash
source .venv/bin/activate
python3 app/server.py
```

On Windows, activate the environment with `.venv\Scripts\activate` instead of the `source` line.

Leave that window open, and visit `http://127.0.0.1:8765/` in your browser. Stop the server with Control and C.

Rebuild the dashboard after anything that changes the tracker:

```bash
python3 app/dashboard.py
```

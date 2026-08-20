# Drafting in plain ChatGPT: the fallback path

Codex CLI in this repo is the primary path. It reads your master CVs, runs the fit gate, drafts both documents, renders the DOCX and PDF, and updates the tracker in one pass.

This guide covers the case where you are away from your machine and want to draft anyway: a phone, a borrowed laptop, an airport. It gives you Markdown text you paste back into the repo later. It does not replace the workflow, and it cannot render a file or touch the tracker.

## What you give up

| | Codex in the repo | ChatGPT fallback |
|---|---|---|
| Reads your master CVs directly | yes | only what you upload |
| Fit gate against your real record | yes | only against what you uploaded |
| Renders DOCX and PDF | yes | no, you render later |
| Updates the tracker and dashboard | yes | no |
| Checks against other applications for near-duplicates | yes | no |

Everything else, the tailoring method itself, works the same because it is the same instructions.

## Setup, once

1. Open ChatGPT and create a new GPT (My GPTs, then Create).
2. Name it something plain, "CV tailoring".
3. In **Instructions**, paste the full contents of `codex/methodology.md`, then add these four lines at the top:

   > You have no shell and no file system. Skip Step 9 (generation) entirely and skip the tracker steps. Output the CV and the cover letter as two Markdown code blocks the user can copy. Follow every other step, including the fit gate and the 25 consistency checks, and run them by reading the text yourself.

   If the instructions field is too short for the whole file, put the honesty rules, the five levers, Steps 0 to 8, and the Markdown dialect section in Instructions, and upload the full file as knowledge instead.
4. Under **Knowledge**, upload your master CV.
5. Turn off any setting that lets the GPT browse or use your data for training, if you care about that. See the privacy note below.

## Privacy note

Uploading your CV puts your name, contact details, employers, and client names into a third-party account. Before you upload, delete the contact block from the copy you upload: your address, phone, and personal email add nothing to the tailoring and you paste them back in the repo anyway from `config/profile.md`. Do the same with any client name under a confidentiality obligation.

## Drafting

Start the chat with the ad and your constraints:

> Job ad below. Run the fit gate first and tell me PASS, CONDITIONAL, or STOP before drafting anything. Write in the language of the ad. Ask me at most three questions about gaps, then draft.
>
> [paste the full job ad text]

Then follow the exchange the method sets out: gate result, analysis, two or three questions, drafts.

Ask for the output in the repo's shape:

> Give me two Markdown code blocks. First the CV, then the cover letter. Use only these constructs: headers with #, ##, ###, ####; a bold lead-in line that starts with `**Label:** value`; dash bullets in list sections only. No inline bold mid-sentence, no tables, no links.

That last constraint matters. The renderer in this repo is narrow, and anything outside that dialect prints as literal asterisks in the Word file.

## Bringing it back into the repo

At your machine:

1. Create the folder, using the same naming as everything else:

   ```bash
   mkdir -p "outputs/Nordisk Firma - Operations Lead"
   ```

2. Save the two blocks as `cv_<slug>.md` and `cl_<slug>.md` in that folder, where the slug is lowercase company and role joined by underscores, for example `cv_nordisk_firma_operations_lead.md`.

3. Check the contact block against `config/profile.md`, since the uploaded CV was redacted. Fix the name, the contact line, and the initials in both files.

4. Ask Codex to finish the job:

   > Review the two drafts in "outputs/Nordisk Firma - Operations Lead" against the job ad, run the Step 8 consistency checks from codex/methodology.md, fix what fails, render, and score the package.

   Codex has what the fallback did not: your full master CVs, the other applications to check for near-duplicates, and the renderers. Expect it to change things. The draft you carry back is a draft, not a finished package.

5. Render and score, which `/apply` does anyway if you prefer to hand it the whole thing:

   ```bash
   source .venv/bin/activate
   python3 app/render_docx.py "outputs/Nordisk Firma - Operations Lead"
   python3 app/render_pdf.py  "outputs/Nordisk Firma - Operations Lead"
   python3 app/dashboard.py
   ```

## The rules do not change off-machine

The honesty rules hold in ChatGPT exactly as they do in the repo. A chat window with no access to your files is more likely to fill a gap with something plausible, so read the draft with that in mind:

- Check every number against your own CV. If you cannot find it there, cut it.
- Check every employer, client, tool, and certification. Anything you do not recognise came from nowhere real.
- Check the verbs. "Led" and "Built" belong to work you did or directed; shared work gets "Contributed" or "Supported".
- A STOP from the fit gate is still a STOP. It means the ad has a hard requirement your record does not meet, and the honest move is to skip the role, not to draft around it.

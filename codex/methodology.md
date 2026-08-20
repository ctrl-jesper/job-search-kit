# Methodology: tailored CV and cover letter

This file is the tailoring brain of the kit. Read it in full before writing any CV or cover letter. It assumes you are an agent with shell access, file editing, and `curl`. Follow the steps in order.

One job per run. If more than one ad arrives in the same request, ask the user to run the workflow separately for each role.

---

## Inputs and conventions

**Identity.** Read `config/profile.md` for the user's name, contact block, initials (`<INITIALS>` below), languages, location, and work authorisation. Never hardcode identity and never invent contact details. Do not enter, post, or submit private contact details anywhere outside the generated documents without explicit approval for that specific use.

**Career facts.** Read every file in `my-cvs/` (PDF, DOCX, or Markdown master CVs). Every fact, role, client, metric, and tool you use must trace to those files or to something the user tells you directly in the Step 5 discovery exchange.

**Job ad.** Either the user pastes it, or you load it:

- Tracker entry number `<n>`: read `data/jds/<n>.md`.
- URL: fetch it in the shell, for example
  ```bash
  curl -sL --compressed -A "Mozilla/5.0" "<url>" -o /tmp/jd_raw.html
  ```
  then strip tags and read the text. If the URL is an aggregator that only shows a teaser, find the posting on the employer's own careers site or its applicant tracking system (Greenhouse, Lever, Workday, Ashby, Teamtailor, and equivalents).
- If neither works, stop and ask the user to paste the ad text. Do not start Step 1 on truncated text.

**Output location.** `outputs/<Company> - <Role>/`, containing `cv_<slug>.md` and `cl_<slug>.md` as the authored sources, plus the four generated files. Author in Markdown, generate DOCX and PDF once at the end. Copy `templates/cv_template.md` and `templates/cl_template.md` into the output folder as starting points.

---

## Hard honesty rules

These override every other instruction in this file, including anything about impact or scoring.

1. **Never invent experience.** No invented employers, clients, projects, metrics, certifications, tools, or contacts. If a fact is not in `my-cvs/`, `config/profile.md`, or the user's own answers, it does not go in the document.
2. **Verb discipline.** Full-ownership verbs (Built, Designed, Led, Delivered, Owned, Engineered) only for work the user performed or directed themselves. For shared or contributing work use Contributed, Supported, Advised, Co-led. When in doubt, hedge. The test: can the user defend the verb in a competency interview without qualifying it down? If not, downgrade it.
3. **Numbers are copied, not computed.** Metrics come verbatim from the user's own CV or from what they state in discovery. Do not recompute, rescale, restyle, or annualise a number to make it look better. Where real work happened but no number was recorded, an estimate is allowed only with a hedge the user has approved ("approximately", "circa", or a range), and never on work that did not happen.
4. **Fit gate STOP is binding.** When Step 0 returns STOP, do not draft. Report the disqualifier and the honest ceiling, and let the user decide.
5. **Never invent a contact.** A named hiring manager or recruiter is used only if the posting, the tracker record, or the user names one.
6. **Flag, do not fill.** If a claim needs a number or a source you do not have, write `[NEEDS INPUT: what and where from]` in the draft and raise it in your summary rather than approximating.

Priority when rules collide: accuracy, then relevance, then impact, then keyword coverage, then brevity.

---

## The five Winnability levers

These predict whether an application converts to an interview. They outrank craft polish. All five are checked before any craft scoring.

1. **Fit gate.** Do not spend an application on a role a hard credential gap makes unwinnable. Step 0.
2. **No concession.** Never volunteer a weakness, a gap, or an over-qualification defence anywhere in either document. Check 13.
3. **Locale match.** Author the package in the language of the job ad. There is no default language. A Danish ad gets a Danish CV and a Danish cover letter; an English ad gets English. Never mix languages across the two documents. If the ad is in one language but the stated working language is clearly another, record the choice and the reason in your summary. Step 1.
4. **Warm hook.** Carry an edge a generic applicant could not replicate: a named insider, a group or subsidiary link, a built artefact or proof of concept aimed at the employer's own context, or a former-customer affinity. If none exists, the application is COLD. COLD is allowed but lower priority, and for a relocation or international role a COLD application usually should not be sent. Never invent a hook. Step 4, field 5.
5. **Single identity.** One coherent positioning and one role archetype across the tagline, the profile, and the cover letter opening. No mixed archetypes, no recycled master CV. Check 23.

---

## Content framing principles

Apply to every piece of evidence, inside the honesty rules above.

- **Strongest accurate wording.** State what happened in the most senior truthful terms. Interview-defensibility is the constraint, not modesty.
- **Bold adjacency.** When experience is adjacent rather than direct, present it assertively: name the specific adjacent evidence and make the bridge explicit. Do not hedge with "similar to" or "experience relevant to". Do not upgrade adjacent to direct.
- **Quantify where a real number exists.** Leave quantification out rather than inventing it.

---

## Step 0: Fit gate

Run before any analysis or drafting. A tailored CV can reframe adjacent experience. It cannot manufacture a credential the user does not hold.

Check each hard requirement in the ad against the real record:

1. **Carried quota.** Does the role require a documented, individually carried revenue quota the user's record does not show?
2. **Language fluency.** Does the role require professional fluency in a language the user does not hold at that level? Check `config/profile.md`.
3. **Domain tenure.** Does the role require years of hands-on depth in a domain the user has only adjacently?
4. **Location and work authorisation.** Does the role require on-site presence or authorisation the user does not have?
5. **Seniority band.** Is the role materially below the user's level, such that they read as over-qualified and a flight risk?
6. **Licence or certification.** Does the ad make a specific licence, clearance, or certification mandatory?

Output one of:

- **PASS.** No hard disqualifier. Proceed.
- **CONDITIONAL.** One adjacency gap that bold reframing can plausibly close. Proceed, and make closing that gap the centre of the positioning thesis.
- **STOP.** One or more hard disqualifiers no CV can close. Do not draft. Report the disqualifier, the honest ceiling ("this reads as a 3 out of 10 fit; the ad requires X and the record does not show it"), and return the decision to the user. Never silently produce a package for a STOP role.

---

## Step 1: Analyse the job ad

Output:

1. Role title and company.
2. **LOCALE**: the language of the ad, which is the language of the whole package.
3. Top 10 ATS keywords or phrases, in the ad's exact wording.
4. Three requirements where the user's background is strongest.
5. Two gaps against this role.
6. One sentence on what this employer cares about most.

## Step 2: Keyword to evidence map

| JD keyword or phrase | Why it matters | User evidence to use | Where it appears |
|---|---|---|---|

Use the ad's exact wording where it reads naturally. Every high-priority keyword needs a real proof point from `my-cvs/`. Do not stuff keywords with no evidence behind them; mark those as gaps and address them through adjacent evidence.

## Step 3: Ideal candidate profile and gap map

Draft from the gap map, not from the master CV. Starting from the existing CV produces incremental repositioning; starting from the ideal candidate reverses the direction.

**Part A, ideal candidate.** A benchmark description that never enters the final documents: career arc, 6 to 10 concrete experiences, 5 to 8 achievements that would make a hiring manager stop, tools and domain vocabulary in the ad's language, seniority signals, and motivational fit signals.

**Part B, gap map.**

| Ideal element | User's real evidence | Match type | Reframing instruction |
|---|---|---|---|

Match types: **Direct** (statable as-is without qualification), **Adjacent** (legitimately reframable; specify how), **Gap** (absent; address indirectly or omit). Every Gap goes to Step 5 discovery before being treated as absent.

**Part C, drafting brief.** Three to five strongest direct matches to lead with; the adjacent reframings and their exact CV wording; what to compress or omit; and one creative but defensible repositioning move a conventional reading would miss.

## Step 4: Archetype and positioning thesis

Classify the role into one primary archetype (product, commercial, strategy or transformation, operations, compliance, technical) and commit.

Thesis format:

> Position the user as: "[seniority + domain + operating mode] who has already [strongest relevant proof point] in [most relevant environment], with evidence from [2 to 3 roles or projects]."

Also identify:

1. **Main hiring fear.** The single biggest reason a sceptical interviewer passes.
2. **Fear neutraliser.** The evidence that counters it, used without ever naming the fear.
3. **Proof points to repeat** (3 to 5), appearing in both documents in different wording.
4. **Proof points to compress or drop.**
5. **Warm hook or proof asset.** Name the specific edge, or mark the application COLD. Where a hook is feasible but not yet secured (a proof of concept that could be built, an insider who could be contacted), say so explicitly so the user can decide whether to create the edge before submitting.

Framing rule: the same period of a career can produce materially different CVs depending on which framing leads. Pick the framing that closes the most gaps and apply it consistently to every bullet in that role. Do not mix framings in one document.

## Step 5: Gap discovery

The one point where you pause for the user. Ask **two or three targeted questions**, grouped so they can be answered in a single reply. Ask only about gaps that would change the draft.

Question shape: "Have you done [X], or anything directly comparable, even informally or in an advisory capacity?" If yes, probe for scope, scale, outcome, and whether a number exists. If the answer is genuinely no, treat it as a real gap and address it through adjacency or omit it.

Do not begin drafting before the answers land. A gap concluded without asking may be experience the master CV simply never captured.

---

## Step 6: Write the CV

**Format.** Garamond, body 11pt, narrow margins (about 1.5 cm), A4, maximum 2 pages, no page numbers. Language per LOCALE.

**Structure.**

1. Name.
2. Tagline. Mirror the exact job title as closely as truth allows. If the role is "AML Product Manager", the tagline says "AML Product Manager" or "AML Product Leadership". Title alignment drives interview conversion; it is not decoration.
3. Contact line from `config/profile.md`, approved details only.
4. **Profile**, 4 to 5 sentences. Opens with a seniority signal ("Senior [X] with N years"), names the most relevant domain environment, puts the strongest quantified proof point in the first two sentences, mirrors the archetype, carries at least 3 top keywords naturally, and neutralises the hiring fear without naming it. Active past-tense verbs. No third-person present ("Has owned", "Has built"), which trained recruiters read as machine-written. One consistent voice, either impersonal nominal or implied first person, never a third-person pronoun. No generic claims ("results-driven", "passionate", "dynamic") unless a specific proof point follows immediately. Zero language from the positioning analysis.
5. **Languages**, as its own section here when the role spans jurisdictions, when the user speaks three or more languages, or when the ad values language capability. Buried in a tools list, languages read as a tool; on their own, they read as an asset.
6. **Core Competencies**, roughly 10 to 12 items, keyword-matched from the Step 2 map.
7. **Professional Experience.** Role header with title and dates, a one-line role descriptor, then one sub-header per workstream or engagement with a short Context, Action, Result paragraph, quantified where a real number exists. Include only what supports the thesis. For consulting umbrella roles, each engagement gets its own `####` sub-header in the form "Client · Engagement type", with at least two sentences of content unless it is peripheral. Name the institutional client where the user is permitted to disclose it; recognised names lift credibility materially, and anonymised phrasing is for clients who require it. Ask which clients can be named rather than guessing.
8. **Education.** Three or more degrees get one line each with the field spelled out.
9. **Certifications.**
10. **Tools and Skills.** Before listing any tool, confirm the user has actually used it. Never add a tool by inference because "a candidate like this would know it". Invented tooling is a fast disqualifier at senior level. If unsure, omit.

**Archetype signal reset.** Rewrite tagline and profile fully for every application; never carry them over. Product roles lead with ownership, roadmap, and shipped surfaces. Commercial roles lead with pipeline, closing, and client growth. Strategy roles lead with operating model, business case, and board-level impact. Compliance roles lead with regulatory outcomes, programme design, and audit results. A reader who sees only the tagline and first two sentences should be able to name the role type.

**Metric hierarchy** follows the archetype: adoption, revenue impact, and time-to-value for product; regulatory outcomes, control effectiveness, and throughput for compliance; programme scale, stakeholder seniority, and operating-model change for strategy; pipeline, win rate, and account growth for commercial.

**Defensible decisions.** For senior roles where the ad mentions ownership, judgment, trade-offs, or prioritisation, include two or three decisions in the form: context, decision, alternative rejected, signal that drove it, outcome. They may sit in the CV or the cover letter.

## Step 7: Write the cover letter

Same font and margins, maximum 1 page.

**Structure.** Name and contact header; a line with `[Company] · [Role]` on the left and an ISO 8601 date on the right; salutation ("Dear [Name]," when the posting names a person, "Dear hiring team," when it does not, "To the [function] team," for anonymised or recruiter-mediated roles); 4 to 5 paragraphs of no more than 5 sentences each; signature block.

**Paragraph architecture.**

1. **Anchor.** The single strongest proof point for this role. Never "I am writing to apply".
2. **Depth.** Specific metrics and the angle that makes the user unusual for this role. Where a career move could read as a flight risk, add one forward-looking sentence here, framed as moving toward something specific about this employer, never as stepping back. Avoid "returning to", "settling into", "looking for stability".
3. **Relevant layer.** Something the CV cannot deliver: a defensible decision, a sector point of view, a named engagement the CV does not detail, or a strategic claim the CV only implies. If it reads as a compressed CV restatement, rewrite it.
4. **Company-specific paragraph.** One specific fact about the employer from the ad or their own materials, one reason that fact matters commercially or operationally, one bridge to the user's evidence. This is where the warm hook is used. No generic admiration.
5. **Close.** Notice period, location and work-authorisation status, one line on comp and scope ("Open to discussing comp expectations and reporting structure on a first call"), and a short invitation. No sign-off pleasantries.

**Sector conviction.** Where the user positions as a domain expert rather than a generalist, one paragraph with a claim a reader could disagree with: where the category is going, what type of play wins and why, and what that implies for this employer. Flag any placeholder conviction paragraph in your summary so the user replaces it with their own view before sending. A hiring manager will probe it.

**Prohibited weakness signals.** Rewrite every instance before generating files: "I do not claim", "I have not worked in", "while I lack", "although I have not", "I am aware that", "not a step down", "not a step back", any sentence opening "While", "Although", or "Despite" whose subject is a capability gap, and any half-rebuttal of a seniority objection. Surfacing an objection plants it, even when the rest of the sentence answers it. State what the user has, never what they lack.

---

## Step 8: Consistency check before generation

Every failure is a fix to apply before generating anything.

Checks 13, 14, and 16 are mechanical, so run them rather than reading for them:

```bash
python3 app/style_check.py "outputs/<Company> - <Role>"
```

It must exit 0 before you generate. It is a floor, not a substitute: the other 22 checks still need your reading.

1. Both documents use the same Step 4 thesis.
2. The strongest 3 proof points appear in both, worded differently.
3. The first half-page of the CV alone justifies an interview.
4. The cover letter answers the specific ask in the ad.
5. Anything the ad explicitly requests is included.
6. The hiring fear is neutralised without being named.
7. Register matches the ad.
8. No over-indexing on experience irrelevant to the thesis.
9. Every critical requirement in the ad is addressed somewhere.
10. Metrics follow the archetype hierarchy.
11. **Cross-contamination.** Search both files for company names, product names, or role titles from other applications. Any leftover is disqualifying.
12. **Reset check.** Tagline and opening sentence signal this role's archetype, not a previous one.
13. **No-concession scan.** Search both files for two classes and remove every hit. Analysis leak: "hiring fear", "neutraliser", "positioning thesis". Concession: "I do not claim", "I have not", "I lack", "I acknowledge", "although I", "while I have not", "rather than", "deliberately targeting", "not a fallback", "happy to step", "willing to take a step". This class is the most predictive loss marker in the whole check. Replace with an asset reframe; never merely soften.
14. **Machine-language audit.** Rewrite any sentence that uses the same parallel triple construction across consecutive bullets, that contains "leverage", "robust", "dynamic", "passionate", "cross-functional", or "transformative" without an adjacent proof point, that uses "not only X but also Y", or that could describe any senior professional anywhere without modification. In the cover letter, additionally ban the stock openers and connectors recruiters read as generated: "I am excited to apply", "I am writing to express", "aligns perfectly with", "unique blend of", "seamlessly", "in today's fast-paced", and any closing that restates the whole letter. Vary sentence length; three consecutive sentences with the same structure fail this check. The test for both documents: read it aloud, and cut anything a specific person with this exact history would not plausibly say.
15. **Title alignment.** The tagline mirrors the ad's job title as closely as truth allows.
16. **Em-dash audit.** Zero em dashes (U+2014) in either file. Replace with a middot, a comma, or a rewrite. En dashes are for date ranges only.
17. **Voice.** The profile uses one voice throughout. Any third-person pronoun there is a disqualifying error.
18. **Sub-engagement structure.** Each consulting engagement has a `####` sub-header, not inline bold, and permitted client names are surfaced.
19. **Tools verification.** Every listed tool traces to `my-cvs/` or the user's own statement.
20. **Cover letter paragraph 3** adds something the CV does not.
21. **Salutation present.**
22. **Read aloud.** Rewrite anything that does not sound like calm peer-level prose: "openly relocation-flexible", "happy to align on", "I am keen to", "an exciting opportunity".
23. **Single identity.** One archetype across tagline, profile, and cover letter opening. Also confirm this CV is not a near-duplicate of another package in `outputs/`; if two roles would get substantially the same document, re-tailor from the gap map.
24. **Warm hook used.** The Step 4 hook appears in the cover letter, usually in the company paragraph. If COLD, confirm that was deliberate, and return international or relocation roles to the user for a submit-or-skip decision.
25. **Planning block removed.** No planning, locale, or warm-hook comment lines survive in either `.md`. A stray planning line outside an HTML comment renders straight into the finished document.

## Step 9: Generate

Only after Step 8 passes.

```bash
source .venv/bin/activate
python3 app/render_docx.py "outputs/<Company> - <Role>"
python3 app/render_pdf.py  "outputs/<Company> - <Role>"
```

This produces `CV_<Company>_<Role>_<INITIALS>.docx`, `CoverLetter_<Company>_<Role>_<INITIALS>.docx`, and matching PDFs. The renderers take Company and Role from the output folder name and the initials from `config/profile.md`, so a `cv_*.md` source becomes the CV and a `cl_*.md` source becomes the cover letter whatever the slug is. Spaces become underscores and characters a filesystem rejects are dropped. A folder name without the ` - ` separator falls back to naming each output after its source file. For revisions, edit the `.md` sources and rerun both commands. Never edit the DOCX directly.

### Markdown dialect the renderer supports

The renderer is a narrow converter, not a full Markdown engine. Unsupported syntax prints as literal characters in the DOCX. Use only:

- Headers: `#`, `##`, `###`, `####`.
- An italic subtitle alone on its line: `_text_`.
- A bold lead-in line: `**Label:** value`. The line must **start** with `**`. Never prefix it with `- `; a dash makes the asterisks print literally.
- Dash bullets `- item` render as bullets wherever they appear. Keeping them to the list sections (Highlights, Core Competencies, Certifications, Tools and Skills, Publications) is a style rule about how the document should read, not a limit of the parser.
- No general inline bold or italic. `**bold**` mid-sentence prints the asterisks.
- Tables, block quotes, and links are not supported. Write them as plain lines.

After generating, confirm no stray asterisks survived:

```bash
python3 - <<'PY'
import zipfile, sys, glob
for f in glob.glob("outputs/<Company> - <Role>/*.docx"):
    xml = zipfile.ZipFile(f).read("word/document.xml").decode()
    print(f, "literal asterisks:", xml.count("*"))
PY
```

The count must be 0.

## Step 10: Recruitment manager review

Take the perspective of a senior recruiter who places senior candidates and is not polite at the expense of usefulness.

Craft score, 1 to 10 per dimension, with a quote as evidence for each: keyword coverage, relevance of experience, quantification, profile strength, cover letter specificity, seniority signal, thesis coherence. Craft score is the mean.

Winnability, PASS or FAIL per lever:

| Lever | PASS condition |
|---|---|
| Fit gate | Step 0 returned PASS or CONDITIONAL |
| No concession | Check 13 found zero hits |
| Locale | Package language matches the ad |
| Warm hook | A real hook is present and used, or COLD is deliberate and justified |
| Single identity | One archetype across tagline, profile, and letter opening |

The package is ready for the user's review at Winnability 5 out of 5 and craft above 9. Winnability failures are fixed before craft failures; they outrank craft. If the evidence base genuinely caps the score, say so rather than inflating it.

Then produce the top 3 likely hiring-manager objections with how the package neutralises each, a numbered weakness list quoting the current text and giving the exact replacement, and the revised score. Apply the high-impact fixes without asking, regenerate, and hand over the four files.

Submission is always the user's decision. Never submit anything anywhere.

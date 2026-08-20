"""Shared markdown parser for the CV and cover-letter renderers.

This is a deliberately narrow markdown subset, not a general engine. Both
render_docx.py and render_pdf.py render the block list this module produces,
so a source file looks identical in DOCX and PDF.

Supported syntax:
    # Name                  -> title (centered, large)
    ## line                 -> centered header line (only before the first '---')
    ---                     -> section divider (horizontal rule)
    ## Section              -> section heading (after the first '---')
    ### Entry               -> entry heading (e.g. an employer line)
    #### Sub-entry          -> smaller heading
    _text_                  -> italic line
    **Label:** value        -> bold lead-in label followed by plain value
                               (the line MUST start with "**"; a leading
                               "- " dash disables this and prints literally)
    - item                  -> bullet
    |||                     -> inside a bullet block, splits it into two columns
    plain text              -> body paragraph

There is no general inline bold/italic outside the "**Label:** value" lead-in
line. Anything else, including mid-sentence **bold**, is treated as a plain
paragraph and prints literally. HTML comments and a leading 'OUTPUT:' line
are ignored.

Contact-block tokens:
    Templates carry placeholder tokens like {{NAME}}, {{EMAIL}}, {{PHONE}},
    {{LOCATION}}, {{LINKEDIN}} in the title/header lines. Call
    substitute_tokens() on the raw markdown text, before parse_markdown(),
    to fill them in from config.load_profile(). A profile key that is
    missing or empty renders as an empty string (with a printed warning),
    never as a literal "{{TOKEN}}" in the output document.

    substitute_tokens() first calls check_profile_is_personalised(), which
    raises SystemExit while config/profile.md is still the shipped example.
    That is the only thing standing between an unpersonalised install and a
    finished CV in someone else's name.
"""

from __future__ import annotations

import re
import sys
from typing import List, Tuple

Block = Tuple  # (kind, *payload)

_TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")

# The identity shipped in config/profile.example.md. An install that has not
# been personalised still parses cleanly, so nothing else in the pipeline
# notices, and the renderer would happily produce a Jane Doe CV.
_EXAMPLE_NAME = "jane doe"
_EXAMPLE_EMAIL_DOMAIN = "@example.com"

_UNPERSONALISED_MESSAGE = (
    "config/profile.md still holds the example identity (Jane Doe / "
    "jane.doe@example.com), so the documents would carry someone else's name.\n"
    "Fix it in one of two ways, then run this command again:\n"
    "  - run /setup in Codex, which interviews you and fills the file in, or\n"
    "  - open config/profile.md in a text editor and replace Name, Email, "
    "Phone, Location, LinkedIn, and Initials with your own."
)


def check_profile_is_personalised(profile: dict) -> None:
    """Stop the render when config/profile.md is still the shipped example.

    The example profile carries realistic-looking values rather than
    bracketed placeholders, so a "did you fill this in" test that looks for
    brackets never fires. This checks the two values that identify the
    example directly, and exits with a message naming /setup.
    """
    name = str(profile.get("name") or "").strip().lower()
    email = str(profile.get("email") or "").strip().lower()
    if name == _EXAMPLE_NAME or email.endswith(_EXAMPLE_EMAIL_DOMAIN):
        raise SystemExit(_UNPERSONALISED_MESSAGE)


def substitute_tokens(text: str, profile: dict) -> str:
    """Replace {{TOKEN}} placeholders in `text` with values from `profile`.

    Token names are matched case-insensitively against profile keys (e.g.
    {{NAME}} -> profile["name"], {{LINKEDIN}} -> profile["linkedin"]).
    A token with no matching profile key, or an empty value, is replaced
    with an empty string and a warning is printed to stderr. This guarantees
    no literal "{{TOKEN}}" ever reaches a rendered document.

    Refuses to run at all while the profile is still the shipped example,
    so an unpersonalised install cannot render a Jane Doe CV in silence.
    """
    check_profile_is_personalised(profile)

    def _replace(match: "re.Match[str]") -> str:
        key = match.group(1).lower()
        value = profile.get(key, "")
        if not value:
            print(
                f"Warning: profile is missing '{key}', leaving {{{{{match.group(1)}}}}} blank",
                file=sys.stderr,
            )
            return ""
        return value

    return _TOKEN_RE.sub(_replace, text)


def _strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def _make_bullet_block(items: List[str]) -> Block:
    """Turn a run of bullet lines into a one-column or two-column block."""
    if "|||" in items:
        split = items.index("|||")
        left = items[:split]
        right = items[split + 1 :]
        return ("twocol", left, right)
    return ("bullets", items)


def parse_markdown(text: str) -> List[Block]:
    text = _strip_comments(text)
    lines = text.split("\n")

    blocks: List[Block] = []
    bullet_buffer: List[str] = []
    seen_first_rule = False

    def flush_bullets() -> None:
        if bullet_buffer:
            blocks.append(_make_bullet_block(list(bullet_buffer)))
            bullet_buffer.clear()

    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped:
            flush_bullets()
            continue

        if stripped.upper().startswith("OUTPUT:"):
            continue

        if stripped == "|||":
            bullet_buffer.append("|||")
            continue

        if stripped.startswith("- "):
            bullet_buffer.append(stripped[2:].strip())
            continue

        flush_bullets()

        if stripped == "---":
            seen_first_rule = True
            blocks.append(("rule",))
            continue

        if stripped.startswith("#### "):
            blocks.append(("subentry", stripped[5:].strip()))
            continue
        if stripped.startswith("### "):
            blocks.append(("entry", stripped[4:].strip()))
            continue
        if stripped.startswith("## "):
            content = stripped[3:].strip()
            kind = "section" if seen_first_rule else "header"
            blocks.append((kind, content))
            continue
        if stripped.startswith("# "):
            blocks.append(("title", stripped[2:].strip()))
            continue

        leadin = re.match(r"^\*\*(.+?):\*\*\s*(.*)$", stripped)
        if leadin:
            blocks.append(("leadin", leadin.group(1).strip(), leadin.group(2).strip()))
            continue

        if len(stripped) >= 2 and stripped.startswith("_") and stripped.endswith("_"):
            blocks.append(("italic", stripped[1:-1].strip()))
            continue

        blocks.append(("para", stripped))

    flush_bullets()
    return blocks


def find_sources(target: str) -> List[str]:
    """Resolve a CLI argument to a list of source .md files.

    Accepts either a folder containing CV / cover-letter markdown sources, or a
    single .md path. Inside a folder, any .md file whose name starts with "cv",
    "cl", or "cover" (case-insensitive) is treated as a source. The rendered
    file is named by output_path() below, from the output folder and the
    profile initials, not from the source's own base name.
    """
    import glob
    import os

    if os.path.isdir(target):
        found = []
        for path in sorted(glob.glob(os.path.join(target, "*.md"))):
            name = os.path.basename(path).lower()
            if name.startswith("cv") or name.startswith("cl") or name.startswith("cover"):
                found.append(path)
        return found
    if target.endswith(".md") and os.path.isfile(target):
        return [target]
    return []


# ------------------------------------------------------------ output names ---

# Characters Windows, macOS, and Linux disagree about. Dropped rather than
# substituted, so a company name like "Nordea A/S" cannot create a subfolder.
_ILLEGAL_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

_FOLDER_SEPARATOR = " - "

_warned_about_initials = False


def sanitise_filename_part(text: str) -> str:
    """Turn one name fragment into a safe filename component.

    Illegal characters are dropped, runs of whitespace become single
    underscores, a hyphen left standing alone between two words is dropped
    with them, and leading or trailing separators are trimmed. Returns ""
    when nothing usable survives, which callers read as "fall back".
    """
    cleaned = _ILLEGAL_FILENAME_CHARS.sub("", text)
    cleaned = re.sub(r"\s+", "_", cleaned.strip())
    cleaned = re.sub(r"_-+_", "_", cleaned)
    cleaned = re.sub(r"_{2,}", "_", cleaned)
    return cleaned.strip("_.-")


def _document_prefix(source_basename: str) -> str:
    """"CV" for a cv_*.md source, "CoverLetter" for a cl_*/cover_*.md source."""
    name = source_basename.lower()
    if name.startswith("cv"):
        return "CV"
    return "CoverLetter"


def output_path(src: str, profile: dict, extension: str) -> str:
    """Where the rendered document for `src` should be written.

    The deliverable name is built from the output folder, which the workflow
    names "outputs/<Company> - <Role>/", plus the initials in
    config/profile.md:

        outputs/Acme Bank - Analyst/cv_acme_analyst.md
            -> outputs/Acme Bank - Analyst/CV_Acme_Bank_Analyst_JD.docx

    A folder name without the " - " separator, or one that sanitises to
    nothing, falls back to the source's own base name so an ad-hoc folder
    still renders. Missing initials drop the suffix and print one note to
    stderr; they never block a render.
    """
    import os

    global _warned_about_initials

    # The folder is kept exactly as the caller wrote it, relative or absolute,
    # so the printed path is the one they can paste into the tracker.
    folder = os.path.dirname(src)
    source_basename = os.path.splitext(os.path.basename(src))[0]
    folder_name = os.path.basename(os.path.abspath(folder))

    company_raw, separator, role_raw = folder_name.partition(_FOLDER_SEPARATOR)
    company = sanitise_filename_part(company_raw) if separator else ""
    role = sanitise_filename_part(role_raw) if separator else ""

    if not company or not role:
        return os.path.join(folder, f"{source_basename}.{extension}")

    parts = [_document_prefix(source_basename), company, role]

    initials = sanitise_filename_part(str(profile.get("initials") or ""))
    if initials:
        parts.append(initials)
    elif not _warned_about_initials:
        print(
            "Note: config/profile.md has no 'Initials' key, so the generated "
            "filenames end with the role instead of your initials.",
            file=sys.stderr,
        )
        _warned_about_initials = True

    return os.path.join(folder, "_".join(parts) + f".{extension}")

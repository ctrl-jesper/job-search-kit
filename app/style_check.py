#!/usr/bin/env python3
"""Scan CV and cover-letter Markdown sources for the register failures that
methodology Step 8 bans, before anything is rendered.

Usage:
    python3 app/style_check.py "outputs/<Company> - <Role>"   # a folder
    python3 app/style_check.py path/to/cl_acme_analyst.md     # one file

Exit 0 when clean, 1 when something has to be fixed, 2 on a bad argument.

Three things are checked, all of them mechanical. Everything else in Step 8
needs judgment and stays the agent's job.

  Em dashes         Check 16 demands zero U+2014 in either file.
  Machine language  The unconditional bans in Check 14: stock openers and
                    connectors a recruiter reads as generated.
  Concessions       Check 13, the openings that name a gap before answering
                    it. Naming it is what does the damage.

Check 14 also asks the agent to rewrite "leverage", "robust", "dynamic",
"passionate", "cross-functional", and "transformative" where no proof point
sits next to them. Whether a proof point is adjacent is a judgment a script
cannot make, so those words are listed separately as REVIEW lines and do not
by themselves fail the run.

The lists below are copied from codex/methodology.md, Step 8, checks 13, 14,
16, and 22. That file is the authority; when it changes, change these to match.
"""

from __future__ import annotations

import sys

EM_DASH = "—"

# Check 14, the unconditional bans, plus the two register phrases named in
# Check 22. Matched case-insensitively as substrings.
BANNED_PHRASES = [
    "i am excited to apply",
    "i am writing to express",
    "i am writing to apply",
    "aligns perfectly with",
    "unique blend of",
    "seamlessly",
    "in today's fast-paced",
    "not only",
    "happy to discuss at your convenience",
    "happy to align on",
    "i am keen to",
    "an exciting opportunity",
    "openly relocation-flexible",
]

# Check 13. The most predictive loss marker in the whole methodology.
CONCESSION_PHRASES = [
    "although i lack",
    "although i have not",
    "although i am not",
    "while i lack",
    "while i have not",
    "while i am not",
    "despite limited",
    "despite my limited",
    "i do not claim",
    "i have not worked in",
    "i am aware that",
    "not a step down",
    "not a step back",
    "willing to take a step",
    "happy to step",
]

# Check 14's conditional words. Reported, never fatal on their own.
REVIEW_WORDS = [
    "leverage", "robust", "dynamic", "passionate",
    "cross-functional", "transformative",
]


def scan_text(path: str, text: str) -> tuple[list[str], list[str]]:
    """Return (failures, review_notes) as "path:line: reason" strings."""
    failures: list[str] = []
    reviews: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        lowered = line.lower()
        if EM_DASH in line:
            failures.append(f"{path}:{number}: em dash (check 16)")
        for phrase in BANNED_PHRASES:
            if phrase in lowered:
                failures.append(f"{path}:{number}: machine language '{phrase}' (check 14)")
        for phrase in CONCESSION_PHRASES:
            if phrase in lowered:
                failures.append(f"{path}:{number}: concession '{phrase}' (check 13)")
        for word in REVIEW_WORDS:
            if word in lowered:
                reviews.append(f"{path}:{number}: '{word}' needs an adjacent proof point (check 14)")
    return failures, reviews


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2

    try:
        from .md_parse import find_sources
    except ImportError:  # running directly: `python3 app/style_check.py`
        from md_parse import find_sources

    sources = find_sources(argv[0])
    if not sources:
        print(f"No CV or cover-letter markdown sources found in: {argv[0]}")
        return 2

    failures: list[str] = []
    reviews: list[str] = []
    for path in sources:
        with open(path, encoding="utf-8") as fh:
            file_failures, file_reviews = scan_text(path, fh.read())
        failures.extend(file_failures)
        reviews.extend(file_reviews)

    for note in reviews:
        print(f"REVIEW {note}")
    for failure in failures:
        print(f"FAIL   {failure}")

    if failures:
        print(f"\n{len(failures)} to fix in {len(sources)} file(s). Rewrite them, then run this again.")
        return 1
    print(f"Clean: {len(sources)} file(s), no em dashes, no banned phrases, no concessions.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

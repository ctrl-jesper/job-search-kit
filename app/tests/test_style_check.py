"""Tests for the pre-render style gate.

Everything is written into a temp folder, so no repo file is read or changed.
No network, no config, no tracker.

Run with pytest, or directly:
    python app/tests/test_style_check.py
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    # Lets this file run as `python app/tests/test_style_check.py`.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app import style_check

CLEAN_CV = """# Anna Larsen
## Head of Compliance | Payments
---
## Profile
Built the AML programme for a payments institution across four markets.
"""

DIRTY_CL = """# Anna Larsen
While I lack direct quota experience, I am excited to apply for this role.
A settlement redesign, delivered seamlessly — across four markets.
"""


def _folder_with(files: dict[str, str], directory: Path) -> Path:
    for name, text in files.items():
        (directory / name).write_text(text, encoding="utf-8")
    return directory


# ------------------------------------------------------------- happy path ----

def test_clean_file_passes():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _folder_with({"cv_anna.md": CLEAN_CV}, Path(tmp))
        assert style_check.main([str(folder)]) == 0


# ----------------------------------------------------------- failure paths ----

def test_dirty_file_fails_and_names_every_hit():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _folder_with({"cl_anna.md": DIRTY_CL}, Path(tmp))
        assert style_check.main([str(folder)]) == 1

        failures, reviews = style_check.scan_text("cl_anna.md", DIRTY_CL)
        reasons = " ".join(failures)
        assert "concession 'while i lack'" in reasons
        assert "machine language 'i am excited to apply'" in reasons
        assert "machine language 'seamlessly'" in reasons
        assert "em dash" in reasons
        # Line numbers are what makes the output actionable.
        assert all(hit.startswith("cl_anna.md:") for hit in failures)
        assert reviews == []


def test_one_dirty_file_fails_a_whole_folder():
    with tempfile.TemporaryDirectory() as tmp:
        folder = _folder_with(
            {"cv_anna.md": CLEAN_CV, "cl_anna.md": DIRTY_CL}, Path(tmp)
        )
        assert style_check.main([str(folder)]) == 1


def test_review_words_are_reported_but_do_not_fail():
    text = "Led a cross-functional team through the migration.\n"
    failures, reviews = style_check.scan_text("cv_anna.md", text)
    assert failures == []
    assert len(reviews) == 1
    assert "cross-functional" in reviews[0]


def test_a_folder_with_no_sources_exits_2():
    with tempfile.TemporaryDirectory() as tmp:
        assert style_check.main([tmp]) == 2


def _run_all() -> int:
    tests = [
        value for name, value in sorted(globals().items())
        if name.startswith("test_") and callable(value)
    ]
    failures = 0
    for test in tests:
        try:
            test()
            print(f"PASS {test.__name__}")
        except Exception as error:  # noqa: BLE001 - the runner reports every failure
            failures += 1
            print(f"FAIL {test.__name__}: {type(error).__name__}: {error}")
    print(f"\n{len(tests) - failures}/{len(tests)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(_run_all())

#!/usr/bin/env bash
#
# One-time setup for the job search kit. Safe to run again at any time:
# nothing here overwrites your own files.
#
#   bash install.sh
#
set -euo pipefail

# Work from the folder this script lives in, whatever folder you ran it from.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_ROOT"

VENV_DIR=".venv"
VENV_PYTHON="$VENV_DIR/bin/python3"
REQUIREMENTS="app/requirements.txt"
MINIMUM_PYTHON="3.10"
CODEX_PROMPTS_DIR="$HOME/.codex/prompts"

say()  { printf '%s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }
fail() { printf '\nSetup stopped: %s\n' "$*" >&2; exit 1; }

say "Setting up the job search kit in:"
say "  $REPO_ROOT"

# ------------------------------------------------------------------ python --
step "Checking Python"

if ! command -v python3 >/dev/null 2>&1; then
    fail "python3 is not installed. Install Python $MINIMUM_PYTHON or newer from python.org, then run this again."
fi

PYTHON_VERSION="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
VERSION_CHECK="import sys; wanted = tuple(int(p) for p in '$MINIMUM_PYTHON'.split('.')); sys.exit(0 if sys.version_info[:2] >= wanted else 1)"
if ! python3 -c "$VERSION_CHECK"; then
    fail "Python $PYTHON_VERSION is too old. This kit needs $MINIMUM_PYTHON or newer. Install a newer Python from python.org, then run this again."
fi
say "Python $PYTHON_VERSION found."

# ------------------------------------------------------------ environment --
step "Preparing the private Python environment"

if [ -d "$VENV_DIR" ] && [ -x "$VENV_PYTHON" ]; then
    say "Reusing the existing environment in $VENV_DIR."
else
    say "Creating $VENV_DIR (this keeps the kit's packages out of your system Python)."
    python3 -m venv "$VENV_DIR" || fail "could not create the environment in $VENV_DIR."
fi

[ -f "$REQUIREMENTS" ] || fail "$REQUIREMENTS is missing, so there is no package list to install."

say "Installing the required packages. This can take a minute the first time."
"$VENV_PYTHON" -m pip install --quiet --upgrade pip
"$VENV_PYTHON" -m pip install --quiet -r "$REQUIREMENTS" || fail "package installation failed. Scroll up for the reason."
say "Packages ready."

# ---------------------------------------------------------------- config ----
step "Creating your configuration files"

copy_example_if_missing() {
    local example="$1"
    local target="$2"
    if [ ! -f "$example" ]; then
        say "  skipped $target: the example file $example is missing."
        return
    fi
    if [ -f "$target" ]; then
        say "  kept $target (yours, left untouched)."
    else
        cp "$example" "$target"
        say "  created $target from the example."
    fi
}

copy_example_if_missing "config/profile.example.md"   "config/profile.md"
copy_example_if_missing "config/sources.example.yaml" "config/sources.yaml"
copy_example_if_missing "config/keywords.example.yaml" "config/keywords.yaml"

# --------------------------------------------------------------- folders ----
step "Creating the working folders"

"$VENV_PYTHON" -c "from app import config; config.ensure_runtime_dirs()" \
    || fail "could not create the working folders. Check that the app/ folder is intact."
say "Folders for your CVs, outputs, and tracker data are in place."

# --------------------------------------------------------- codex prompts ----
step "Codex slash commands"

say "The kit ships five commands for Codex: /setup, /apply, /track-job, /scan-review, /status."
say "Installing them copies five files into $CODEX_PROMPTS_DIR."
printf 'Install them now? [Y/n] '
read -r INSTALL_PROMPTS || INSTALL_PROMPTS=""
# Pressing Return answers yes, which is what the setup guide tells you to do.
INSTALL_PROMPTS="${INSTALL_PROMPTS:-y}"

case "$INSTALL_PROMPTS" in
    [nN]|[nN][oO])
        say "Skipped. You can install them later with:"
        say "  mkdir -p \"$CODEX_PROMPTS_DIR\" && cp codex/prompts/*.md \"$CODEX_PROMPTS_DIR\"/"
        ;;
    *)
        mkdir -p "$CODEX_PROMPTS_DIR"
        cp codex/prompts/*.md "$CODEX_PROMPTS_DIR"/
        say "Installed. Restart Codex to see the new commands."
        ;;
esac

# ------------------------------------------------------------- dashboard ----
step "Building the dashboard"

"$VENV_PYTHON" app/dashboard.py || fail "the dashboard could not be built. Scroll up for the reason."

chmod +x start.command

# ----------------------------------------------------------------- done -----
cat <<'NEXT'

Setup finished. Three things left, in this order:

  1. Put your current CV into the my-cvs/ folder. PDF, Word, or Markdown all
     work. Everything the kit writes about you comes from that file, and
     /setup reads it for suggested answers, so dropping it in first saves
     you typing.

  2. Run codex in this folder and type /setup. It interviews you for a few
     minutes and fills in config/profile.md, config/keywords.yaml, and
     config/sources.yaml for you. Prefer to do it by hand? Two files need
     your attention, not one. Open config/profile.md and replace the example
     values with your own name, contact details, languages, and work
     authorisation. Until you do, the file says Jane Doe, and the renderers
     stop rather than put that name on a CV. Then open config/sources.yaml
     and replace the example employers with real employers in your own
     industry, looking up each one's job board. The shipped examples are
     technology and fintech companies, so leaving them in place returns
     nothing usable if you work in another field.

  3. Double-click start.command to open the dashboard in your browser.

Optional: config/sources.yaml lists the employers and job boards to scan, and
config/keywords.yaml scores how well a job matches you. Edit either whenever
you like.
NEXT

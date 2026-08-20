"""Command-line front end for the job tracker.

Usage:
    python app/track_job_cli.py <url-or-scan-id>
    python app/track_job_cli.py --manual --url <url> --role "<role>" \
        --company "<company>" [--tier A|B|C] [--deadline YYYY-MM-DD] \
        [--location "<location>"] [--note "<note>"]
    python app/track_job_cli.py --enrich --entry <n> [--jd-src <file>] \
        [--jd-status ok|partial|failed] [--contact-name "<name>"] ...
    python app/track_job_cli.py --dismiss <scan-id>
    python app/track_job_cli.py --undismiss <url>

Auto mode (a single positional argument):
    - An argument starting with http:// or https:// is resolved against the
      latest scan results, by exact URL first and then by job-ID token.
    - Anything else is treated as a scan ID.
    - A URL with no scan match exits 4, which tells the caller to retry in
      manual mode.

Dismiss mode:
    --dismiss takes a scan ID, looks the job up in the latest scan, and files
    the whole scan record in data/dismissed.json. Store the full record rather
    than a bare URL: the dashboard renders dismissed rows from the same fields
    it renders live ones from, so a {url, date, reason} stub shows as a blank
    row. --undismiss takes the URL back out again.

Exit codes:
    0  added, enriched, dismissed, or undismissed successfully
    1  duplicate (already tracked)
    2  invalid argument, entry not found, or scan ID not found
    3  internal error
    4  URL not found in the latest scan results
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):
    # Lets this file run as `python app/track_job_cli.py` from the repo root.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import tracker_core as tc

UNKNOWN_COMPANY = "an unnamed company"


def looks_like_url(text: str) -> bool:
    return text.startswith("http://") or text.startswith("https://")


def print_added(response: dict) -> None:
    company = response["company"] or UNKNOWN_COMPANY
    print(
        f"Added #{response['entry_number']}: {response['role']} at {company} "
        f"(status={response['status']}, apply={response['apply_label']})"
    )


def cmd_manual(args: argparse.Namespace) -> int:
    if not args.url:
        print("--manual requires --url", file=sys.stderr)
        return 2
    if not args.role:
        print("--manual requires --role", file=sys.stderr)
        return 2
    try:
        response = tc.track_manual_job(
            role=args.role,
            company=args.company,
            url=args.url,
            tier=args.tier,
            deadline=args.deadline,
            location=args.location,
            note=args.note,
        )
    except tc.TrackerError as error:
        return handle_tracker_error(error)
    print_added(response)
    return 0


def cmd_enrich(args: argparse.Namespace) -> int:
    if args.entry is None:
        print("--enrich requires --entry", file=sys.stderr)
        return 2
    try:
        record = tc.enrich_entry(
            args.entry,
            jd_src=args.jd_src,
            jd_status=args.jd_status,
            contact_name=args.contact_name,
            contact_title=args.contact_title,
            contact_email=args.contact_email,
            contact_phone=args.contact_phone,
            contact_source=args.contact_source,
        )
    except tc.TrackerError as error:
        return handle_tracker_error(error)
    print(
        f"Enriched #{record['entry_number']}: jd_status={record.get('jd_status')}, "
        f"jd_file={record.get('jd_file') or 'none'}, "
        f"contact={record.get('contact_name') or 'none'}"
    )
    return 0


def cmd_dismiss(args: argparse.Namespace) -> int:
    """File a scanned job in the dismissed archive, by its scan ID.

    tracker_core.dismiss_job does the scan lookup and stores the whole job
    record, which is the shape the dashboard's dismissed rows expect.
    """
    scan_id = (args.dismiss or "").strip()
    if not scan_id:
        print("--dismiss requires a scan ID", file=sys.stderr)
        return 2
    if looks_like_url(scan_id):
        print(
            "--dismiss takes a scan ID, not a URL. The ID is the 'id' field of "
            "the job in data/latest_scan.json.",
            file=sys.stderr,
        )
        return 2
    try:
        response = tc.dismiss_job(scan_id)
    except tc.TrackerError as error:
        return handle_tracker_error(error)
    entry = response.get("entry", {})
    if response.get("already_dismissed"):
        print(f"Already dismissed: {entry.get('title')} at {entry.get('company')}")
        return 0
    print(
        f"Dismissed {entry.get('title')} at {entry.get('company')} "
        f"({response.get('total_dismissed')} dismissed in total)"
    )
    return 0


def cmd_undismiss(args: argparse.Namespace) -> int:
    """Take a URL back out of the dismissed archive so scans surface it again."""
    url = (args.undismiss or "").strip()
    if not url:
        print("--undismiss requires a URL", file=sys.stderr)
        return 2
    try:
        response = tc.undismiss_job(url)
    except tc.TrackerError as error:
        return handle_tracker_error(error)
    print(f"Undismissed {url} ({response.get('total_dismissed')} dismissed in total)")
    return 0


def cmd_auto(args: argparse.Namespace) -> int:
    argument = (args.arg or "").strip()
    if not argument:
        print(
            "Usage: python app/track_job_cli.py <url-or-scan-id>", file=sys.stderr
        )
        return 2

    try:
        if looks_like_url(argument):
            response = tc.track_by_url(argument)
        else:
            response = tc.track_scan_job(argument)
    except tc.TrackerError as error:
        return handle_tracker_error(error)

    print_added(response)
    return 0


def handle_tracker_error(error: tc.TrackerError) -> int:
    """Turn a TrackerError into a message on stderr and a shell exit code."""
    if error.status_code == 409:
        extra = error.extra
        print(
            f"Already tracked as #{extra.get('entry_number')} "
            f"({extra.get('status')}): {extra.get('role')} at "
            f"{extra.get('company') or UNKNOWN_COMPANY}",
            file=sys.stderr,
        )
        return 1
    if error.status_code == 404 and error.message == "url_not_in_scan":
        print(f"NOT_IN_SCAN: {error.extra.get('url')}", file=sys.stderr)
        return 4
    if error.status_code == 404:
        print(f"Not found: {error.message}", file=sys.stderr)
        return 2
    if error.status_code == 400:
        print(f"Bad input: {error.message}", file=sys.stderr)
        return 2
    print(f"Error ({error.status_code}): {error.message}", file=sys.stderr)
    return 3


def main() -> int:
    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("arg", nargs="?", help="URL or scan ID (auto-detected)")
    parser.add_argument("--manual", action="store_true", help="manual-add mode")
    parser.add_argument(
        "--enrich", action="store_true",
        help="attach a job description and contact details to an existing entry",
    )
    parser.add_argument(
        "--dismiss", metavar="SCAN_ID",
        help="file a scanned job in data/dismissed.json, by its scan ID",
    )
    parser.add_argument(
        "--undismiss", metavar="URL",
        help="remove a URL from data/dismissed.json",
    )
    parser.add_argument("--url")
    parser.add_argument("--role")
    parser.add_argument("--company")
    parser.add_argument("--tier")
    parser.add_argument("--deadline")
    parser.add_argument("--location")
    parser.add_argument("--note")
    parser.add_argument("--entry", type=int, help="entry number to enrich")
    parser.add_argument(
        "--jd-src", dest="jd_src",
        help="path to a file holding the job description text",
    )
    parser.add_argument("--jd-status", dest="jd_status", help="ok | partial | failed")
    parser.add_argument("--contact-name", dest="contact_name")
    parser.add_argument("--contact-title", dest="contact_title")
    parser.add_argument("--contact-email", dest="contact_email")
    parser.add_argument("--contact-phone", dest="contact_phone")
    parser.add_argument("--contact-source", dest="contact_source")
    args = parser.parse_args()

    if args.dismiss is not None:
        return cmd_dismiss(args)
    if args.undismiss is not None:
        return cmd_undismiss(args)
    if args.enrich:
        return cmd_enrich(args)
    if args.manual:
        return cmd_manual(args)
    return cmd_auto(args)


if __name__ == "__main__":
    sys.exit(main())

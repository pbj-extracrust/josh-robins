"""Command-line entry point. Run as: python -m jobbot.cli <command> ...

Commands:
  fetch                          Pull postings from configured sources, filter, add matches to tracker
  add-manual                     Add one job you found/pasted yourself
  list [--status STATUS]         List tracked applications
  status <dedupe_key> <status>   Update an application's status
  tailor <dedupe_key>            Generate a tailored resume/cover letter draft
  tailor-apply <dedupe_key> <f>  Apply a manually-obtained tailoring JSON response
  autofill <dedupe_key>          Open the application form and autofill known fields (never submits)
"""

import argparse
import sys

from jobbot import config
from jobbot import tailor as tailor_mod
from jobbot import tracker
from jobbot.filters import filter_jobs
from jobbot.models import Job
from jobbot.sources import ashby, greenhouse, lever, manual, remotive

VALID_STATUS_ARGS = sorted(tracker.VALID_STATUSES)


def cmd_fetch(args):
    criteria = config.load_criteria()
    companies = config.load_companies()

    jobs: list[Job] = []
    for token in companies["greenhouse"]:
        try:
            jobs += greenhouse.fetch(token)
        except Exception as e:
            print(f"[greenhouse:{token}] fetch failed: {e}", file=sys.stderr)
    for site in companies["lever"]:
        try:
            jobs += lever.fetch(site)
        except Exception as e:
            print(f"[lever:{site}] fetch failed: {e}", file=sys.stderr)
    for board in companies["ashby"]:
        try:
            jobs += ashby.fetch(board)
        except Exception as e:
            print(f"[ashby:{board}] fetch failed: {e}", file=sys.stderr)
    if companies["remotive_searches"]:
        try:
            jobs += remotive.fetch_many(companies["remotive_searches"])
        except Exception as e:
            print(f"[remotive] fetch failed: {e}", file=sys.stderr)

    print(f"Fetched {len(jobs)} raw postings from {len(jobs) and 'configured sources' or 'no sources (check config/companies.yaml)'}")

    results = filter_jobs(jobs, criteria)
    added, updated, matched = 0, 0, 0
    for r in results:
        if not r.matched:
            continue
        matched += 1
        _, was_new = tracker.upsert_job(r.job, r.reasons)
        if was_new:
            added += 1
        else:
            updated += 1

    print(f"{matched} matched your criteria ({added} new, {updated} already tracked).")


def cmd_add_manual(args):
    job = manual.from_text(
        company=args.company, title=args.title, location=args.location,
        url=args.url, description=args.description or "", salary_text=args.salary or "",
    )
    criteria = config.load_criteria()
    result = filter_jobs([job], criteria)[0]
    row_id, was_new = tracker.upsert_job(job, result.reasons)
    verdict = "MATCHES criteria" if result.matched else "does NOT match criteria (added anyway)"
    print(f"Added '{job.title}' @ {job.company} ({job.dedupe_key}) -- {verdict}")
    print("Reasons: " + "; ".join(result.reasons))


def cmd_list(args):
    rows = tracker.list_jobs(status=args.status)
    if not rows:
        print("No applications tracked yet. Run `fetch` or `add-manual` first.")
        return
    for row in rows:
        print(f"[{row['status']:14}] {row['dedupe_key']:24} {row['company']:20} {row['title']}")
        if args.verbose:
            print(f"    {row['location']} | {row['url']}")
            print(f"    match: {row['match_reasons']}")


def cmd_status(args):
    ok = tracker.update_status(args.dedupe_key, args.new_status, notes=args.notes)
    print("Updated." if ok else f"No application found with key {args.dedupe_key}")


def cmd_tailor(args):
    row = tracker.get_job(args.dedupe_key)
    if not row:
        print(f"No application found with key {args.dedupe_key}")
        return
    job = Job(
        source=row["source"], external_id=row["dedupe_key"].split(":", 1)[1],
        company=row["company"], title=row["title"], location=row["location"],
        url=row["url"], description=row["description"] or "",
    )
    resume = config.load_resume()
    result = tailor_mod.tailor_job(resume, job)
    if result["mode"] == "auto":
        tracker.update_status(args.dedupe_key, "tailoring")
        print(f"Tailored resume: {result['resume']}")
        print(f"Tailored cover letter: {result['cover_letter']}")
    else:
        print(result["next_step"])


def cmd_tailor_apply(args):
    row = tracker.get_job(args.dedupe_key)
    if not row:
        print(f"No application found with key {args.dedupe_key}")
        return
    job = Job(
        source=row["source"], external_id=row["dedupe_key"].split(":", 1)[1],
        company=row["company"], title=row["title"], location=row["location"],
        url=row["url"], description=row["description"] or "",
    )
    resume = config.load_resume()
    tailored = tailor_mod.load_response_file(args.response_file)
    resume_path, cover_letter_path = tailor_mod.apply_tailoring(resume, job, tailored)
    tracker.update_status(args.dedupe_key, "tailoring")
    print(f"Tailored resume: {resume_path}")
    print(f"Tailored cover letter: {cover_letter_path}")


def cmd_autofill(args):
    row = tracker.get_job(args.dedupe_key)
    if not row:
        print(f"No application found with key {args.dedupe_key}")
        return
    from jobbot.autofill.fill_form import fill_form
    fill_form(row["url"], resume_file=args.resume, cover_letter_file=args.cover_letter)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("fetch", help="Pull + filter postings from configured sources").set_defaults(func=cmd_fetch)

    p = sub.add_parser("add-manual", help="Add one job you found/pasted yourself")
    p.add_argument("--company", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--location", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--description", default="")
    p.add_argument("--salary", default="")
    p.set_defaults(func=cmd_add_manual)

    p = sub.add_parser("list", help="List tracked applications")
    p.add_argument("--status", choices=VALID_STATUS_ARGS)
    p.add_argument("--verbose", "-v", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("status", help="Update an application's status")
    p.add_argument("dedupe_key")
    p.add_argument("new_status", choices=VALID_STATUS_ARGS)
    p.add_argument("--notes")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("tailor", help="Generate a tailored resume/cover letter draft")
    p.add_argument("dedupe_key")
    p.set_defaults(func=cmd_tailor)

    p = sub.add_parser("tailor-apply", help="Apply a manually-obtained tailoring JSON response")
    p.add_argument("dedupe_key")
    p.add_argument("response_file")
    p.set_defaults(func=cmd_tailor_apply)

    p = sub.add_parser("autofill", help="Open the application form and autofill known fields (never submits)")
    p.add_argument("dedupe_key")
    p.add_argument("--resume", help="Path to tailored resume file to upload")
    p.add_argument("--cover-letter", help="Path to tailored cover letter file to upload")
    p.set_defaults(func=cmd_autofill)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

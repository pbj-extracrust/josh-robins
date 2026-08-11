"""Fills in a job application form from your profile data, then STOPS.

This script never clicks Submit/Apply. It opens a real (headed) browser
window, fills in whatever fields it can confidently match, prints a report
of what it filled vs. what it couldn't find, and leaves the browser open so
you can review everything -- proofread the tailored resume upload, answer
any custom screening questions by hand, and click submit yourself.

Tested against the common Greenhouse/Lever-style form layouts (standard
<label>-associated inputs). Every ATS is a little different, so always
check the result before submitting -- this is a time-saver, not a
substitute for reviewing your own application.

Usage:
    python -m jobbot.autofill.fill_form <application_url> [--resume PATH] [--cover-letter PATH]
"""

import argparse
import re
import sys

import yaml

from jobbot.config import ROOT, load_resume

PROFILE_PATH = ROOT / "config" / "applicant_profile.yaml"

# (profile_key, [label regex patterns to try, most specific first])
TEXT_FIELD_MAP = [
    ("first_name", [r"first name"]),
    ("last_name", [r"last name"]),
    ("full_name", [r"^name$", r"full name"]),
    ("email", [r"email"]),
    ("phone", [r"phone"]),
    ("location", [r"location", r"current location", r"city"]),
    ("linkedin_url", [r"linkedin"]),
    ("portfolio_url", [r"portfolio"]),
    ("website_url", [r"website", r"personal website"]),
]

FILE_FIELD_MAP = [
    ("resume", [r"resume", r"résumé", r"cv"]),
    ("cover_letter", [r"cover letter"]),
]


def load_profile() -> dict:
    with open(PROFILE_PATH) as f:
        return yaml.safe_load(f) or {}


def build_field_values(profile: dict, resume: dict) -> dict:
    first, last = "", ""
    name_parts = resume.get("name", "").split(" ", 1)
    if name_parts:
        first = profile.get("first_name") or name_parts[0]
        last = profile.get("last_name") or (name_parts[1] if len(name_parts) > 1 else "")
    return {
        "first_name": first,
        "last_name": last,
        "full_name": resume.get("name", ""),
        "email": profile.get("email") or resume.get("email", ""),
        "phone": profile.get("phone") or resume.get("phone", ""),
        "location": profile.get("location") or resume.get("location", ""),
        "linkedin_url": profile.get("linkedin_url") or "",
        "portfolio_url": profile.get("portfolio_url") or "",
        "website_url": profile.get("website_url") or "",
    }


def fill_form(url: str, resume_file: str | None = None, cover_letter_file: str | None = None) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright isn't installed. Run: pip install playwright && playwright install chromium")
        sys.exit(1)

    profile = load_profile()
    resume = load_resume()
    values = build_field_values(profile, resume)

    file_values = {
        "resume": resume_file or profile.get("default_resume_file") or "",
        "cover_letter": cover_letter_file or profile.get("default_cover_letter_file") or "",
    }

    filled, skipped = [], []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded")

        for key, patterns in TEXT_FIELD_MAP:
            value = values.get(key)
            if not value:
                continue
            for pattern in patterns:
                try:
                    locator = page.get_by_label(re.compile(pattern, re.I))
                    if locator.count() > 0:
                        locator.first.fill(value)
                        filled.append(f"{key} -> matched label /{pattern}/")
                        break
                except Exception:
                    continue
            else:
                skipped.append(key)

        for key, patterns in FILE_FIELD_MAP:
            path = file_values.get(key)
            if not path:
                continue
            for pattern in patterns:
                try:
                    locator = page.get_by_label(re.compile(pattern, re.I))
                    if locator.count() > 0:
                        locator.first.set_input_files(path)
                        filled.append(f"{key} upload -> matched label /{pattern}/")
                        break
                except Exception:
                    continue
            else:
                skipped.append(f"{key} (file upload)")

        print("\n=== Autofill report ===")
        print(f"Filled ({len(filled)}):")
        for f in filled:
            print(f"  - {f}")
        print(f"Skipped / needs manual entry ({len(skipped)}):")
        for s in skipped:
            print(f"  - {s}")
        print(
            "\nBrowser left open for you to review, answer any screening "
            "questions, double-check the uploaded resume/cover letter, and "
            "submit yourself. This script will NOT click submit."
        )
        print("Press Enter here once you're done (or just close the browser window)...")
        try:
            input()
        except EOFError:
            pass
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="Application form URL")
    parser.add_argument("--resume", help="Path to tailored resume file to upload")
    parser.add_argument("--cover-letter", help="Path to tailored cover letter file to upload")
    args = parser.parse_args()
    fill_form(args.url, resume_file=args.resume, cover_letter_file=args.cover_letter)


if __name__ == "__main__":
    main()

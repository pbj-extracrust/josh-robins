# jobbot

A personal job-application assistant for Josh Robins: pulls postings from
ToS-friendly sources, filters them against your target criteria, tracks
applications end-to-end, drafts tailored resumes/cover letters, and can
autofill (never auto-submit) application forms.

## What this deliberately does NOT do

- **No LinkedIn/Indeed scraping.** Both prohibit automated access in their
  Terms of Service, and scraping while logged in risks your personal
  account getting suspended. Add postings from those sites with
  `add-manual` instead (paste in what you found).
- **No auto-submit.** `jobbot autofill` fills in form fields and then stops
  -- it never clicks Submit/Apply. You review the tailored resume, answer
  any screening questions, and submit yourself.
- **No fabricated resume content.** The tailoring prompt explicitly
  instructs the model to only reorder/reword bullets and competencies that
  are already in `data/resume.json` -- never invent experience, dates, or
  numbers.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# optional, for automatic tailoring:
pip install anthropic
export ANTHROPIC_API_KEY=sk-...

# optional, for autofill:
pip install playwright
playwright install chromium
```

> This project makes outbound HTTP calls to job-board APIs. Run it
> somewhere with normal internet access (your own machine) -- it won't
> work in a network-restricted sandbox.

## Configure

- `config/criteria.yaml` -- target titles, locations, salary floor,
  seniority limits, hard exclusions (e.g. commission-only). Edit any time.
- `config/companies.yaml` -- which companies to poll on Greenhouse/Lever/
  Ashby (add their board token/slug -- instructions in the file), plus
  free-text search terms for Remotive (works out of the box, no per-company
  setup).
- `config/applicant_profile.yaml` -- contact fields used by autofill that
  aren't already in your resume (LinkedIn URL, work-authorization answers,
  etc). Fill in before using `autofill`.
- `data/resume.json` -- source of truth for your resume content. Keep this
  accurate; everything else (tailored resumes, cover letters) is generated
  from it.

## Usage

```bash
# Pull + filter postings from your configured sources into the tracker
python -m jobbot.cli fetch

# Add one you found yourself on LinkedIn/Indeed/wherever (paste, no scraping)
python -m jobbot.cli add-manual \
  --company "Acme Corp" --title "Sales Development Representative" \
  --location "Remote" --url "https://..." \
  --description "$(pbpaste)"

# See what's tracked
python -m jobbot.cli list
python -m jobbot.cli list --status new --verbose

# Move something through the pipeline
python -m jobbot.cli status <dedupe_key> ready_to_apply --notes "great fit"

# Generate a tailored resume + cover letter for one posting
python -m jobbot.cli tailor <dedupe_key>
# -> if ANTHROPIC_API_KEY is set, writes .docx files directly to output/
# -> otherwise, writes a prompt to output/prompts/ for you to paste into
#    Claude (or any LLM) by hand; save the JSON reply, then:
python -m jobbot.cli tailor-apply <dedupe_key> path/to/response.json

# Open the application form and autofill known fields (stops before submit)
python -m jobbot.cli autofill <dedupe_key> \
  --resume output/resumes/acme-corp_....docx \
  --cover-letter output/cover_letters/acme-corp_....docx
```

Valid statuses: `new`, `tailoring`, `ready_to_apply`, `applied`,
`interviewing`, `offer`, `rejected`, `withdrawn`.

## Project layout

```
config/               criteria, companies to poll, applicant profile
data/resume.json       source-of-truth resume content
data/applications.db   sqlite tracker (gitignored, local only)
jobbot/
  sources/             greenhouse.py, lever.py, ashby.py, remotive.py, manual.py
  filters.py           criteria matching/scoring
  tracker.py           sqlite CRUD
  tailor.py            tailored resume/cover-letter generation
  resume_render.py     resume.json (+ tailoring) -> .docx
  autofill/fill_form.py  Playwright form-filler (never submits)
  cli.py               command-line entry point
output/                generated prompts, resumes, cover letters (gitignored)
```

## Adding more sources

Greenhouse/Lever/Ashby are per-company public APIs -- add a company's
board token/slug to `config/companies.yaml` to pull its listings (see
that file for how to find the token from a careers page URL). Remotive
covers remote roles broadly via free-text search and needs no per-company
setup.

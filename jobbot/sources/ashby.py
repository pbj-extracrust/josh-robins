"""Fetches postings from a company's public Ashby job board API.

No auth required. Find a company's board name from its careers URL, e.g.
https://jobs.ashbyhq.com/{board_name}. Add names to config/companies.yaml
under `ashby:`.

Docs: https://developers.ashbyhq.com/reference/jobpostingapi
"""

import requests

from jobbot.models import Job
from jobbot.sources._util import strip_html

BASE_URL = "https://api.ashbyhq.com/posting-api/job-board/{board}"


def fetch(board_name: str, timeout: int = 15) -> list[Job]:
    resp = requests.get(
        BASE_URL.format(board=board_name),
        params={"includeCompensation": "true"},
        timeout=timeout,
    )
    resp.raise_for_status()
    postings = resp.json().get("jobs", [])

    jobs = []
    for p in postings:
        location = p.get("location", "") or ("Remote" if p.get("isRemote") else "")
        salary_text = p.get("compensationTierSummary", "") or ""
        jobs.append(Job(
            source="ashby",
            external_id=p.get("id", ""),
            company=board_name,
            title=p.get("title", ""),
            location=location,
            url=p.get("jobUrl") or p.get("applyUrl", ""),
            description=strip_html(p.get("descriptionHtml") or p.get("descriptionPlain", "")),
            salary_text=salary_text,
            posted_at=p.get("publishedAt", ""),
        ))
    return jobs

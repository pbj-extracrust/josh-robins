"""Fetches remote postings from Remotive's public, free, keyed-by-search API.

No auth required. Good general-purpose source since it isn't tied to one
company. Docs: https://remotive.com/api/remote-jobs (public endpoint).
"""

import requests

from jobbot.models import Job
from jobbot.sources._util import strip_html

BASE_URL = "https://remotive.com/api/remote-jobs"


def fetch(search: str, limit: int = 50, timeout: int = 15) -> list[Job]:
    resp = requests.get(BASE_URL, params={"search": search, "limit": limit}, timeout=timeout)
    resp.raise_for_status()
    postings = resp.json().get("jobs", [])

    jobs = []
    for p in postings:
        jobs.append(Job(
            source="remotive",
            external_id=str(p.get("id", "")),
            company=p.get("company_name", ""),
            title=p.get("title", ""),
            location=p.get("candidate_required_location", "Remote"),
            url=p.get("url", ""),
            description=strip_html(p.get("description", "")),
            salary_text=p.get("salary", "") or "",
            posted_at=p.get("publication_date", ""),
        ))
    return jobs


def fetch_many(searches: list[str], limit_per_search: int = 50, timeout: int = 15) -> list[Job]:
    """Runs several searches (e.g. one per target title) and de-dupes results."""
    seen: dict[str, Job] = {}
    for term in searches:
        for job in fetch(term, limit=limit_per_search, timeout=timeout):
            seen[job.dedupe_key] = job
    return list(seen.values())

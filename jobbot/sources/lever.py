"""Fetches postings from a company's public Lever job board API.

No auth required. Find a company's site slug from its careers URL, e.g.
https://jobs.lever.co/{site}. Add slugs to config/companies.yaml under
`lever:`.

Docs: https://github.com/lever/postings-api
"""

import requests

from jobbot.models import Job
from jobbot.sources._util import strip_html

BASE_URL = "https://api.lever.co/v0/postings/{site}"


def fetch(site: str, timeout: int = 15) -> list[Job]:
    resp = requests.get(
        BASE_URL.format(site=site),
        params={"mode": "json"},
        timeout=timeout,
    )
    resp.raise_for_status()
    postings = resp.json()

    jobs = []
    for p in postings:
        categories = p.get("categories", {}) or {}
        location = categories.get("location", "") or ""
        description = "\n".join(filter(None, [
            strip_html(p.get("descriptionPlain") or p.get("description", "")),
            strip_html(p.get("additionalPlain") or ""),
        ]))
        jobs.append(Job(
            source="lever",
            external_id=p.get("id", ""),
            company=site,
            title=p.get("text", ""),
            location=location,
            url=p.get("hostedUrl", ""),
            description=description,
            posted_at=str(p.get("createdAt", "")),
        ))
    return jobs

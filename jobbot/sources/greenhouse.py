"""Fetches postings from a company's public Greenhouse job board API.

No auth required. Find a company's board token from its careers URL, e.g.
https://job-boards.greenhouse.io/{board_token} or
https://boards.greenhouse.io/{board_token}. Add tokens to
config/companies.yaml under `greenhouse:`.

Docs: https://developers.greenhouse.io/job-board.html
"""

import requests

from jobbot.models import Job
from jobbot.sources._util import strip_html

BASE_URL = "https://boards-api.greenhouse.io/v1/boards/{token}/jobs"


def fetch(board_token: str, timeout: int = 15) -> list[Job]:
    resp = requests.get(
        BASE_URL.format(token=board_token),
        params={"content": "true"},
        timeout=timeout,
    )
    resp.raise_for_status()
    postings = resp.json().get("jobs", [])

    jobs = []
    for p in postings:
        jobs.append(Job(
            source="greenhouse",
            external_id=str(p["id"]),
            company=board_token,
            title=p.get("title", ""),
            location=(p.get("location") or {}).get("name", ""),
            url=p.get("absolute_url", ""),
            description=strip_html(p.get("content", "")),
            posted_at=p.get("updated_at", ""),
        ))
    return jobs

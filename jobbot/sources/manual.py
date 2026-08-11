"""Turns a manually-pasted job posting (you found it on LinkedIn, Indeed,
a company site, wherever) into a normalized Job -- no scraping involved,
you're just typing in what you already found in your browser.
"""

import hashlib

from jobbot.models import Job


def from_text(company: str, title: str, location: str, url: str, description: str = "",
              salary_text: str = "") -> Job:
    key_source = url or f"{company}|{title}|{location}"
    external_id = hashlib.sha1(key_source.encode("utf-8")).hexdigest()[:16]
    return Job(
        source="manual",
        external_id=external_id,
        company=company,
        title=title,
        location=location,
        url=url,
        description=description,
        salary_text=salary_text,
    )

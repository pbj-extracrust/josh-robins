"""Scores a Job against config/criteria.yaml and decides keep/drop."""

import re

from jobbot.models import FilterResult, Job

_YEARS_RE = re.compile(r"(\d+)\+?\s*(?:years|yrs)", re.IGNORECASE)
_SALARY_RE = re.compile(r"\$?\s*(\d{2,3}),?(\d{3})")


def _extract_max_years(text: str) -> int | None:
    years = [int(m.group(1)) for m in _YEARS_RE.finditer(text)]
    return max(years) if years else None


def _extract_salary_figures(text: str) -> list[int]:
    figures = []
    for m in _SALARY_RE.finditer(text):
        figures.append(int(m.group(1) + m.group(2)))
    return figures


def evaluate(job: Job, criteria: dict) -> FilterResult:
    reasons: list[str] = []
    haystack = f"{job.title}\n{job.description}".lower()

    # Hard exclusions first -- cheapest to check, and disqualifying.
    for kw in criteria.get("exclusions", {}).get("keywords", []):
        if kw.lower() in haystack:
            return FilterResult(job=job, matched=False, reasons=[f"excluded keyword: {kw}"])

    seniority = criteria.get("seniority", {})
    for kw in seniority.get("exclude_title_keywords", []):
        if kw.lower() in job.title.lower():
            return FilterResult(job=job, matched=False, reasons=[f"seniority keyword in title: {kw.strip()}"])

    max_years = seniority.get("max_years_experience_required")
    if max_years is not None:
        found_years = _extract_max_years(job.description)
        if found_years is not None and found_years >= max_years:
            return FilterResult(
                job=job, matched=False,
                reasons=[f"requires {found_years}+ years (limit {max_years})"],
            )

    # Title match.
    titles = criteria.get("titles", [])
    title_hit = next((t for t in titles if t.lower() in job.title.lower()), None)
    if not title_hit:
        return FilterResult(job=job, matched=False, reasons=["no title keyword match"])
    reasons.append(f"title match: {title_hit}")

    # Location: never hard-drops when relocation_ok is set, but we record why.
    loc_cfg = criteria.get("locations", {})
    location_lower = job.location.lower()
    is_remote = "remote" in location_lower
    region_hit = next((r for r in loc_cfg.get("regions", []) if r.lower() in location_lower), None)

    if loc_cfg.get("remote_us") and is_remote:
        reasons.append("location: remote match")
    elif region_hit:
        reasons.append(f"location: region match ({region_hit})")
    elif loc_cfg.get("relocation_ok"):
        reasons.append("location: outside target regions, relocation flagged OK")
    else:
        return FilterResult(job=job, matched=False, reasons=["location outside criteria"])

    # Salary: informational only, never a hard drop, since most postings omit it.
    salary_known = False
    min_salary = criteria.get("compensation", {}).get("min_salary")
    salary_text = job.salary_text or job.description
    figures = _extract_salary_figures(salary_text) if min_salary else []
    if figures:
        salary_known = True
        if max(figures) < min_salary:
            reasons.append(f"salary below floor (${max(figures):,} < ${min_salary:,})")
        else:
            reasons.append(f"salary meets floor (up to ${max(figures):,})")

    return FilterResult(job=job, matched=True, reasons=reasons, salary_known=salary_known)


def filter_jobs(jobs: list[Job], criteria: dict) -> list[FilterResult]:
    return [evaluate(j, criteria) for j in jobs]

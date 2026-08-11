"""Shared data shapes used across sources, filters, and the tracker."""

from dataclasses import dataclass, field


@dataclass
class Job:
    """A normalized job posting, regardless of which source it came from."""

    source: str            # "greenhouse" | "lever" | "ashby" | "remotive" | "manual"
    external_id: str       # id/slug from the source, used for de-duplication
    company: str
    title: str
    location: str
    url: str
    description: str = ""
    salary_text: str = ""
    posted_at: str = ""

    @property
    def dedupe_key(self) -> str:
        return f"{self.source}:{self.external_id}"


@dataclass
class FilterResult:
    job: Job
    matched: bool
    reasons: list = field(default_factory=list)   # why it matched or was dropped
    salary_known: bool = False

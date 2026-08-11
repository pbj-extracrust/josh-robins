"""Builds a tailored resume + cover letter draft for a specific job.

Two ways to get the tailored content:
  1. Automatic: if ANTHROPIC_API_KEY is set (and the `anthropic` package is
     installed), calls the Claude API directly.
  2. Manual: writes a prompt file to output/prompts/. Paste it into Claude
     (or any LLM), save the JSON reply, then run
     `jobbot tailor --apply-response <file> <dedupe_key>` to render the docx.

Either way, the model is instructed to only reorder/reword what's already
in resume.json -- never invent experience, skills, or numbers that aren't
there.
"""

import json
import os
import re
from pathlib import Path

from jobbot.config import ROOT
from jobbot.models import Job
from jobbot.resume_render import render_cover_letter_docx, render_resume_docx

PROMPT_DIR = ROOT / "output" / "prompts"
RESUME_OUT_DIR = ROOT / "output" / "resumes"
COVER_LETTER_OUT_DIR = ROOT / "output" / "cover_letters"

_SYSTEM_INSTRUCTIONS = """\
You are helping tailor a real resume to a specific job posting. Ground rules:
- Do NOT invent experience, employers, titles, dates, skills, or numbers
  that are not already present in the provided resume JSON.
- You MAY reorder, reword, condense, or re-emphasize existing bullets and
  competencies to better match the job description's language and priorities.
- Keep every claim truthful and verifiable against the original resume.
- The cover letter must be grounded only in the resume's real experience.
- Reply with ONLY a single JSON object, no markdown fences, matching this
  shape:
{
  "summary": "2-3 sentence professional summary tailored to this role",
  "core_competencies": ["subset/reordering of the original competencies list"],
  "experience_bullets": {
    "0": ["reworded bullet 1", "reworded bullet 2", "..."],
    "1": ["..."]
  },
  "cover_letter": "Full cover letter text, paragraphs separated by blank lines"
}
The keys in experience_bullets are the 0-based indices into the resume's
"experience" array, in the same order as given.
"""


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def build_prompt(resume: dict, job: Job) -> str:
    return (
        f"{_SYSTEM_INSTRUCTIONS}\n\n"
        f"RESUME JSON:\n{json.dumps(resume, indent=2)}\n\n"
        f"JOB POSTING:\n"
        f"Company: {job.company}\n"
        f"Title: {job.title}\n"
        f"Location: {job.location}\n"
        f"Description:\n{job.description}\n"
    )


def save_prompt_file(resume: dict, job: Job) -> Path:
    PROMPT_DIR.mkdir(parents=True, exist_ok=True)
    path = PROMPT_DIR / f"{_slug(job.company)}_{_slug(job.title)}.md"
    path.write_text(build_prompt(resume, job))
    return path


def generate_with_anthropic(resume: dict, job: Job, model: str = "claude-sonnet-5") -> dict | None:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    try:
        import anthropic
    except ImportError:
        return None

    client = anthropic.Anthropic(api_key=api_key)
    prompt = build_prompt(resume, job)
    response = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    return json.loads(text)


def apply_tailoring(resume: dict, job: Job, tailored: dict) -> tuple[Path, Path]:
    bullets_override = {
        int(k): v for k, v in tailored.get("experience_bullets", {}).items()
    }
    resume_path = RESUME_OUT_DIR / f"{_slug(job.company)}_{_slug(job.title)}_resume.docx"
    cover_letter_path = COVER_LETTER_OUT_DIR / f"{_slug(job.company)}_{_slug(job.title)}_cover_letter.docx"

    render_resume_docx(
        resume, resume_path,
        summary_override=tailored.get("summary"),
        competencies_override=tailored.get("core_competencies"),
        bullets_override=bullets_override,
    )
    render_cover_letter_docx(tailored.get("cover_letter", ""), resume, cover_letter_path)
    return resume_path, cover_letter_path


def tailor_job(resume: dict, job: Job) -> dict:
    """Top-level entry point: tries the API, falls back to a prompt file.
    Returns a status dict describing what happened."""
    tailored = generate_with_anthropic(resume, job)
    if tailored is not None:
        resume_path, cover_letter_path = apply_tailoring(resume, job, tailored)
        return {"mode": "auto", "resume": str(resume_path), "cover_letter": str(cover_letter_path)}

    prompt_path = save_prompt_file(resume, job)
    return {
        "mode": "manual",
        "prompt_file": str(prompt_path),
        "next_step": (
            "ANTHROPIC_API_KEY not set (or `anthropic` package missing). "
            f"Paste {prompt_path} into Claude, save the JSON reply to a file, then run: "
            f"python -m jobbot.cli tailor-apply <dedupe_key> <response_file.json>"
        ),
    }


def load_response_file(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)

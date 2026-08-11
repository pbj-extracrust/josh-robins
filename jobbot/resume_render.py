"""Renders resume.json (optionally overlaid with tailored content from
tailor.py) into a .docx file."""

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

ACCENT = RGBColor(0x1F, 0x3B, 0x57)


def _heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    run = p.add_run(text.upper())
    run.bold = True
    run.font.size = Pt(12)
    run.font.color.rgb = ACCENT
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(2)


def _bullet(doc: Document, text: str) -> None:
    doc.add_paragraph(text, style="List Bullet")


def render_resume_docx(resume: dict, out_path: Path,
                        summary_override: str | None = None,
                        competencies_override: list[str] | None = None,
                        bullets_override: dict[int, list[str]] | None = None) -> Path:
    """bullets_override maps experience-list index -> replacement bullet list.
    Never adds experience entries that aren't in resume.json -- only
    reprioritizes/rewords what's already there."""
    doc = Document()

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title_p.add_run(resume["name"].upper())
    run.bold = True
    run.font.size = Pt(18)
    run.font.color.rgb = ACCENT

    contact_p = doc.add_paragraph()
    contact_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    contact_p.add_run(
        f"{resume['location']} • {resume['phone']} • {resume['email']}"
    ).font.size = Pt(10)

    _heading(doc, "Professional Summary")
    doc.add_paragraph(summary_override or resume["summary"])

    _heading(doc, "Core Competencies")
    doc.add_paragraph(" • ".join(competencies_override or resume["core_competencies"]))

    _heading(doc, "Professional Experience")
    for i, exp in enumerate(resume["experience"]):
        p = doc.add_paragraph()
        run = p.add_run(f"{exp['title']} — {exp['employer']}")
        run.bold = True
        end = exp["end"] or "Present"
        p.add_run(f"\t{exp['start']} – {end}").italic = True
        loc_p = doc.add_paragraph(exp["location"])
        loc_p.runs[0].italic = True
        for b in (bullets_override or {}).get(i, exp["bullets"]):
            _bullet(doc, b)

    _heading(doc, "Education")
    for edu in resume["education"]:
        p = doc.add_paragraph()
        run = p.add_run(f"{edu['degree']} — {edu['school']}")
        run.bold = True
        end = edu["end"] or "Present"
        p.add_run(f"\t{edu['start']} – {end}")
        doc.add_paragraph(f"{edu['location']} • {edu.get('notes', '')}".strip(" •"))

    if resume.get("community_leadership"):
        _heading(doc, "Community & Leadership")
        for item in resume["community_leadership"]:
            p = doc.add_paragraph()
            run = p.add_run(f"{item['role']} — {item['org']}")
            run.bold = True
            for b in item["bullets"]:
                _bullet(doc, b)

    if resume.get("certifications"):
        _heading(doc, "Certifications")
        doc.add_paragraph(", ".join(resume["certifications"]))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path


def render_cover_letter_docx(cover_letter_text: str, resume: dict, out_path: Path) -> Path:
    doc = Document()
    header = doc.add_paragraph()
    run = header.add_run(resume["name"])
    run.bold = True
    run.font.size = Pt(14)
    doc.add_paragraph(f"{resume['location']} • {resume['phone']} • {resume['email']}")
    doc.add_paragraph()
    for para in cover_letter_text.split("\n\n"):
        doc.add_paragraph(para.strip())
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path

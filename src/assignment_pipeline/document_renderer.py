from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from assignment_pipeline.models import DocumentSpec
from assignment_pipeline.models_answers import GeneratedAnswerBatch


class DocumentRenderError(RuntimeError):
    """Raised when a document cannot be rendered from the supplied data."""


def render_docx(
    spec: DocumentSpec,
    answers: GeneratedAnswerBatch,
    output_path: Path,
) -> Path:
    """Render a DOCX using stable question IDs, not answer list position."""
    answer_map = answers.by_question_id()
    expected_ids = {question.id for question in spec.questions}
    unknown_ids = set(answer_map) - expected_ids
    if unknown_ids:
        raise DocumentRenderError(f"Answers contain unknown question IDs: {sorted(unknown_ids)}")

    document = Document()
    section = document.sections[0]
    formatting = spec.formatting
    section.page_width = Inches(8.27) if (formatting.page_size or "A4").upper() == "A4" else section.page_width
    section.page_height = Inches(11.69) if (formatting.page_size or "A4").upper() == "A4" else section.page_height
    section.top_margin = Inches(formatting.margin_top_inches or 1.0)
    section.bottom_margin = Inches(formatting.margin_bottom_inches or 1.0)
    section.left_margin = Inches(formatting.margin_left_inches or 1.0)
    section.right_margin = Inches(formatting.margin_right_inches or 1.0)

    font_name = formatting.font_family or "Times New Roman"
    font_size = formatting.font_size_pt or 12.0
    normal = document.styles["Normal"]
    normal.font.name = font_name
    normal.font.size = Pt(font_size)

    if spec.title:
        title = document.add_heading(spec.title, level=0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.page_break_before = False
        title.paragraph_format.keep_with_next = True

    questions_by_id = {question.id: question for question in spec.questions}
    rendered: set[str] = set()
    sections = spec.sections or []

    for index, item in enumerate(sections):
        heading = document.add_heading(item.title, level=1)
        # Explicitly prevent a break before the first section; later sections start on new pages.
        heading.paragraph_format.page_break_before = index > 0
        heading.paragraph_format.keep_with_next = True

        for question_id in item.question_ids:
            question = questions_by_id[question_id]
            _add_question(
                document,
                question,
                answer_map.get(question_id),
                font_name,
                font_size,
            )
            rendered.add(question_id)

    for question in spec.questions:
        if question.id not in rendered:
            _add_question(document, question, answer_map.get(question.id), font_name, font_size)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)
    return output_path


def _add_question(document: Document, question, answer, font_name: str, font_size: float) -> None:
    heading = document.add_paragraph()
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(f"Question {question.number}: {question.text}")
    run.bold = True
    run.font.name = font_name
    run.font.size = Pt(font_size)

    paragraph = document.add_paragraph("[Answer pending]" if answer is None else answer.answer_text)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for run in paragraph.runs:
        run.font.name = font_name
        run.font.size = Pt(font_size)

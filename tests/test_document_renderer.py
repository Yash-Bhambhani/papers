from pathlib import Path

from docx import Document

from assignment_pipeline.document_renderer import render_docx
from assignment_pipeline.models import DocumentSpec, Question, Section
from assignment_pipeline.models_answers import GeneratedAnswer, GeneratedAnswerBatch


def test_renderer_uses_question_ids_and_writes_docx(tmp_path: Path) -> None:
    spec = DocumentSpec(
        title="Sample Assignment",
        sections=[Section(id="S1", title="Set 1", question_ids=["Q2", "Q1"])],
        questions=[
            Question(id="Q1", number="1", text="First question?"),
            Question(id="Q2", number="2", text="Second question?"),
        ],
    )
    answers = GeneratedAnswerBatch(answers=[
        GeneratedAnswer(question_id="Q1", answer_text="Answer one."),
        GeneratedAnswer(question_id="Q2", answer_text="Answer two."),
    ])
    target = render_docx(spec, answers, tmp_path / "result.docx")
    assert target.exists()
    paragraphs = [p.text for p in Document(target).paragraphs]
    assert paragraphs.index("Answer two.") < paragraphs.index("Answer one.")
    assert "Sample Assignment" in paragraphs


def test_renderer_inserts_pending_placeholder_for_missing_answer(tmp_path: Path) -> None:
    spec = DocumentSpec(questions=[Question(id="Q1", number="1", text="Question?")])
    target = render_docx(spec, GeneratedAnswerBatch(answers=[]), tmp_path / "pending.docx")
    paragraphs = [p.text for p in Document(target).paragraphs]
    assert "[Answer pending]" in paragraphs

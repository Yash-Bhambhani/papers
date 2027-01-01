import pytest
from pydantic import ValidationError

from assignment_pipeline.models import DocumentSpec, Question


def test_question_word_range_must_be_valid() -> None:
    with pytest.raises(ValidationError):
        Question(
            id="Q1",
            number="1",
            text="Example?",
            minimum_words=500,
            maximum_words=300,
        )


def test_document_spec_rejects_duplicate_question_ids() -> None:
    with pytest.raises(ValidationError):
        DocumentSpec(
            questions=[
                {"id": "Q1", "number": "1", "text": "First?"},
                {"id": "Q1", "number": "2", "text": "Second?"},
            ]
        )


def test_missing_formatting_is_left_unspecified() -> None:
    spec = DocumentSpec()
    assert spec.formatting.font_family is None
    assert spec.formatting.font_size_pt is None
    assert spec.questions == []

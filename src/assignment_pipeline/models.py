from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Evidence(StrictModel):
    """Traceable evidence from the uploaded PDF."""

    page_number: int | None = Field(
        default=None,
        description="1-based PDF page number. Null only when the page cannot be determined.",
    )
    quote: str | None = Field(
        default=None,
        description="Short exact source quotation supporting this extracted item.",
    )
    confidence: Literal["high", "medium", "low"] = "medium"


class Instruction(StrictModel):
    id: str = Field(description="Stable ID such as INST-001.")
    text: str = Field(description="Instruction transcribed faithfully from the PDF.")
    category: Literal[
        "answering",
        "question_selection",
        "word_limit",
        "formatting",
        "submission",
        "other",
    ] = "other"
    applies_to_section_ids: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class QuestionPart(StrictModel):
    id: str = Field(description="Stable ID such as Q1-A.")
    label: str = Field(description="Subquestion label, for example (a) or (ii).")
    text: str = Field(description="Exact subquestion text.")
    marks: float | None = None
    evidence: list[Evidence] = Field(default_factory=list)


class Question(StrictModel):
    id: str = Field(description="Stable internal ID such as Q1 or Q2-B.")
    number: str = Field(description="Displayed question number exactly as shown in the PDF.")
    text: str = Field(description="Question text, preserving wording and meaningful punctuation.")
    section_id: str | None = None
    marks: float | None = None
    minimum_words: int | None = None
    maximum_words: int | None = None
    required: bool | None = Field(
        default=None,
        description="True/false only when the PDF makes this explicit; otherwise null.",
    )
    sub_questions: list[QuestionPart] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_word_range(self) -> "Question":
        if (
            self.minimum_words is not None
            and self.maximum_words is not None
            and self.minimum_words > self.maximum_words
        ):
            raise ValueError("minimum_words cannot exceed maximum_words")
        return self


class Section(StrictModel):
    id: str = Field(description="Stable internal ID such as SECTION-A.")
    title: str
    instructions: list[str] = Field(default_factory=list)
    selection_rule: str | None = Field(
        default=None,
        description="Exact or faithful description, e.g. 'Answer any three questions'.",
    )
    question_ids: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)


class DocumentFormatting(StrictModel):
    """Only values explicitly stated or clearly shown in the source; absent = null."""

    page_size: str | None = None
    font_family: str | None = None
    font_size_pt: float | None = None
    line_spacing: float | None = None
    alignment: Literal["left", "center", "right", "justified"] | None = None
    margin_top_inches: float | None = None
    margin_bottom_inches: float | None = None
    margin_left_inches: float | None = None
    margin_right_inches: float | None = None
    page_numbering: bool | None = None
    bold_question_headings: bool | None = None
    evidence: list[Evidence] = Field(default_factory=list)


class DocumentSpec(StrictModel):
    """Canonical structured representation of the assignment PDF."""

    title: str | None = None
    document_type: str | None = None
    global_instructions: list[Instruction] = Field(default_factory=list)
    formatting: DocumentFormatting = Field(default_factory=DocumentFormatting)
    sections: list[Section] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)
    extraction_warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> "DocumentSpec":
        question_ids = [question.id for question in self.questions]
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("Question IDs must be unique")

        section_ids = {section.id for section in self.sections}
        for question in self.questions:
            if question.section_id and question.section_id not in section_ids:
                raise ValueError(
                    f"Question {question.id} refers to unknown section {question.section_id}"
                )

        known_question_ids = set(question_ids)
        for section in self.sections:
            unknown = set(section.question_ids) - known_question_ids
            if unknown:
                raise ValueError(
                    f"Section {section.id} contains unknown question IDs: {sorted(unknown)}"
                )
        return self

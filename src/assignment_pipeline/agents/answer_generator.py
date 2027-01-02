from __future__ import annotations

from typing import Protocol

from assignment_pipeline.instruction_policy import answer_instructions
from assignment_pipeline.models import DocumentSpec, Question
from assignment_pipeline.models_answers import GeneratedAnswerBatch
from assignment_pipeline.providers.gemini_answers import GeminiAnswerProvider
from assignment_pipeline.config import Settings


class AnswerProvider(Protocol):
    def generate_answers(self, prompt: str) -> GeneratedAnswerBatch: ...


class AnswerGenerationError(RuntimeError):
    """Raised when answer generation returns incomplete or invalid content."""


def build_answer_prompt(spec: DocumentSpec, questions: list[Question]) -> str:
    instruction_lines = [f"- {item.text}" for item in answer_instructions(spec)]
    question_lines: list[str] = []
    for question in questions:
        question_lines.append(
            f"ID: {question.id}\nNumber: {question.number}\nQuestion: {question.text}"
        )
        if question.marks is not None:
            question_lines.append(f"Marks: {question.marks:g}")
        if question.minimum_words is not None or question.maximum_words is not None:
            question_lines.append(
                f"Word range: {question.minimum_words or 'not specified'}–"
                f"{question.maximum_words or 'not specified'}"
            )
        for part in question.sub_questions:
            question_lines.append(f"Subquestion {part.label}: {part.text}")

    
    expected_ids = [question.id for question in questions]

    return (
        "You are an expert academic assignment-answering assistant.\n\n"
        "Generate complete, accurate answers for EVERY question provided.\n"
        "You MUST answer every question. Do not skip any question.\n"
        "Do not return an empty answers array.\n"
        "Preserve the exact question_id for every answer.\n\n"
        f"REQUIRED QUESTION IDS: {expected_ids}\n\n"
        "OUTPUT FORMAT:\n"
        "{\n"
        '  "answers": [\n'
        '    {"question_id": "Q1", "answer_text": "Answer here"}\n'
        "  ]\n"
        "}\n\n"
        "APPLICABLE ANSWERING INSTRUCTIONS:\n"
        + "\n".join(instruction_lines)
        + "\n\nQUESTIONS:\n"
        + "\n\n".join(question_lines)
    )



class AnswerGenerationAgent:
    def __init__(self, settings: Settings, provider: AnswerProvider | None = None) -> None:
        self._provider = provider or GeminiAnswerProvider(settings)

    def run(self, spec: DocumentSpec, question_ids: list[str] | None = None) -> GeneratedAnswerBatch:
        questions = [q for q in spec.questions if question_ids is None or q.id in question_ids]
        if question_ids is not None:
            missing = set(question_ids) - {q.id for q in questions}
            if missing:
                raise AnswerGenerationError(f"Unknown question IDs: {sorted(missing)}")
        if not questions:
            raise AnswerGenerationError("No questions were selected for answer generation.")

        batch = self._provider.generate_answers(build_answer_prompt(spec, questions))
        expected = [question.id for question in questions]
        actual = [answer.question_id for answer in batch.answers]
        if len(actual) != len(set(actual)):
            raise AnswerGenerationError("Provider returned duplicate question IDs.")
        if set(actual) != set(expected):
            raise AnswerGenerationError(
                f"Provider answer IDs mismatch. Expected {expected}; received {actual}."
            )
        return batch

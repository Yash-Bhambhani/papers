from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from assignment_pipeline.models import DocumentSpec, Instruction

InstructionUse = Literal[
    "answer_generation",
    "question_selection",
    "document_formatting",
    "ignore",
    "review",
]


@dataclass(frozen=True)
class ClassifiedInstruction:
    instruction: Instruction
    use: InstructionUse


def classify_instruction(instruction: Instruction) -> InstructionUse:
    """Map an extracted instruction to a pipeline stage without mutating the source."""
    if instruction.category == "submission":
        return "ignore"
    if instruction.category in {"answering", "word_limit"}:
        return "answer_generation"
    if instruction.category == "question_selection":
        return "question_selection"
    if instruction.category == "formatting":
        return "document_formatting"
    return "review"


def classify_instructions(spec: DocumentSpec) -> list[ClassifiedInstruction]:
    return [
        ClassifiedInstruction(instruction=item, use=classify_instruction(item))
        for item in spec.global_instructions
    ]


def answer_instructions(spec: DocumentSpec) -> list[Instruction]:
    """Return answer-generation rules; submission logistics are never forwarded."""
    return [
        item for item in spec.global_instructions
        if classify_instruction(item) == "answer_generation"
    ]


def formatting_instructions(spec: DocumentSpec) -> list[Instruction]:
    return [
        item for item in spec.global_instructions
        if classify_instruction(item) == "document_formatting"
    ]


def selection_instructions(spec: DocumentSpec) -> list[Instruction]:
    return [
        item for item in spec.global_instructions
        if classify_instruction(item) == "question_selection"
    ]

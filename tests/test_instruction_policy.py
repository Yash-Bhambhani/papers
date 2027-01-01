from assignment_pipeline.instruction_policy import (
    answer_instructions,
    classify_instruction,
    classify_instructions,
    formatting_instructions,
    selection_instructions,
)
from assignment_pipeline.models import DocumentSpec, Instruction


def instruction(identifier: str, category: str) -> Instruction:
    return Instruction(id=identifier, text=f"{category} rule", category=category)  # type: ignore[arg-type]


def test_submission_instructions_are_ignored_by_generation() -> None:
    item = instruction("INST-1", "submission")
    assert classify_instruction(item) == "ignore"
    spec = DocumentSpec(global_instructions=[item])
    assert answer_instructions(spec) == []
    assert formatting_instructions(spec) == []


def test_instructions_are_routed_to_the_correct_stage() -> None:
    spec = DocumentSpec(global_instructions=[
        instruction("INST-1", "answering"),
        instruction("INST-2", "word_limit"),
        instruction("INST-3", "question_selection"),
        instruction("INST-4", "formatting"),
        instruction("INST-5", "submission"),
        instruction("INST-6", "other"),
    ])
    classified = {item.instruction.id: item.use for item in classify_instructions(spec)}
    assert classified == {
        "INST-1": "answer_generation",
        "INST-2": "answer_generation",
        "INST-3": "question_selection",
        "INST-4": "document_formatting",
        "INST-5": "ignore",
        "INST-6": "review",
    }
    assert [item.id for item in answer_instructions(spec)] == ["INST-1", "INST-2"]
    assert [item.id for item in selection_instructions(spec)] == ["INST-3"]
    assert [item.id for item in formatting_instructions(spec)] == ["INST-4"]


def test_classification_does_not_mutate_document_spec() -> None:
    original = instruction("INST-1", "submission")
    spec = DocumentSpec(global_instructions=[original])
    classify_instructions(spec)
    assert spec.global_instructions == [original]

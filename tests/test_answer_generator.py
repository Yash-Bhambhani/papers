import pytest

from assignment_pipeline.agents.answer_generator import (
    AnswerGenerationAgent,
    AnswerGenerationError,
    build_answer_prompt,
)
from assignment_pipeline.models import DocumentSpec, Instruction, Question
from assignment_pipeline.models_answers import GeneratedAnswer, GeneratedAnswerBatch


class FakeProvider:
    def __init__(self, batch: GeneratedAnswerBatch) -> None:
        self.batch = batch
        self.prompt = ""

    def generate_answers(self, prompt: str) -> GeneratedAnswerBatch:
        self.prompt = prompt
        return self.batch


def sample_spec() -> DocumentSpec:
    return DocumentSpec(
        global_instructions=[
            Instruction(id="I1", text="Use 400–450 words.", category="word_limit"),
            Instruction(id="I2", text="Upload by Friday.", category="submission"),
        ],
        questions=[Question(id="Q1", number="1", text="Define entrepreneurship?", maximum_words=450)],
    )


def test_prompt_includes_answer_rules_but_not_submission_logistics() -> None:
    prompt = build_answer_prompt(sample_spec(), sample_spec().questions)
    assert "Use 400–450 words." in prompt
    assert "Upload by Friday." not in prompt
    assert "Q1" in prompt


def test_agent_returns_answers_keyed_by_question_id() -> None:
    provider = FakeProvider(GeneratedAnswerBatch(answers=[
        GeneratedAnswer(question_id="Q1", answer_text="Entrepreneurship is...")
    ]))
    result = AnswerGenerationAgent(None, provider).run(sample_spec())  # type: ignore[arg-type]
    assert result.by_question_id()["Q1"].answer_text == "Entrepreneurship is..."


def test_agent_rejects_missing_answers() -> None:
    provider = FakeProvider(GeneratedAnswerBatch(answers=[]))
    with pytest.raises(AnswerGenerationError, match="mismatch"):
        AnswerGenerationAgent(None, provider).run(sample_spec())  # type: ignore[arg-type]


def test_agent_rejects_unknown_question_ids() -> None:
    provider = FakeProvider(GeneratedAnswerBatch(answers=[]))
    with pytest.raises(AnswerGenerationError, match="Unknown question IDs"):
        AnswerGenerationAgent(None, provider).run(sample_spec(), ["Q404"])  # type: ignore[arg-type]

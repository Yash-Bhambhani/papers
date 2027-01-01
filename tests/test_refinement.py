from assignment_pipeline.config import Settings
from assignment_pipeline.models import Question
from assignment_pipeline.models_answers import GeneratedAnswer
from assignment_pipeline.refinement import RefinementClient


def test_refinement_falls_back_when_word_limit_is_violated(monkeypatch) -> None:
    settings = Settings(gemini_api_key="test", refinement_max_attempts=1)
    client = RefinementClient(settings)
    monkeypatch.setattr(client, "_request", lambda _text: "too short")
    original = GeneratedAnswer(question_id="Q1", answer_text="This is the original answer with enough words.")
    question = Question(
        id="Q1", number="1", text="Explain?", minimum_words=8, maximum_words=20
    )

    result = client.refine(original, question)

    assert result.answer.answer_text == original.answer_text
    assert result.refined is False
    assert "word limit" in (result.fallback_reason or "").lower()


def test_refinement_accepts_valid_rewrite(monkeypatch) -> None:
    settings = Settings(gemini_api_key="test", refinement_max_attempts=1)
    client = RefinementClient(settings)
    monkeypatch.setattr(client, "_request", lambda _text: "A clearer rewritten answer contains enough words.")
    original = GeneratedAnswer(question_id="Q1", answer_text="An original answer with enough words.")
    question = Question(
        id="Q1", number="1", text="Explain?", minimum_words=5, maximum_words=20
    )

    result = client.refine(original, question)

    assert result.answer.answer_text.startswith("A clearer")
    assert result.refined is True

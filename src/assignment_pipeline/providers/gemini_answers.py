from __future__ import annotations

from google import genai
from pydantic import ValidationError

from assignment_pipeline.config import Settings
from assignment_pipeline.models_answers import GeneratedAnswerBatch


class GeminiAnswerProvider:
    """Gemini structured-output adapter for answer generation."""

    def __init__(self, settings: Settings) -> None:
        self._model = settings.gemini_model
        self._client = genai.Client(api_key=settings.gemini_api_key.get_secret_value())

    def generate_answers(self, prompt: str) -> GeneratedAnswerBatch:
        try:
            interaction = self._client.interactions.create(
                model=self._model,
                input=prompt,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": GeneratedAnswerBatch.model_json_schema(),
                },
            )
        except Exception as exc:
            raise RuntimeError(
                f"Gemini answer-generation request failed ({type(exc).__name__})."
            ) from exc

        output_text = getattr(interaction, "output_text", None)
        print("\n========== GEMINI RAW ANSWER ==========")
        print(output_text)
        print("=======================================\n")
        if not output_text:
            raise RuntimeError("Gemini returned no answer content.")
        try:
            return GeneratedAnswerBatch.model_validate_json(output_text)
        except ValidationError as exc:
            raise RuntimeError("Gemini returned invalid answer JSON.") from exc

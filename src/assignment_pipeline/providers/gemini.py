from __future__ import annotations

import base64
from pathlib import Path

from google import genai
from pydantic import ValidationError

from assignment_pipeline.config import Settings
from assignment_pipeline.models import DocumentSpec


class GeminiExtractionError(RuntimeError):
    """Raised when Gemini cannot return a valid document specification."""


class GeminiProvider:
    """Gemini adapter for multimodal PDF understanding and structured extraction."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = genai.Client(
            api_key=settings.gemini_api_key.get_secret_value(),
        )

    def extract_document_spec(self, pdf_path: Path, prompt: str) -> DocumentSpec:
        pdf_bytes = pdf_path.read_bytes()
        encoded_pdf = base64.b64encode(pdf_bytes).decode("ascii")

        try:
            interaction = self._client.interactions.create(
                model=self._settings.gemini_model,
                input=[
                    {
                        "type": "document",
                        "data": encoded_pdf,
                        "mime_type": "application/pdf",
                    },
                    {"type": "text", "text": prompt},
                ],
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": DocumentSpec.model_json_schema(),
                },
            )
        except Exception as exc:  # Provider exceptions vary across SDK versions.
            raise GeminiExtractionError(
                f"Gemini request failed ({type(exc).__name__}). Check API access, quota and network."
            ) from exc

        output_text = getattr(interaction, "output_text", None)
        if not output_text:
            raise GeminiExtractionError("Gemini returned no structured text output.")

        try:
            return DocumentSpec.model_validate_json(output_text)
        except ValidationError as exc:
            raise GeminiExtractionError(
                "Gemini returned JSON that failed application-level validation. "
                f"Validation details: {exc}"
            ) from exc

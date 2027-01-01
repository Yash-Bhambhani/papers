from pathlib import Path

from assignment_pipeline.config import Settings
from assignment_pipeline.models import DocumentSpec
from assignment_pipeline.providers.gemini import GeminiProvider


class DocumentExtractionAgent:
    """Interprets an assignment PDF and returns a validated DocumentSpec."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._provider = GeminiProvider(settings)
        self._prompt_path = Path(__file__).parents[1] / "prompts" / "document_extraction.md"

    def run(self, pdf_path: Path) -> DocumentSpec:
        prompt = self._prompt_path.read_text(encoding="utf-8")
        return self._provider.extract_document_spec(pdf_path, prompt)

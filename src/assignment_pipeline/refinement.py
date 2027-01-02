from __future__ import annotations

import json
import socket
import time
from dataclasses import dataclass
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from assignment_pipeline.config import Settings
from assignment_pipeline.models import Question
from assignment_pipeline.models_answers import GeneratedAnswer, GeneratedAnswerBatch


StatusCallback = Callable[[str, str], None]


@dataclass(frozen=True)
class RefinementResult:
    answer: GeneratedAnswer
    refined: bool
    attempts: int
    fallback_reason: str | None = None


class RefinementClient:
    """Calls the configured humanization API as a readability editor."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def refine(
        self,
        answer: GeneratedAnswer,
        question: Question,
        on_status: StatusCallback | None = None,
    ) -> RefinementResult:
        original = answer.answer_text
        last_error: str | None = None
        max_attempts = max(1, self._settings.refinement_max_attempts)
        attempts = 0

        for attempt in range(1, max_attempts + 1):
            attempts = attempt
            if on_status:
                on_status(answer.question_id, f"Refining ({attempt}/{max_attempts})")
            try:
                rewritten = self._request(original)

                if not rewritten:
                    raise ValueError("Refinement service returned an empty message.")

                if not _within_word_limit(rewritten, question):
                    raise ValueError(
                        "Refined answer falls outside the question word limit."
                    )
                return RefinementResult(
                    answer=GeneratedAnswer(question_id=answer.question_id, answer_text=rewritten),
                    refined=(rewritten.strip() != original.strip()),
                    attempts=attempt,
                )
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                # Do not retry a client-side 4xx response; retry transient/server errors.
                if isinstance(exc, HTTPError) and 400 <= exc.code < 500:
                    break
                if attempt < max_attempts:
                    time.sleep(min(attempt, 2))

        return RefinementResult(
            answer=answer,
            refined=False,
            attempts=attempts,
            fallback_reason=last_error or "Unknown refinement failure.",
        )

    def _request(self, text: str) -> str:
        payload = json.dumps({
            "text": text,
            "model": self._settings.refinement_model,
        }).encode("utf-8")
        request = Request(
            self._settings.refinement_url,
            data=payload,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=self._settings.refinement_timeout_seconds) as response:
            if response.status < 200 or response.status >= 300:
                raise ValueError(f"Unexpected HTTP status {response.status}.")
            body = json.loads(response.read().decode("utf-8"))
        message = body.get("message") if isinstance(body, dict) else None
        if not isinstance(message, str):
            raise ValueError("Refinement response is missing a string 'message'.")
        return message.strip()


def refine_batch(
    batch: GeneratedAnswerBatch,
    questions: list[Question],
    client: RefinementClient,
    on_status: StatusCallback | None = None,
) -> tuple[GeneratedAnswerBatch, list[dict[str, object]]]:
    question_map = {question.id: question for question in questions}
    results: list[RefinementResult] = []
    for answer in batch.answers:
        question = question_map[answer.question_id]
        results.append(client.refine(answer, question, on_status=on_status))

    refined_batch = GeneratedAnswerBatch(answers=[item.answer for item in results])
    report = [
        {
            "question_id": item.answer.question_id,
            "refined": item.refined,
            "attempts": item.attempts,
            "fallback_reason": item.fallback_reason,
            "regenerated": False,
            "regeneration_attempts": 0,
        }
        for item in results
    ]
    return refined_batch, report


def _within_word_limit(text: str, question: Question) -> bool:
    count = len(text.split())

    if question.minimum_words is not None and count < question.minimum_words:
        return False

    if question.maximum_words is not None and count > question.maximum_words:
        return False

    return True
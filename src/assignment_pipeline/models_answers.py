
from __future__ import annotations

from pydantic import Field

from assignment_pipeline.models import StrictModel


class GeneratedAnswer(StrictModel):
    question_id: str
    answer_text: str = Field(min_length=1)


class GeneratedAnswerBatch(StrictModel):
    answers: list[GeneratedAnswer] = Field(default_factory=list)

    def by_question_id(self) -> dict[str, GeneratedAnswer]:
        return {
            answer.question_id: answer
            for answer in self.answers
        }

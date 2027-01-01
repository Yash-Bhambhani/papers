from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from assignment_pipeline.agents.answer_generator import AnswerGenerationAgent
from assignment_pipeline.agents.document_extractor import DocumentExtractionAgent
from assignment_pipeline.config import Settings
from assignment_pipeline.document_renderer import render_docx
from assignment_pipeline.models_answers import GeneratedAnswerBatch
from assignment_pipeline.refinement import RefinementClient, refine_batch


class WorkflowError(RuntimeError):
    """Raised when a required workflow stage fails."""


@dataclass(frozen=True)
class WorkflowResult:
    docx_path: Path
    spec_path: Path
    answers_path: Path
    refinement_report_path: Path
    question_count: int
    refined_count: int
    fallback_count: int


class AssignmentWorkflow:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def run(self, pdf_path: Path, output_path: Path, refine: bool = True) -> WorkflowResult:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path = output_path.with_suffix(".document_spec.json")
        answers_path = output_path.with_suffix(".answers.json")
        report_path = output_path.with_suffix(".refinement.json")

        spec = DocumentExtractionAgent(self._settings).run(pdf_path)
        spec_path.write_text(spec.model_dump_json(indent=2), encoding="utf-8")

        answers = AnswerGenerationAgent(self._settings).run(spec)
        report: list[dict[str, object]] = []

        if refine:
            try:
                answers, report = refine_batch(
                    answers,
                    spec.questions,
                    RefinementClient(self._settings),
                )
            except Exception as exc:
                # A refinement integration issue must not discard valid generated answers.
                report = [{
                    "question_id": answer.question_id,
                    "refined": False,
                    "attempts": 0,
                    "fallback_reason": f"Refinement stage error: {type(exc).__name__}: {exc}",
                } for answer in answers.answers]

        answers_path.write_text(answers.model_dump_json(indent=2), encoding="utf-8")
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        render_docx(spec, answers, output_path)

        return WorkflowResult(
            docx_path=output_path,
            spec_path=spec_path,
            answers_path=answers_path,
            refinement_report_path=report_path,
            question_count=len(answers.answers),
            refined_count=sum(bool(item["refined"]) for item in report),
            fallback_count=sum(bool(item["fallback_reason"]) for item in report),
        )

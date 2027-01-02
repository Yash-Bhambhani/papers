from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from assignment_pipeline.agents.answer_generator import AnswerGenerationAgent
from assignment_pipeline.agents.document_extractor import DocumentExtractionAgent
from assignment_pipeline.config import Settings
from assignment_pipeline.document_renderer import render_docx
from assignment_pipeline.models_answers import GeneratedAnswerBatch
from assignment_pipeline.refinement import RefinementClient, refine_batch


class WorkflowError(RuntimeError):
    """Raised when a required workflow stage fails."""


StatusCallback = Callable[[str, str], None]


def _notify(callback: StatusCallback | None, question_id: str, status: str) -> None:
    if callback is not None:
        try:
            callback(question_id, status)
        except Exception:
            # A terminal display must never interrupt the assignment workflow.
            pass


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

    def run(
        self,
        pdf_path: Path,
        output_path: Path,
        refine: bool = True,
        on_status: StatusCallback | None = None,
    ) -> WorkflowResult:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path = output_path.with_suffix(".document_spec.json")
        answers_path = output_path.with_suffix(".answers.json")
        report_path = output_path.with_suffix(".refinement.json")

        spec = DocumentExtractionAgent(self._settings).run(pdf_path)
        spec_path.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
        _notify(on_status, "__total__", str(len(spec.questions)))
        for question in spec.questions:
            _notify(on_status, question.id, "Pending")

        generator = AnswerGenerationAgent(self._settings)
        for question in spec.questions:
            _notify(on_status, question.id, "Generating answer")
        answers = generator.run(spec)
        answer_map = answers.by_question_id()
        for question in spec.questions:
            if question.id in answer_map:
                _notify(on_status, question.id, "Answer generated")

        report: list[dict[str, object]] = []
        if refine:
            client = RefinementClient(self._settings)
            try:
                answers, report = refine_batch(
                    answers,
                    spec.questions,
                    client,
                    on_status=on_status,
                )
            except Exception as exc:
                # Keep valid generated answers if the refinement stage itself fails.
                report = [{
                    "question_id": answer.question_id,
                    "refined": False,
                    "attempts": 0,
                    "fallback_reason": f"Refinement stage error: {type(exc).__name__}: {exc}",
                    "regenerated": False,
                    "regeneration_attempts": 0,
                } for answer in answers.answers]

            answer_map = answers.by_question_id()
            question_map = {question.id: question for question in spec.questions}
            report_by_id = {str(item["question_id"]): item for item in report}

            # Regenerate only answers whose first refinement exhausted its retries.
            for question_id, item in report_by_id.items():
                if not item.get("fallback_reason"):
                    _notify(on_status, question_id, "Refined" if item.get("refined") else "Ready (unchanged)")
                    continue

                original_reason = str(item["fallback_reason"])
                _notify(on_status, question_id, "Regenerating answer")
                try:
                    regenerated_batch = generator.run(spec, question_ids=[question_id])
                    regenerated_answer = regenerated_batch.answers[0]
                    item["regenerated"] = True
                    item["regeneration_attempts"] = 1
                except Exception as exc:
                    item["regeneration_error"] = f"{type(exc).__name__}: {exc}"
                    item["fallback_reason"] = (
                        f"Initial refinement failed: {original_reason}; "
                        f"answer regeneration failed: {type(exc).__name__}: {exc}"
                    )
                    item["final_status"] = "original_answer_retained"
                    _notify(on_status, question_id, "Original answer retained (regeneration failed)")
                    continue

                # Replace the failed original with the newly generated answer before retrying refinement.
                answer_map[question_id] = regenerated_answer
                second_result = client.refine(regenerated_answer, question_map[question_id], on_status=on_status)
                item["attempts"] = int(item.get("attempts", 0)) + second_result.attempts
                item["initial_fallback_reason"] = original_reason
                if second_result.fallback_reason is None:
                    answer_map[question_id] = second_result.answer
                    item["refined"] = second_result.refined
                    item["fallback_reason"] = None
                    item["final_status"] = "refined_after_regeneration" if second_result.refined else "regenerated_answer_unchanged"
                    _notify(on_status, question_id, "Refined after regeneration" if second_result.refined else "Regenerated answer ready")
                else:
                    # Keep the regenerated answer even if its refinement also fails.
                    item["refined"] = False
                    item["fallback_reason"] = (
                        f"Initial refinement failed: {original_reason}; "
                        f"regenerated answer refinement failed: {second_result.fallback_reason}"
                    )
                    item["final_status"] = "regenerated_answer_retained"
                    _notify(on_status, question_id, "Regenerated answer retained (refinement failed)")

            answers = GeneratedAnswerBatch(answers=[answer_map[q.id] for q in spec.questions if q.id in answer_map])
        else:
            for question in spec.questions:
                _notify(on_status, question.id, "Generated (refinement disabled)")

        answers_path.write_text(answers.model_dump_json(indent=2), encoding="utf-8")
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        render_docx(spec, answers, output_path)

        return WorkflowResult(
            docx_path=output_path,
            spec_path=spec_path,
            answers_path=answers_path,
            refinement_report_path=report_path,
            question_count=len(answers.answers),
            refined_count=sum(bool(item.get("refined")) for item in report),
            fallback_count=sum(bool(item.get("fallback_reason")) for item in report),
        )

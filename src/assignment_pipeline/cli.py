from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from assignment_pipeline.agents.document_extractor import DocumentExtractionAgent
from assignment_pipeline.config import get_settings
from assignment_pipeline.providers.gemini import GeminiExtractionError
from assignment_pipeline.workflow import AssignmentWorkflow, WorkflowError

app = typer.Typer(
    help="Extract, answer, refine, and render assignment PDFs.",
    no_args_is_help=True,
)
console = Console()


def _validate_pdf(pdf: Path, max_size_mb: int) -> None:
    max_bytes = max_size_mb * 1024 * 1024
    if pdf.stat().st_size == 0:
        raise typer.BadParameter("The PDF is empty.")
    if pdf.stat().st_size > max_bytes:
        raise typer.BadParameter(
            f"PDF exceeds MAX_PDF_SIZE_MB={max_size_mb}. "
            "Use a smaller file or add Gemini Files API support for larger PDFs."
        )
    with pdf.open("rb") as source:
        if b"%PDF-" not in source.read(1024):
            raise typer.BadParameter("The input does not appear to be a valid PDF.")


@app.command()
def extract(
    pdf: Path = typer.Argument(..., exists=True, file_okay=True, dir_okay=False, readable=True),
    out: Path | None = typer.Option(None, "--out", "-o"),
) -> None:
    """Extract a validated document specification from one PDF."""
    settings = get_settings()
    _validate_pdf(pdf, settings.max_pdf_size_mb)
    output_path = out or pdf.with_name(f"{pdf.stem}.document_spec.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    console.print(Panel.fit(
        f"[bold]PDF:[/bold] {pdf}\n[bold]Model:[/bold] {settings.gemini_model}",
        title="Document extraction",
    ))
    try:
        spec = DocumentExtractionAgent(settings).run(pdf)
    except GeminiExtractionError as exc:
        console.print(f"[red]Extraction failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    output_path.write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    console.print(f"[green]Saved:[/green] {output_path}")
    console.print(
        f"Questions: [bold]{len(spec.questions)}[/bold] | "
        f"Sections: [bold]{len(spec.sections)}[/bold] | "
        f"Global instructions: [bold]{len(spec.global_instructions)}[/bold]"
    )
    for warning in spec.extraction_warnings:
        console.print(f"[yellow]Warning:[/yellow] {warning}")


@app.command()
def run(
    pdf: Path = typer.Argument(..., exists=True, file_okay=True, dir_okay=False, readable=True),
    out: Path | None = typer.Option(None, "--out", "-o", help="Final DOCX output path."),
    no_refine: bool = typer.Option(False, "--no-refine", help="Skip the refinement stage."),
) -> None:
    """Run extraction, answer generation, optional refinement, and DOCX rendering."""
    settings = get_settings()
    _validate_pdf(pdf, settings.max_pdf_size_mb)
    output_path = out or pdf.with_name(f"{pdf.stem}.answers.docx")
    console.print(Panel.fit(
        f"[bold]PDF:[/bold] {pdf}\n[bold]Gemini:[/bold] {settings.gemini_model}\n"
        f"[bold]Refinement:[/bold] {'disabled' if no_refine or not settings.refinement_enabled else settings.refinement_model}",
        title="Assignment workflow",
    ))
    try:
        result = AssignmentWorkflow(settings).run(
            pdf_path=pdf,
            output_path=output_path,
            refine=(not no_refine and settings.refinement_enabled),
        )
    except (GeminiExtractionError, WorkflowError) as exc:
        console.print(f"[red]Workflow failed:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print("[green]Workflow completed.[/green]")
    console.print(f"DOCX: {result.docx_path}")
    console.print(f"Document spec: {result.spec_path}")
    console.print(f"Generated answers: {result.answers_path}")
    console.print(f"Refinement report: {result.refinement_report_path}")
    console.print(f"Questions answered: {result.question_count}")
    console.print(f"Refined: {result.refined_count} | Fallbacks: {result.fallback_count}")


if __name__ == "__main__":
    app()

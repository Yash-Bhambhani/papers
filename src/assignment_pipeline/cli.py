from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel

from assignment_pipeline.agents.document_extractor import DocumentExtractionAgent
from assignment_pipeline.config import get_settings
from assignment_pipeline.providers.gemini import GeminiExtractionError

app = typer.Typer(
    help="Extract assignment questions and instructions from a PDF using an AI agent.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def extract(
    pdf: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        help="Path to the assignment/question-paper PDF.",
    ),
    out: Path | None = typer.Option(
        None,
        "--out",
        "-o",
        help="Output JSON path. Defaults to <pdf-name>.document_spec.json beside the PDF.",
    ),
) -> None:
    """Run the document-understanding agent on one PDF."""
    settings = get_settings()
    max_bytes = settings.max_pdf_size_mb * 1024 * 1024

    if pdf.stat().st_size == 0:
        raise typer.BadParameter("The PDF is empty.")
    if pdf.stat().st_size > max_bytes:
        raise typer.BadParameter(
            f"PDF exceeds MAX_PDF_SIZE_MB={settings.max_pdf_size_mb}. "
            "Use a smaller file or add Gemini Files API support for larger PDFs."
        )
    if b"%PDF-" not in pdf.read_bytes()[:1024]:
        raise typer.BadParameter("The input does not appear to be a valid PDF.")

    output_path = out or pdf.with_name(f"{pdf.stem}.document_spec.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    console.print(Panel.fit(
        f"[bold]PDF:[/bold] {pdf}\n[bold]Model:[/bold] {settings.gemini_model}",
        title="Document extraction",
    ))
    console.print("Sending PDF to Gemini for visual and semantic understanding...")

    try:
        agent = DocumentExtractionAgent(settings)
        spec = agent.run(pdf)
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

    if spec.extraction_warnings:
        console.print("[yellow]Extraction warnings:[/yellow]")
        for warning in spec.extraction_warnings:
            console.print(f"  • {warning}")


if __name__ == "__main__":
    app()

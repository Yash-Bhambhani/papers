# Assignment AI Pipeline — Phase 1

This starter implements the first vertical slice:

**PDF → Gemini Helium document-understanding agent → Pydantic validation → `document_spec.json`**

It deliberately does not generate answers or DOCX files yet. The goal is to validate extraction quality on real assignment PDFs before building downstream stages.

## Why Gemini Helium first?

The initial provider is Gemini Helium because its current API supports direct PDF/document input, multimodal understanding and JSON-schema-constrained output. The model is configured through environment variables so another provider can be added without changing the document schema.

Free-tier note: Google's documentation says free-tier content may be used to improve its products. Do not use this configuration for confidential or sensitive documents. Free-tier quotas also apply; inspect your AI Studio rate-limit dashboard.

## Requirements

- Python 3.11 or newer
- A Google AI Studio API key with Gemini API access
- An assignment or question-paper PDF

Create an API key at: https://aistudio.google.com/api-keys

## Windows PowerShell setup

```powershell
cd assignment-ai-pipeline
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
notepad .env
```

Set `GEMINI_API_KEY` in `.env`, then run:

```powershell
assignment-pipeline extract "C:\path\to\assignment.pdf"
```

Or choose an output path:

```powershell
assignment-pipeline extract "C:\path\to\assignment.pdf" --out ".\output\document_spec.json"
```

Alternative invocation:

```powershell
python -m assignment_pipeline extract "C:\path\to\assignment.pdf"
```

## Output contract

`document_spec.json` is the canonical input for all later stages. It contains:

- Global instructions, including question selection and word-limit rules
- Sections and their local instructions
- Questions and nested subquestions
- Marks and explicit per-question word limits
- Formatting requirements explicitly found in the PDF
- Page-number and quotation evidence for extracted items
- Extraction warnings for ambiguous or unreadable content

Missing formatting is kept as `null`. The application will apply defaults later; the extraction agent must not invent them.

## Current limitations

- This first version sends PDFs inline and limits them to 15 MiB by default.
- Large PDFs should use the Gemini Files API in a later iteration.
- OCR fallback, page-by-page re-extraction and human review are not wired yet.
- The refinement endpoint, answer-generation agent, orchestration, API and DOCX renderer are later phases.

## Run tests

```powershell
python -m pytest
```

## Planned next stages

1. Inspect and correct `DocumentSpec` in a review screen.
2. Generate answers per question using Gemini Helium, with Groq Qwen as an optional fallback.
3. Send answers to the external refinement endpoint.
4. Validate refined answers and word limits.
5. Render a DOCX from structured data using `docxtpl` and `python-docx`.
6. Add a Go API, PostgreSQL job state, background workers and resumable workflow execution.

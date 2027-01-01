# Architecture and build sequence

## Canonical data contract

`DocumentSpec` is the source of truth after extraction. Do not use generated LaTeX as the state store. Render `.tex` and `.docx` from the same structured content when those outputs are required.

## Agent boundaries

### Agent 1 — document understanding

Input: original PDF.
Output: validated `DocumentSpec` JSON.
Responsibilities: read the entire document, identify instructions and questions, preserve numbering and evidence, report uncertainty. It must not answer questions.

### Agent 2 — answer generation (next phase)

Input: one or more selected `Question` objects, relevant instructions, answer style and word limits.
Output: `GeneratedAnswer` objects keyed by stable question ID.

### Refinement service (next phase)

Input: generated answers keyed by question ID.
Output: refined answers keyed by the same IDs. The integration must reject missing, duplicate or unknown IDs.

### Renderer (next phase)

Input: `DocumentSpec` + accepted refined answers + resolved style configuration.
Output: DOCX. Placeholder replacement is keyed by stable IDs, never by answer order.

## Defaults policy

Only explicit formatting found in the PDF is extracted into `DocumentSpec.formatting`. A separate application-level `DocumentDefaults` configuration supplies defaults when fields are null. This avoids the AI hallucinating formatting instructions.

## Provider policy

Provider adapters are isolated under `providers/`. All providers must return the same Pydantic contract. Model names and API keys are environment configuration, not embedded in prompts or business logic.

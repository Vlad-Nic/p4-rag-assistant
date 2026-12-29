# RAG citation validation

The model is instructed to write one factual claim per line, ending each
line with citations in the form `[chunk_id]`. IDs are case-sensitive, opaque
tokens and must not contain whitespace or square brackets. The retriever
must use the same stable IDs as the indexed chunks.

## Internal contract

`RagService.cited_draft(question=..., principal=..., course_id=...)`
calls the existing RAG pipeline and validates the candidate against
the exact complete chunks included in the prompt, not all retrieved chunks.

`CitedDraft` contains the accepted candidate text, resolved sources and a
`CitationStatus`. It does not expose raw evidence.

| Status | Meaning |
| --- | --- |
| valid | Every nonempty line has a citation suffix and every marker resolves to supplied evidence |
| no_evidence | No complete authorized chunk was included in the prompt |
| abstained | The model returned the prescribed insufficient-evidence message |
| invalid | The candidate has missing, unknown, malformed or ambiguous citations |

The last three statuses carry no candidate text and no sources. Failure
of a provider or authorization is not a citation status; those failures
continue to propagate to the caller. Log only the stable status, never the
candidate, source contents or IDs.

Valid sources are resolved through `SourceCitation.from_chunk`. Only
cited sources are returned, in order of first mention, with repeated IDs
deduplicated. The document name, optional page and optional section
come from trusted retrieval metadata rather than model-generated fields.

## Limits and integration

Citation validation checks structural coverage and provenance. A valid
chunk ID alone cannot prove that a claim is semantically supported by the
chunk, and the model may not always obey the requested line format.
Use the agreed evaluation set to measure correctness and unsupported
claims. Do not set the public grounded flag based solely on an LLM claim
or expose a rejected draft; the API-facing answer policy will handle
abstention and error mapping. The current implementation remains internal
and does not modify the existing FastAPI schemas or routes.

## Tests

Run the existing Ruff, mypy and full pytest checks in the repository's
Python 3.12 virtual environment. The new tests cover metadata resolution,
valid citation ordering, unknown and malformed markers, omitted evidence,
abstention and error propagation using synthetic evidence and mocked
generation. No Docker services or model download are needed.

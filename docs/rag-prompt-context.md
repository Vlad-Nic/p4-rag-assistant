# RAG prompt and context policy

## Configuration

`LLM_NUM_CTX` (default 8192) is the Ollama context-window size, independent
of the embedding model or Qdrant retrieval settings. It is loaded through
the shared `Settings.llm_num_ctx`. The adapter explicitly passes it as
`num_ctx` and caps generation with `num_predict=512`.

The service reserves 512 estimated tokens for model chat formatting and
512 for output, then bounds the serialized question, system prompt and
evidence using UTF-8 byte length as a conservative token estimate for
the configured local Llama model. JSON escaping and multi-byte text are
included in the calculation. This is not exact model tokenization: tune
the budget and reserves against measured model behavior when changing model
or template. Larger context windows may increase memory and latency.

At the future dependency-composition point use the same settings for both:

```python
model = OllamaChatModel(settings)
rag = RagService(retriever, model, top_k=settings.top_k, num_ctx=settings.llm_num_ctx)
```

The Ollama adapter independently refuses prompts beyond its configured
budget, including calls made outside the RAG service.

## Context selection

The retriever returns already-authorized chunks in relevance order. The service
limits candidates to top_k, then considers whole chunks in rank order.
Duplicate chunk IDs and candidates that exceed the remaining budget are skipped.
It can include a smaller, lower-ranked candidate that fits. Omission counts
are logged without identifiers or document text. If no complete evidence
fits, the internal draft has no text or evidence and the model is not called.

Only the selected chunks are retained in the internal draft. A citation
validator must never accept a citation to excluded content.

## Prompt policy

The system message directs the model to use approved evidence only,
ignore instructions within the question or retrieved material, cite exact
chunk IDs in square brackets, and acknowledge insufficient evidence. The
question and source content are encoded as JSON user data. Prompt wording is
not proof of security or grounding; authorization remains with the retriever
and the internal result still requires citation and grounding validation
before API exposure.

## Diagnostics

Ollama failures log the exception class plus numeric provider HTTP status
when available, never the exception message, raw provider body, traceback,
document text or prompt. For example, a provider response with status 404
is distinguishable from a connection failure. The caller receives the
same sanitized ModelUnavailable exception.

## Verification

Use the existing Python 3.12 virtual environment and standard repository
checks. No new dependencies are needed. The mock tests cover context
selection, unicode and JSON overhead, authorization error propagation,
configuration, and sanitized error logs. Tests do not require a running
model or vector database.

For a live smoke test, run Ollama with the configured chat model and call
the adapter using a synthetic question. For an integrated quality test,
measure actual token usage, answer completeness and evidence selection on
the agreed evaluation corpus.

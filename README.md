<div align="center">

# 🔬 Failure Forensics for AI Pipelines

### Trace Exploration, Root-Cause Diagnosis, and Regression Feedback

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Service-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-Tracing-000000?style=for-the-badge&logo=opentelemetry&logoColor=white)](https://opentelemetry.io/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-F7DF1E?style=for-the-badge)](LICENSE)

**An observability system for identifying where and why multi-step AI pipelines fail.**

</div>

---

## Overview

Failure Forensics instruments every stage of a multi-step document-processing pipeline.

Each execution receives a unique trace containing the input, output, prompt, raw response, latency, token usage, confidence, and errors for every step. When the final result is flagged as incorrect, the system walks backwards through the trace to identify the first meaningful quality degradation.

Confirmed failures are converted into reusable evaluation cases, creating a continuous feedback loop between production observability and regression testing.

## Reference Pipeline

```mermaid
flowchart LR
    I[Intake] --> E[Entity Extraction]
    E --> C[Document Classification]
    C --> S[Structured Summarisation]

    I -. trace .-> T[(Trace Store)]
    E -. trace .-> T
    C -. trace .-> T
    S -. trace .-> T

    T --> A[Backward Trace Analyser]
    A --> R[Root-Cause Diagnosis]
    R --> F[Human Confirmation]
    F --> D[Regression Dataset]
```

## Core Capabilities

| Capability | Description |
|---|---|
| Typed pipeline stages | Pydantic contracts for every intermediate transformation |
| Trace instrumentation | Captures inputs, outputs, prompts, responses, latency, tokens, and errors |
| OpenTelemetry integration | Creates standards-based spans for every pipeline stage |
| Confidence tracking | Records a confidence value for each intermediate output |
| Durable trace storage | Saves full traces as JSON with searchable SQLite metadata |
| Backward analysis | Identifies the earliest step associated with a quality drop |
| Failure classification | Categorises common AI-pipeline failure modes |
| Evidence generation | Shows the exact input and output responsible for the diagnosis |
| Human feedback | Allows confirmation, correction, or diagnosis override |
| Evaluation feedback loop | Converts confirmed failures into regression cases |
| Visual trace explorer | Displays pipeline nodes and detailed span information |
| Failure analytics | Reports failure rates, root causes, affected stages, and resolution trends |

## Failure Taxonomy

| Failure Type | Description |
|---|---|
| Extraction hallucination | An extracted entity does not appear in the source |
| Misclassification | The document is assigned to the wrong category |
| Propagation error | A valid upstream result is misinterpreted by a later stage |
| Prompt failure | The model ignores or violates the requested output contract |
| Context loss | Important source information disappears between stages |

## Trace Model

Every trace records:

- trace identifier;
- pipeline status;
- start and completion timestamps;
- stage-level spans;
- serialised inputs and outputs;
- model prompt and raw response;
- confidence and quality scores;
- latency and token usage;
- root-cause diagnosis;
- human feedback and corrected result.

## Engineering Highlights

- Decorator-based instrumentation
- Pydantic serialisation
- OpenTelemetry spans
- SQLite metadata indexing
- JSON trace archives
- Backward evidence analysis
- Human-in-the-loop correction
- Automatic evaluation-case creation
- FastAPI trace-management service
- Streamlit visual explorer
- Regression and failure analytics
- Deterministic offline execution

## Technology Stack

| Layer | Technology |
|---|---|
| API | FastAPI |
| Validation | Pydantic |
| Tracing | OpenTelemetry and custom spans |
| Storage | SQLite and JSON |
| Visualisation | Streamlit |
| Model integration | Offline adapter with optional external provider |
| Deployment | Docker and Docker Compose |
| Testing | Pytest |

## Design Principles

1. Every pipeline transformation should remain independently inspectable.
2. Final-output failures should be traced to evidence, not guessed.
3. Observability data should become evaluation data.
4. Human corrections should improve future regression coverage.
5. Debugging information must remain structured and queryable.

## Security

- Trace payloads may contain document content and must be handled as sensitive data.
- Provider credentials are loaded through environment variables.
- Production documents should be redacted before external model calls.
- Access to traces and corrections should be restricted in production deployments.

## License

This project is licensed under the [MIT License](LICENSE).

<div align="center">

**Failure Forensics — turning opaque AI failures into traceable engineering evidence.**

</div>

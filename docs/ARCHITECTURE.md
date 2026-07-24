# Architecture

```mermaid
flowchart LR
    Input --> Intake
    Intake --> Extraction
    Extraction --> Classification
    Classification --> Summarization

    subgraph Tracing layer
      Intake -. span .-> Trace
      Extraction -. span .-> Trace
      Classification -. span .-> Trace
      Summarization -. span .-> Trace
    end

    Trace --> JSON[Structured JSON trace]
    Trace --> SQLite[(SQLite index)]
    Trace --> Analyzer[Backward root-cause analyzer]
    Analyzer --> Evidence[Diagnosis and evidence chain]
    Evidence --> Human[Human confirmation]
    Human --> Eval[Growing eval dataset]
    Eval --> Regression[Regression reruns]
    SQLite --> Dashboard[Visual trace explorer]
```

## Trace contract

Each span records the step input, step output, prompt, raw provider response, token counts, latency, confidence, status, and error details. Complete traces are stored as JSON files, while queryable metadata is indexed in SQLite.

## Root-cause strategy

The analyzer walks spans in execution order and selects the first significant quality drop. It checks for source-grounding violations, expected document type, propagation of unverified entities, missing context, and ignored output contracts. The diagnosis includes a category, confidence, explanation, and concrete input/output evidence.

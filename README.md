<div align="center">

# 🔬 Failure Forensics for AI Pipelines

### Trace exploration, root-cause diagnosis, and regression feedback for multi-step AI systems

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![OpenTelemetry](https://img.shields.io/badge/OpenTelemetry-Tracing-000000?style=for-the-badge&logo=opentelemetry&logoColor=white)](https://opentelemetry.io/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

</div>

---

## Overview

Failure Forensics instruments a four-step document AI pipeline, stores every intermediate transformation, diagnoses the first meaningful quality drop, and converts confirmed failures into reusable regression cases.

The project runs locally without an API key. An optional OpenAI provider is included for structured provider calls, while the deterministic pipeline keeps demonstrations and tests reproducible.

## Main capabilities

| Capability | Implementation |
|---|---|
| Multi-step pipeline | Intake, extraction, classification, and document-specific summarization |
| Typed intermediate data | Pydantic models at every pipeline boundary |
| Trace instrumentation | One decorator captures input, output, prompt, raw response, tokens, latency, confidence, and errors |
| OpenTelemetry | Each pipeline step also creates an OpenTelemetry span |
| Durable traces | Full JSON trace files plus SQLite metadata index |
| Root-cause analysis | Backward evidence analysis across five failure categories |
| Visual explorer | Streamlit node view with step inspection and side-by-side input/output |
| Human flagging | Confirm or override diagnosis and add corrected output |
| Feedback-to-eval loop | Confirmed failures become versioned evaluation cases |
| Regression tracking | Re-runs known failures and tracks resolution rate over time |
| Failure analytics | Failure type, failing step, failure rate, diagnosis time, and trends |
| Deployment | FastAPI, Docker Compose, and GitHub Actions |

## Pipeline

```mermaid
flowchart LR
    A[Raw document] --> B[Intake]
    B --> C[Entity extraction]
    C --> D[Document classification]
    D --> E[Structured summarization]

    B -. traced span .-> F[Trace record]
    C -. traced span .-> F
    D -. traced span .-> F
    E -. traced span .-> F

    F --> G[(JSON + SQLite)]
    G --> H[Backward analyzer]
    H --> I[Root cause + evidence]
    I --> J[Human confirmation]
    J --> K[Eval dataset]
    K --> L[Regression reruns]
```

## Failure taxonomy

| Category | Meaning |
|---|---|
| `extraction_hallucination` | Extracted entity does not exist in the source |
| `misclassification` | Document type is inconsistent with source evidence |
| `propagation_error` | A bad or unverified upstream value contaminates a later step |
| `prompt_failure` | A step ignores its required output contract |
| `context_loss` | Important earlier information is dropped from the final result |

## Project structure

```text
failure-forensics-ai-pipelines/
├── .github/workflows/ci.yml
├── dashboard/
│   ├── app.py
│   └── Dockerfile
├── data/
│   ├── eval_cases.json
│   └── traces/
├── docs/ARCHITECTURE.md
├── scripts/demo_documents.py
├── src/failure_forensics/
│   ├── analyzer.py
│   ├── app.py
│   ├── cli.py
│   ├── llm.py
│   ├── pipeline.py
│   ├── schemas.py
│   ├── service.py
│   ├── settings.py
│   ├── storage.py
│   ├── telemetry.py
│   └── tracing.py
├── tests/
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── GITHUB_SETUP.md
└── pyproject.toml
```

## Local setup on Windows

```powershell
git clone https://github.com/YOUR_USERNAME/failure-forensics-ai-pipelines.git
cd failure-forensics-ai-pipelines

py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -e ".[dev,dashboard]"
Copy-Item .env.example .env
```

Start the API:

```powershell
forensics serve
```

Open API documentation:

```text
http://localhost:8100/docs
```

Start the dashboard in a second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run dashboard/app.py
```

Open:

```text
http://localhost:8501
```

## Create the 50-document demo

```powershell
forensics seed-demo --count 50
```

This creates healthy and deliberately degraded traces across extraction hallucination, misclassification, prompt failure, and context loss scenarios.

Refresh the dashboard after seeding.

## Try the API

```powershell
$body = @{
  document = "Agreement between Alpha Ltd and Beta LLC. Either party may terminate with 30 days notice."
  source_format = "text"
  inject_failure = "extraction_hallucination"
} | ConvertTo-Json

$trace = Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:8100/v1/pipeline/run" `
  -ContentType "application/json" `
  -Body $body

$trace.trace_id
```

Diagnose it:

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:8100/v1/traces/$($trace.trace_id)/diagnose"
```

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service health |
| `POST` | `/v1/pipeline/run` | Process a document and create a trace |
| `GET` | `/v1/traces` | List trace metadata |
| `GET` | `/v1/traces/{trace_id}` | Read a complete trace |
| `POST` | `/v1/traces/{trace_id}/diagnose` | Run root-cause analysis |
| `POST` | `/v1/traces/{trace_id}/flag` | Confirm failure and create an eval case |
| `GET` | `/v1/evals` | List accumulated eval cases |
| `POST` | `/v1/evals/run` | Re-run known failures against the current pipeline |
| `GET` | `/v1/analytics` | Failure and resolution metrics |

## Flag a failure and create an eval case

After diagnosing a trace:

```powershell
$flag = @{
  corrected_output = @{
    names = @("Alpha Ltd", "Beta LLC")
  }
  notes = "Removed the hallucinated person name."
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Method Post `
  -Uri "http://localhost:8100/v1/traces/$($trace.trace_id)/flag" `
  -ContentType "application/json" `
  -Body $flag
```

The new case is appended to:

```text
data/eval_cases.json
```

## Run the regression suite

```powershell
forensics run-evals
```

The run records the number of known cases, resolved cases, and resolution rate. The dashboard displays the trend across repeated eval runs.

## Provider configuration

The default mode is local:

```env
LLM_PROVIDER=mock
```

Optional OpenAI mode:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your_key
OPENAI_MODEL=gpt-4o-mini
```

Never commit `.env` or provider credentials.

## Docker

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Services:

- API: `http://localhost:8100`
- Dashboard: `http://localhost:8502`

## Tests

```powershell
pytest -q
```

## GitHub

See [`GITHUB_SETUP.md`](GITHUB_SETUP.md) for the repository name and exact publishing commands.

## Security

- Do not store sensitive source documents without a retention policy.
- Redact personal data before using external model providers.
- Keep API keys in environment variables or a secret manager.
- Treat automated diagnoses as engineering evidence, not unquestionable truth.

## License

Licensed under the [MIT License](LICENSE).

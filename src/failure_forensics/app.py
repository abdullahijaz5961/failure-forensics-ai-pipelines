from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from .analyzer import RootCauseAnalyzer
from .llm import LLMClient
from .pipeline import DocumentPipeline
from .schemas import FlagRequest, PipelineRequest
from .service import ForensicsService
from .settings import settings
from .storage import TraceStore

store = TraceStore(settings.database_path, settings.trace_directory, settings.eval_dataset_path)
pipeline = DocumentPipeline(LLMClient(settings))
service = ForensicsService(pipeline, RootCauseAnalyzer(), store)

app = FastAPI(
    title="Failure Forensics for AI Pipelines",
    version="1.0.0",
    description="Trace every AI pipeline step, identify root causes, and turn confirmed failures into regression tests.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok", "provider": settings.llm_provider}


@app.post("/v1/pipeline/run")
async def run_pipeline(request: PipelineRequest):
    return await service.run_pipeline(request)


@app.get("/v1/traces")
def traces(limit: int = Query(100, ge=1, le=1000), status: str | None = None):
    return {"traces": store.list_traces(limit, status)}


@app.get("/v1/traces/{trace_id}")
def trace_detail(trace_id: str):
    trace = store.get_trace(trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail="trace not found")
    return trace


@app.post("/v1/traces/{trace_id}/diagnose")
def diagnose(trace_id: str):
    trace = service.diagnose(trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail="trace not found")
    return trace


@app.post("/v1/traces/{trace_id}/flag")
def flag(trace_id: str, payload: FlagRequest):
    result = service.flag(trace_id, payload)
    if not result:
        raise HTTPException(status_code=404, detail="trace not found")
    return result


@app.get("/v1/evals")
def eval_cases():
    return {"cases": store.load_eval_cases()}


@app.post("/v1/evals/run")
async def run_evals():
    return await service.run_eval_suite()


@app.get("/v1/analytics")
def analytics():
    return store.analytics()

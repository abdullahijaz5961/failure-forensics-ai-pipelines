from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Literal
from pydantic import BaseModel, Field


class TraceStatus(StrEnum):
    SUCCESS = "success"
    DEGRADED = "degraded"
    FAILURE = "failure"


class SpanStatus(StrEnum):
    HEALTHY = "healthy"
    LOW_CONFIDENCE = "low_confidence"
    ERROR = "error"
    ROOT_CAUSE = "root_cause"


class FailureCategory(StrEnum):
    EXTRACTION_HALLUCINATION = "extraction_hallucination"
    MISCLASSIFICATION = "misclassification"
    PROPAGATION_ERROR = "propagation_error"
    PROMPT_FAILURE = "prompt_failure"
    CONTEXT_LOSS = "context_loss"
    UNKNOWN = "unknown"


class IntakeOutput(BaseModel):
    normalized_text: str
    source_format: str
    character_count: int


class ExtractedEntities(BaseModel):
    names: list[str] = Field(default_factory=list)
    dates: list[str] = Field(default_factory=list)
    amounts: list[str] = Field(default_factory=list)
    key_terms: list[str] = Field(default_factory=list)


class ClassificationOutput(BaseModel):
    document_type: Literal["contract", "invoice", "report", "correspondence", "unknown"]
    rationale: str


class SummaryOutput(BaseModel):
    title: str
    overview: str
    important_entities: list[str]
    risks_or_actions: list[str]


class SpanRecord(BaseModel):
    span_id: str
    step_index: int
    step_name: str
    started_at: datetime
    ended_at: datetime
    latency_ms: float
    status: SpanStatus
    confidence: int = Field(ge=1, le=5)
    input_data: Any
    output_data: Any | None = None
    prompt: str | None = None
    raw_response: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None
    quality_score: float | None = None


class TraceRecord(BaseModel):
    trace_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: TraceStatus
    source_text: str
    spans: list[SpanRecord]
    final_output: SummaryOutput | None = None
    final_score: float = 0.0
    flagged: bool = False
    diagnosis: "Diagnosis | None" = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceItem(BaseModel):
    step_name: str
    observation: str
    input_excerpt: str
    output_excerpt: str


class Diagnosis(BaseModel):
    trace_id: str
    root_cause_step: str
    failure_category: FailureCategory
    confidence: float = Field(ge=0, le=1)
    explanation: str
    evidence: list[EvidenceItem]
    analyzed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class PipelineRequest(BaseModel):
    document: str
    source_format: Literal["text", "markdown", "pdf_text"] = "text"
    inject_failure: FailureCategory | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class FlagRequest(BaseModel):
    corrected_output: dict[str, Any] | None = None
    confirmed_category: FailureCategory | None = None
    confirmed_root_step: str | None = None
    notes: str = ""


class EvalCase(BaseModel):
    id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source_text: str
    failing_step: str
    bad_output: Any
    corrected_output: Any | None
    failure_category: FailureCategory
    original_trace_id: str
    notes: str = ""
    resolved: bool = False
    last_run_trace_id: str | None = None

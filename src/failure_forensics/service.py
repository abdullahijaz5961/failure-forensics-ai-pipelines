from __future__ import annotations

import time
import uuid
from .analyzer import RootCauseAnalyzer
from .pipeline import DocumentPipeline
from .schemas import EvalCase, FailureCategory, FlagRequest, PipelineRequest, SpanStatus, TraceStatus
from .storage import TraceStore


class ForensicsService:
    def __init__(self, pipeline: DocumentPipeline, analyzer: RootCauseAnalyzer, store: TraceStore):
        self.pipeline = pipeline
        self.analyzer = analyzer
        self.store = store

    async def run_pipeline(self, request: PipelineRequest):
        trace = await self.pipeline.run(request)
        self.store.save_trace(trace)
        return trace

    def diagnose(self, trace_id: str):
        trace = self.store.get_trace(trace_id)
        if not trace:
            return None
        started = time.perf_counter()
        diagnosis = self.analyzer.analyze(trace)
        latency = (time.perf_counter() - started) * 1000
        trace.diagnosis = diagnosis
        for span in trace.spans:
            if span.step_name == diagnosis.root_cause_step:
                span.status = SpanStatus.ROOT_CAUSE
        self.store.save_trace(trace, diagnosis_latency_ms=latency)
        return trace

    def flag(self, trace_id: str, request: FlagRequest):
        trace = self.store.get_trace(trace_id)
        if not trace:
            return None
        if not trace.diagnosis:
            trace.diagnosis = self.analyzer.analyze(trace)
        if request.confirmed_category:
            trace.diagnosis.failure_category = request.confirmed_category
        if request.confirmed_root_step:
            trace.diagnosis.root_cause_step = request.confirmed_root_step
        trace.flagged = True
        trace.status = TraceStatus.FAILURE
        self.store.save_trace(trace)
        root_span = next((s for s in trace.spans if s.step_name == trace.diagnosis.root_cause_step), trace.spans[-1])
        case = EvalCase(
            id=f"EVAL-{uuid.uuid4().hex[:10].upper()}",
            source_text=trace.source_text,
            failing_step=trace.diagnosis.root_cause_step,
            bad_output=root_span.output_data,
            corrected_output=request.corrected_output,
            failure_category=trace.diagnosis.failure_category,
            original_trace_id=trace.trace_id,
            notes=request.notes,
        )
        self.store.append_eval_case(case)
        return {"trace": trace, "eval_case": case}

    async def run_eval_suite(self):
        cases = self.store.load_eval_cases()
        resolved = 0
        updated = []
        for case in cases:
            trace = await self.pipeline.run(PipelineRequest(document=case.source_text))
            diagnosis = self.analyzer.analyze(trace)
            case.last_run_trace_id = trace.trace_id
            case.resolved = not (
                diagnosis.failure_category == case.failure_category
                and diagnosis.root_cause_step == case.failing_step
                and diagnosis.confidence >= 0.6
            )
            resolved += int(case.resolved)
            self.store.save_trace(trace)
            updated.append(case)
        self.store.save_eval_cases(updated)
        self.store.record_eval_run(len(updated), resolved)
        return {"total_cases": len(updated), "resolved_cases": resolved, "resolution_rate": resolved / len(updated) if updated else 0.0, "cases": updated}

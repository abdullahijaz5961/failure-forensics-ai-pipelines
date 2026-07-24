import pytest
from failure_forensics.llm import LLMClient
from failure_forensics.pipeline import DocumentPipeline
from failure_forensics.schemas import FailureCategory, PipelineRequest
from failure_forensics.settings import Settings

@pytest.mark.asyncio
async def test_pipeline_has_four_spans():
    pipeline=DocumentPipeline(LLMClient(Settings(llm_provider="mock")))
    trace=await pipeline.run(PipelineRequest(document="Invoice INV-1. Amount due USD 50 by 2026-08-01."))
    assert len(trace.spans)==4
    assert trace.status.value=="success"
    assert trace.final_output.title=="Invoice summary"

@pytest.mark.asyncio
async def test_failure_injection_degrades_trace():
    pipeline=DocumentPipeline(LLMClient(Settings(llm_provider="mock")))
    trace=await pipeline.run(PipelineRequest(document="Agreement between Alpha Ltd and Beta LLC.",inject_failure=FailureCategory.EXTRACTION_HALLUCINATION))
    assert trace.status.value=="degraded"
    assert any(s.confidence<3 for s in trace.spans)

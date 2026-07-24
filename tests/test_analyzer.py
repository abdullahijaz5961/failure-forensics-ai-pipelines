import pytest
from failure_forensics.analyzer import RootCauseAnalyzer
from failure_forensics.llm import LLMClient
from failure_forensics.pipeline import DocumentPipeline
from failure_forensics.schemas import FailureCategory, PipelineRequest
from failure_forensics.settings import Settings

@pytest.mark.asyncio
async def test_analyzer_detects_hallucination():
    pipeline=DocumentPipeline(LLMClient(Settings(llm_provider="mock")))
    trace=await pipeline.run(PipelineRequest(document="Agreement between Alpha Ltd and Beta LLC.",inject_failure=FailureCategory.EXTRACTION_HALLUCINATION))
    diagnosis=RootCauseAnalyzer().analyze(trace)
    assert diagnosis.root_cause_step=="extraction"
    assert diagnosis.failure_category==FailureCategory.EXTRACTION_HALLUCINATION

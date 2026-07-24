from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from .llm import LLMClient
from .schemas import (
    ClassificationOutput, ExtractedEntities, FailureCategory, IntakeOutput,
    PipelineRequest, SummaryOutput, TraceRecord, TraceStatus,
)
from .tracing import begin_trace, end_trace, traced_step


class DocumentPipeline:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    @traced_step(1, "intake")
    async def intake(self, input_data: PipelineRequest):
        text = input_data.document.strip()
        if not text:
            raise ValueError("document cannot be empty")
        output = IntakeOutput(normalized_text=re.sub(r"\s+", " ", text), source_format=input_data.source_format, character_count=len(text))
        raw, tin, tout = await self.llm.complete("Normalize the supplied document without changing facts.")
        return {"output": output, "confidence": 5, "prompt": "Normalize the supplied document without changing facts.", "raw_response": raw, "input_tokens": tin, "output_tokens": tout}

    @traced_step(2, "extraction")
    async def extraction(self, input_data: IntakeOutput, inject_failure: FailureCategory | None = None):
        text = input_data.normalized_text
        names = sorted(set(re.findall(r"\b(?:Mr\.|Ms\.|Dr\.)?\s?[A-Z][a-z]+\s+[A-Z][a-z]+\b", text)))
        dates = re.findall(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4})\b", text, flags=re.I)
        amounts = re.findall(r"(?:USD|EUR|GBP|PKR|\$|€|£)\s?\d[\d,]*(?:\.\d{2})?", text, flags=re.I)
        terms = [t for t in ("payment", "termination", "invoice", "deadline", "risk", "renewal", "incident", "audit") if t in text.lower()]
        confidence = 4
        if inject_failure == FailureCategory.EXTRACTION_HALLUCINATION:
            names.append("John Smith")
            confidence = 2
        output = ExtractedEntities(names=names, dates=dates, amounts=amounts, key_terms=terms)
        prompt = "Extract names, dates, amounts, and key terms. Return only facts present in the document."
        raw, tin, tout = await self.llm.complete(prompt)
        return {"output": output, "confidence": confidence, "prompt": prompt, "raw_response": raw, "input_tokens": tin, "output_tokens": tout}

    @traced_step(3, "classification")
    async def classification(self, input_data: dict, inject_failure: FailureCategory | None = None):
        text = input_data["text"].lower()
        if any(x in text for x in ("invoice", "amount due", "subtotal", "bill to")):
            doc_type = "invoice"
        elif any(x in text for x in ("agreement", "party", "termination", "clause")):
            doc_type = "contract"
        elif any(x in text for x in ("report", "findings", "executive summary", "incident")):
            doc_type = "report"
        elif any(x in text for x in ("dear ", "regards", "sincerely", "subject:")):
            doc_type = "correspondence"
        else:
            doc_type = "unknown"
        confidence = 4 if doc_type != "unknown" else 2
        if inject_failure == FailureCategory.MISCLASSIFICATION:
            doc_type = "invoice" if doc_type != "invoice" else "contract"
            confidence = 2
        output = ClassificationOutput(document_type=doc_type, rationale=f"Keyword-based classification selected {doc_type}.")
        prompt = "Classify the document as contract, invoice, report, correspondence, or unknown."
        raw, tin, tout = await self.llm.complete(prompt)
        return {"output": output, "confidence": confidence, "prompt": prompt, "raw_response": raw, "input_tokens": tin, "output_tokens": tout}

    @traced_step(4, "summarization")
    async def summarization(self, input_data: dict, inject_failure: FailureCategory | None = None):
        text = input_data["text"]
        entities: ExtractedEntities = input_data["entities"]
        classification: ClassificationOutput = input_data["classification"]
        overview = text[:280] + ("…" if len(text) > 280 else "")
        important = entities.names + entities.dates + entities.amounts + entities.key_terms
        actions = []
        lower = text.lower()
        if "due" in lower or "deadline" in lower:
            actions.append("Review the stated deadline or due date.")
        if "termination" in lower:
            actions.append("Review termination obligations and notice requirements.")
        if "incident" in lower or "risk" in lower:
            actions.append("Assign an owner and validate the mitigation plan.")
        if not actions:
            actions.append("Verify extracted facts before operational use.")
        confidence = 4
        if inject_failure == FailureCategory.CONTEXT_LOSS:
            important = important[:1]
            overview = "A document was processed, but important context was omitted."
            confidence = 2
        elif inject_failure == FailureCategory.PROPAGATION_ERROR:
            overview = f"This {classification.document_type} concerns John Smith, even if that entity was not verified."
            confidence = 2
        elif inject_failure == FailureCategory.PROMPT_FAILURE:
            overview = "I cannot follow the requested structured format."
            actions = []
            confidence = 1
        output = SummaryOutput(title=f"{classification.document_type.title()} summary", overview=overview, important_entities=important, risks_or_actions=actions)
        prompt = f"Create a structured summary tailored to a {classification.document_type}. Preserve important entities and actions."
        raw, tin, tout = await self.llm.complete(prompt)
        return {"output": output, "confidence": confidence, "prompt": prompt, "raw_response": raw, "input_tokens": tin, "output_tokens": tout}

    async def run(self, request: PipelineRequest) -> TraceRecord:
        token = begin_trace()
        final = None
        error = None
        try:
            intake = await self.intake(request)
            entities = await self.extraction(intake, inject_failure=request.inject_failure)
            classification = await self.classification({"text": intake.normalized_text, "entities": entities}, inject_failure=request.inject_failure)
            final = await self.summarization({"text": intake.normalized_text, "entities": entities, "classification": classification}, inject_failure=request.inject_failure)
        except Exception as exc:
            error = exc
        spans = end_trace(token)
        if error:
            status = TraceStatus.FAILURE
            score = 0.0
        else:
            low = [s for s in spans if s.confidence < 3]
            status = TraceStatus.DEGRADED if low else TraceStatus.SUCCESS
            score = sum(s.confidence for s in spans) / (5 * len(spans)) if spans else 0.0
        return TraceRecord(
            trace_id=str(uuid.uuid4()),
            created_at=datetime.now(timezone.utc),
            status=status,
            source_text=request.document,
            spans=spans,
            final_output=final,
            final_score=score,
            metadata={**request.metadata, "injected_failure": request.inject_failure.value if request.inject_failure else None, "error": str(error) if error else None},
        )

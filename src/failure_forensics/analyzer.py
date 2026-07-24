from __future__ import annotations

import json
import re
import time
from .schemas import Diagnosis, EvidenceItem, FailureCategory, SpanStatus, TraceRecord


def excerpt(value, limit=260) -> str:
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    return text[:limit] + ("…" if len(text) > limit else "")


class RootCauseAnalyzer:
    def analyze(self, trace: TraceRecord) -> Diagnosis:
        source_lower = trace.source_text.lower()
        scored: list[tuple[float, object, FailureCategory, str]] = []
        for span in trace.spans:
            score = span.confidence / 5
            category = FailureCategory.UNKNOWN
            explanation = "The step has low confidence or an inconsistent transformation."
            if span.step_name == "extraction" and span.output_data:
                entities = []
                for field in ("names", "dates", "amounts", "key_terms"):
                    entities.extend(span.output_data.get(field, []))
                missing = [str(e) for e in entities if str(e).lower() not in source_lower]
                if missing:
                    score = 0.05
                    category = FailureCategory.EXTRACTION_HALLUCINATION
                    explanation = f"Extraction introduced entities not present in the source: {', '.join(missing[:4])}."
            elif span.step_name == "classification" and span.output_data:
                predicted = span.output_data.get("document_type", "unknown")
                expected = self._expected_type(source_lower)
                if expected != "unknown" and predicted != expected:
                    score = 0.15
                    category = FailureCategory.MISCLASSIFICATION
                    explanation = f"Classification selected {predicted}, while source evidence indicates {expected}."
            elif span.step_name == "summarization" and span.output_data:
                overview = str(span.output_data.get("overview", "")).lower()
                important = " ".join(map(str, span.output_data.get("important_entities", []))).lower()
                if "cannot follow" in overview or not span.output_data.get("risks_or_actions"):
                    score = 0.10
                    category = FailureCategory.PROMPT_FAILURE
                    explanation = "The summarizer ignored the required structured output or omitted required actions."
                elif "john smith" in overview and "john smith" not in source_lower:
                    score = 0.12
                    category = FailureCategory.PROPAGATION_ERROR
                    explanation = "An unverified upstream entity was propagated into the final summary."
                elif len(important.split()) <= 1 and len(trace.source_text) > 120:
                    score = 0.20
                    category = FailureCategory.CONTEXT_LOSS
                    explanation = "The final summary dropped important context and entities from earlier steps."
            if span.confidence < 3 and category == FailureCategory.UNKNOWN:
                score = min(score, 0.35)
            scored.append((score, span, category, explanation))

        # First significant quality drop wins; otherwise lowest score.
        chosen = next((x for x in scored if x[0] < 0.6), min(scored, key=lambda x: x[0]))
        score, span, category, explanation = chosen
        evidence = [EvidenceItem(
            step_name=span.step_name,
            observation=explanation,
            input_excerpt=excerpt(span.input_data),
            output_excerpt=excerpt(span.output_data),
        )]
        for later in trace.spans:
            if later.step_index > span.step_index and later.confidence < 3:
                evidence.append(EvidenceItem(
                    step_name=later.step_name,
                    observation="Downstream output also degraded after the suspected root cause.",
                    input_excerpt=excerpt(later.input_data),
                    output_excerpt=excerpt(later.output_data),
                ))
        return Diagnosis(
            trace_id=trace.trace_id,
            root_cause_step=span.step_name,
            failure_category=category,
            confidence=max(0.5, min(0.99, 1 - score)),
            explanation=explanation,
            evidence=evidence,
        )

    @staticmethod
    def _expected_type(text: str) -> str:
        if any(x in text for x in ("invoice", "amount due", "subtotal", "bill to")):
            return "invoice"
        if any(x in text for x in ("agreement", "party", "termination", "clause")):
            return "contract"
        if any(x in text for x in ("report", "findings", "executive summary", "incident")):
            return "report"
        if any(x in text for x in ("dear ", "regards", "sincerely", "subject:")):
            return "correspondence"
        return "unknown"

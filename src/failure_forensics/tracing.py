from __future__ import annotations

import contextvars
import functools
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable
from pydantic import BaseModel
from .schemas import SpanRecord, SpanStatus
from .telemetry import tracer

_current_spans: contextvars.ContextVar[list[SpanRecord] | None] = contextvars.ContextVar("current_spans", default=None)


def serialize(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    try:
        json.dumps(value)
        return value
    except TypeError:
        return repr(value)


def begin_trace() -> contextvars.Token:
    return _current_spans.set([])


def end_trace(token: contextvars.Token) -> list[SpanRecord]:
    spans = list(_current_spans.get() or [])
    _current_spans.reset(token)
    return spans


def traced_step(step_index: int, step_name: str):
    def decorator(func: Callable[..., Awaitable[dict[str, Any]]]):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            started = datetime.now(timezone.utc)
            perf = time.perf_counter()
            input_data = serialize(kwargs.get("input_data", args[1] if len(args) > 1 else kwargs))
            prompt = kwargs.get("prompt")
            raw_response = None
            input_tokens = output_tokens = 0
            confidence = 1
            status = SpanStatus.ERROR
            error = None
            output = None
            with tracer.start_as_current_span(step_name) as otel_span:
                try:
                    result = await func(*args, **kwargs)
                    output = result["output"]
                    confidence = int(result.get("confidence", 3))
                    prompt = result.get("prompt", prompt)
                    raw_response = result.get("raw_response")
                    input_tokens = int(result.get("input_tokens", 0))
                    output_tokens = int(result.get("output_tokens", 0))
                    status = SpanStatus.HEALTHY if confidence >= 3 else SpanStatus.LOW_CONFIDENCE
                    otel_span.set_attribute("ai.step.confidence", confidence)
                    return output
                except Exception as exc:
                    error = f"{type(exc).__name__}: {exc}"
                    otel_span.record_exception(exc)
                    raise
                finally:
                    ended = datetime.now(timezone.utc)
                    record = SpanRecord(
                        span_id=str(uuid.uuid4()),
                        step_index=step_index,
                        step_name=step_name,
                        started_at=started,
                        ended_at=ended,
                        latency_ms=(time.perf_counter() - perf) * 1000,
                        status=status,
                        confidence=confidence,
                        input_data=input_data,
                        output_data=serialize(output),
                        prompt=prompt,
                        raw_response=raw_response,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        error=error,
                    )
                    spans = _current_spans.get()
                    if spans is not None:
                        spans.append(record)
        return wrapper
    return decorator

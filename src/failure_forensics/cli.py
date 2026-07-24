from __future__ import annotations
import argparse, asyncio, json
import uvicorn
from .app import service, store
from .schemas import FailureCategory, PipelineRequest
from .settings import settings

SAMPLES = [
    ("Invoice INV-1001. Bill to Acme Corp. Amount due USD 2,450.00 by 2026-08-15.", None),
    ("Agreement between Alpha Ltd and Beta LLC. Either party may terminate with 30 days notice.", FailureCategory.EXTRACTION_HALLUCINATION),
    ("Incident report: checkout latency exceeded 4 seconds. Owner: Sara Khan. Deadline 2026-08-01.", FailureCategory.MISCLASSIFICATION),
    ("Dear Operations Team, the renewal notice is attached. Regards, Ahmed Ali.", FailureCategory.CONTEXT_LOSS),
    ("Quarterly risk report. Findings show a payment reconciliation gap and audit deadline 2026-09-01.", FailureCategory.PROMPT_FAILURE),
]

async def seed_demo(count: int):
    for i in range(count):
        text, failure = SAMPLES[i % len(SAMPLES)]
        # 20% healthy, 80% rotate; for 50 docs this yields many diagnosable traces.
        injected = None if i % 5 == 0 else failure
        trace = await service.run_pipeline(PipelineRequest(document=f"{text} Demo document {i+1}.", inject_failure=injected))
        if trace.status.value != "success":
            service.diagnose(trace.trace_id)
    print(json.dumps(store.analytics(), indent=2))


def main():
    p=argparse.ArgumentParser(prog="forensics")
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("serve")
    seed=sub.add_parser("seed-demo"); seed.add_argument("--count",type=int,default=50)
    sub.add_parser("analytics")
    sub.add_parser("run-evals")
    a=p.parse_args()
    if a.command=="serve":
        uvicorn.run("failure_forensics.app:app",host=settings.host,port=settings.port,reload=False)
    elif a.command=="seed-demo":
        asyncio.run(seed_demo(a.count))
    elif a.command=="analytics":
        print(json.dumps(store.analytics(),indent=2))
    elif a.command=="run-evals":
        result=asyncio.run(service.run_eval_suite()); print(json.dumps(result,indent=2,default=str))

if __name__=="__main__": main()

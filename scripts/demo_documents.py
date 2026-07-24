DOCUMENTS = [
    {"document":"Invoice INV-4100. Bill to Contoso Ltd. Amount due USD 3,100 by 2026-08-30."},
    {"document":"Agreement between Northwind LLC and Alpine Ltd. Termination requires 45 days notice.","inject_failure":"extraction_hallucination"},
    {"document":"Incident report: API errors increased after deployment. Owner: Aisha Noor. Deadline 2026-08-12.","inject_failure":"misclassification"},
    {"document":"Dear Finance Team, please review the renewal invoice. Regards, Bilal Khan.","inject_failure":"context_loss"},
]

if __name__ == "__main__":
    import asyncio, httpx
    async def main():
        async with httpx.AsyncClient(timeout=60) as client:
            for d in DOCUMENTS:
                r=await client.post("http://localhost:8100/v1/pipeline/run",json=d)
                trace=r.json(); print(trace["trace_id"],trace["status"])
    asyncio.run(main())

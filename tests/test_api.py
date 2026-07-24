from fastapi.testclient import TestClient
from failure_forensics.app import app


def test_run_and_read_trace():
    with TestClient(app) as client:
        response=client.post("/v1/pipeline/run",json={"document":"Invoice INV-22. Amount due USD 100."})
        assert response.status_code==200
        trace_id=response.json()["trace_id"]
        detail=client.get(f"/v1/traces/{trace_id}")
        assert detail.status_code==200
        assert len(detail.json()["spans"])==4

"""API + database integration tests (FastAPI TestClient + SQLite).

Requires the full backend requirements (fastapi, sqlalchemy). Skipped automatically if missing.
"""
import os
import tempfile
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

_db_file = os.path.join(tempfile.mkdtemp(), "serpai_test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["ALLOW_PRIVATE_NETWORKS"] = "true"
os.environ["GEMINI_API_KEY"] = ""
os.environ["PAGESPEED_API_KEY"] = ""

from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import session as db_session  # noqa: E402

db_session.configure_engine(os.environ["DATABASE_URL"])
from app.main import create_app  # noqa: E402
from app.services.audit_service import manager  # noqa: E402
from tests.fakesite import FakeFetcher  # noqa: E402

SITE = FakeFetcher()


@pytest.fixture(scope="module")
def client():
    manager.fetcher_factory = lambda: SITE
    with TestClient(create_app()) as c:
        yield c


def _wait(client, audit_id, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        a = client.get(f"/api/audits/{audit_id}").json()["data"]
        if a["status"] in ("completed", "failed", "cancelled"):
            return a
        time.sleep(0.2)
    raise AssertionError("audit did not finish")


@pytest.fixture(scope="module")
def audit(client):
    r = client.post("/api/audits", json={"url": "https://example.com/", "name": "Example", "max_pages": 20, "max_depth": 3})
    assert r.status_code == 201, r.text
    a = _wait(client, r.json()["data"]["id"])
    assert a["status"] == "completed", a.get("error")
    return a


def test_health_and_settings(client):
    h = client.get("/api/health").json()
    assert h["success"] and h["data"]["database"]["ok"]
    s = client.get("/api/settings").json()["data"]
    assert s["gemini"]["configured"] is False and "api_key" not in s["gemini"]
    r = client.put("/api/settings", json={"values": {"gemini_api_key": "AIzaTESTKEY123456"}})
    assert r.json()["data"]["gemini"]["api_key_masked"].endswith("3456")
    assert "AIzaTESTKEY123456" not in r.text
    client.put("/api/settings", json={"values": {"gemini_api_key": None}})
    bad = client.put("/api/settings", json={"values": {"priority_weights": {"severity": 1, "impact": 1, "frequency": 0, "confidence": 0}}})
    assert bad.status_code == 422


def test_validation(client):
    r = client.post("/api/audits", json={"url": "ftp://bad", "max_pages": 5})
    assert r.status_code == 422 and r.json()["success"] is False
    r = client.post("/api/audits", json={"url": "example.com", "max_pages": 0})
    assert r.status_code == 422


def test_audit_results_persisted(client, audit):
    aid = audit["id"]
    assert audit["total_issues"] > 0 and audit["health_score"] is not None
    agents = client.get(f"/api/audits/{aid}/agents").json()["data"]
    assert {a["agent_code"] for a in agents} == {"A1", "A2", "A3", "A4", "A5", "A6", "A7"}
    assert all(a["status"] in ("completed", "partial", "skipped") for a in agents)
    pages = client.get(f"/api/audits/{aid}/pages").json()
    assert pages["meta"]["total"] >= 5
    detail = client.get(f"/api/pages/{pages['data'][0]['id']}").json()["data"]
    assert "features" in detail
    issues = client.get("/api/issues", params={"audit_id": aid, "severity": ["HIGH"]}).json()
    assert issues["data"] and all(i["severity"] == "HIGH" for i in issues["data"])
    full = client.get(f"/api/issues/{issues['data'][0]['id']}").json()["data"]
    assert full["priority"]["reason"] and full["explanation"]["summary"]
    dash = client.get("/api/dashboard").json()["data"]
    assert dash["completed_audits"] >= 1 and dash["total_issues"] == audit["total_issues"]
    summary = client.get(f"/api/audits/{aid}/summary").json()["data"]
    assert summary["category_severity"]
    logs = client.get(f"/api/audits/{aid}/logs").json()["data"]
    assert any(l["type"] == "stage" for l in logs)


def test_events_stream_replays(client, audit):
    with client.stream("GET", f"/api/audits/{audit['id']}/events") as r:
        body = "".join(chunk for chunk in r.iter_text())
    assert "event: snapshot" in body and "audit_completed" in body


def test_approval_patch_verify(client, audit):
    aid = audit["id"]
    recs = client.get("/api/recommendations", params={"audit_id": aid, "q": "meta description"}).json()["data"]
    rec = next(r for r in recs if r["code"] == "META_DESC_MISSING" and r["url"].endswith("/designs"))
    assert client.post(f"/api/recommendations/{rec['id']}/apply").status_code == 409  # approval required
    r = client.post(f"/api/recommendations/{rec['id']}/approve", json={"comment": "ok"}).json()["data"]
    assert r["status"] == "approved" and r["history"][-1]["action"] == "approved"
    z = client.get(f"/api/recommendations/{rec['id']}/patch")
    assert z.status_code == 200 and z.headers["content-type"] == "application/zip"
    # no integration configured -> apply fails cleanly
    assert client.post(f"/api/recommendations/{rec['id']}/apply").status_code == 409
    # simulate the owner deploying the downloaded fix, then verify
    from app.optimization.patcher import apply_operation
    status, headers, html = SITE.site["https://example.com/designs"]
    SITE.site["https://example.com/designs"] = (status, headers, apply_operation(html, rec["patch"]))
    v = client.post(f"/api/issues/{rec['issue_id']}/verify").json()["data"]
    assert v["status"] == "resolved"
    assert client.get(f"/api/issues/{rec['issue_id']}").json()["data"]["status"] == "resolved"
    opt = client.get("/api/optimizations", params={"audit_id": aid}).json()["data"]
    assert any(c["status"] == "downloaded" for c in opt["changes"])


def test_reports(client, audit):
    pdf = client.get(f"/api/reports/{audit['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    for t in ("issues", "category", "priority", "recommendations", "verification"):
        r = client.get(f"/api/reports/{audit['id']}/csv", params={"type": t})
        assert r.status_code == 200 and len(r.content) > 10


def test_evaluation_requires_annotations(client):
    d = client.post("/api/evaluation/datasets", json={"name": "Pilot"}).json()["data"]
    assert client.post("/api/evaluation/runs", json={"dataset_id": d["id"]}).status_code == 422
    assert client.get("/api/evaluation/runs").json()["data"] == []

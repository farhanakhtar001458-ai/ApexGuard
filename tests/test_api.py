"""API tests — FastAPI TestClient against the dedicated test database.

Covered: health/system, cameras CRUD, calibration validation, settings,
events listing, analytics summary, memory endpoints (when project_memory/
exists), upload rejection. Real HTTP contracts; no mocked responses.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from roadguard.server.app import app

client = TestClient(app)


# ------------------------------------------------------------------ system
def test_health_ok():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("ok", "degraded")
    assert "version" in body


def test_model_endpoint_reports_honest_status():
    r = client.get("/api/system/model")
    assert r.status_code == 200
    body = r.json()
    # weights may be absent in CI — the endpoint must say so honestly
    assert body["loaded"] in (True, False)
    assert isinstance(body["detail"], str) and body["detail"]
    assert "auto_rickshaw" in body["classes_supported"]  # platform-level support
    if body["loaded"]:
        assert len(body["classes_available_now"]) > 0
    else:
        assert body["classes_available_now"] == []


def test_settings_get_and_put():
    r = client.get("/api/settings")
    assert r.status_code == 200
    s = r.json()
    assert s["risk_weights"]["ttc"] == 50.0
    assert s["ttc_threshold_s"] == 1.5

    r2 = client.put("/api/settings", json={"ttc_threshold_s": 1.6})
    assert r2.status_code == 200
    assert r2.json()["ttc_threshold_s"] == 1.6
    # restore
    client.put("/api/settings", json={"ttc_threshold_s": 1.5})


# ------------------------------------------------------------------ cameras
def test_camera_crud():
    r = client.post("/api/cameras", json={
        "name": "API test cam", "source_type": "file",
        "source_uri": "/tmp/none.mp4", "location": "test",
        "description": "crud", "enabled": True,
    })
    assert r.status_code == 201, r.text
    cam = r.json()
    cid = cam["id"]

    r = client.get("/api/cameras")
    assert r.status_code == 200
    assert any(c["id"] == cid for c in r.json())

    r = client.put(f"/api/cameras/{cid}", json={
        "name": "renamed", "source_type": "file", "source_uri": "/tmp/x.mp4",
    })
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "renamed"

    r = client.delete(f"/api/cameras/{cid}")
    assert r.status_code == 204
    assert client.get(f"/api/cameras/{cid}").status_code == 404


def test_camera_validation_rejects_empty_name():
    r = client.post("/api/cameras", json={"name": "", "source_type": "file"})
    assert r.status_code == 422


# ------------------------------------------------------------------ calibration
VALID_POINTS = [
    {"px": 60, "py": 300, "x": 0.0, "y": 40.0},
    {"px": 440, "py": 300, "x": 40.0, "y": 40.0},
    {"px": 390, "py": 40, "x": 40.0, "y": 0.0},
    {"px": 110, "py": 40, "x": 0.0, "y": 0.0},
    {"px": 250, "py": 170, "x": 20.0, "y": 20.0},
]


def test_calibration_validate_endpoint():
    r = client.post("/api/calibration/preview", json={"name": "t", "points": VALID_POINTS})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["validation"]["status"] == "valid"
    assert body["validation"]["mean_residual_m"] < 1.0
    assert len(body["homography"]) == 3


def test_calibration_profile_requires_four_points():
    r = client.post("/api/calibration/preview",
                    json={"name": "t", "points": VALID_POINTS[:3]})
    assert r.status_code == 422


# ------------------------------------------------------------------ events / analytics
def test_events_list_pagination_shape():
    r = client.get("/api/events?page=1&page_size=5")
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"items", "total", "page", "page_size"}
    assert isinstance(body["items"], list)
    for ev in body["items"]:
        assert 0.0 <= ev["risk"]["total"] <= 100.0
        assert ev["risk"]["category"] in ("LOW", "MEDIUM", "HIGH")


def test_events_filters_do_not_500():
    assert client.get("/api/events?risk=HIGH&days=30&sort=risk&order=desc").status_code == 200
    assert client.get("/api/events?risk=BOGUS").status_code in (200, 422)


def test_analytics_summary_shape():
    r = client.get("/api/analytics/summary?days=30")
    assert r.status_code == 200
    body = r.json()
    assert {"events_total", "events_high", "avg_risk"} <= set(body)
    assert body["events_total"] >= 0


def test_analytics_series_metrics():
    for metric in ("risk_trend", "hourly", "class_dist", "ttc_dist", "pet_dist",
                   "speed_dist", "camera_compare"):
        r = client.get(f"/api/analytics/series?type={metric}&days=30")
        assert r.status_code == 200, f"{metric}: {r.status_code} {r.text[:120]}"
        body = r.json()
        assert "points" in body and body["series"] == metric


def test_csv_export():
    r = client.get("/api/export/events.csv")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"] or r.headers["content-type"].startswith("text/")
    assert r.text.splitlines()[0].startswith("event_id") or "risk" in r.text.splitlines()[0].lower()


# ------------------------------------------------------------------ analysis safety
def test_upload_missing_file_422():
    r = client.post("/api/videos/upload", files={})
    assert r.status_code in (422, 400)


def test_job_create_requires_source():
    r = client.post("/api/analysis/jobs", json={})
    assert r.status_code in (422, 400)


def test_unknown_event_404():
    r = client.get("/api/events/does-not-exist")
    assert r.status_code == 404


# ------------------------------------------------------------------ memory
@pytest.mark.skipif(
    not Path("project_memory/PROGRESS_TRACKER.md").exists(),
    reason="project_memory/ not initialised yet",
)
def test_memory_endpoints():
    r = client.get("/api/memory/overview")
    assert r.status_code == 200
    body = r.json()
    assert "overall_pct" in body and isinstance(body["modules"], list)

    r = client.get("/api/memory/consistency")
    assert r.status_code == 200
    rep = r.json()
    assert {"ok", "checks", "score"} <= set(rep)

    r = client.get("/api/memory/files")
    assert r.status_code == 200
    assert isinstance(r.json(), list)

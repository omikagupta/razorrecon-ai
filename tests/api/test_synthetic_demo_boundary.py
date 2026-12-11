import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


@pytest.mark.parametrize("environment,demo_enabled", [("development", False), ("production", True)])
def test_disabled_workspace_routes_deny_reads_and_mutations(monkeypatch, environment, demo_enabled):
    monkeypatch.setattr(settings, "app_env", environment)
    monkeypatch.setattr(settings, "enable_synthetic_demo_api", demo_enabled)

    with TestClient(app) as client:
        workspace_routes = (
            ("GET", "/dashboard/summary"),
            ("GET", "/dashboard/exception-trends"),
            ("GET", "/exceptions"),
            ("GET", "/exceptions/analytics/summary"),
            ("GET", "/exceptions/example"),
            ("GET", "/exceptions/example/investigations"),
            ("POST", "/exceptions/example/investigate"),
            ("POST", "/exceptions/example/review"),
            ("GET", "/reconciliation-runs"),
            ("GET", "/reconciliation-runs/example"),
            ("POST", "/reconciliation-runs"),
        )
        for method, route in workspace_routes:
            response = client.request(method, f"/api/v1{route}")
            expected_status = 403 if route.endswith("/review") else 401
            assert response.status_code == expected_status, (method, route, response.text)

        assert client.get("/api/v1/health/live").status_code == 200

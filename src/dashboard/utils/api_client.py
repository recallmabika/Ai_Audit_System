"""
API client for the Streamlit dashboard to communicate with the FastAPI backend.
Falls back to direct DB queries when the API is unavailable.
"""

import os
from typing import Any, Optional

import httpx

API_BASE_URL = os.getenv("API_URL", "http://localhost:8000")


class APIClient:
    """HTTP client for the FastAPI backend."""

    def __init__(self, base_url: str = None, token: str = None):
        self.base_url = base_url or API_BASE_URL
        self.token = token

    @property
    def headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    # ── Auth ─────────────────────────────────────────────────────────────
    def login(self, email: str, password: str) -> dict:
        resp = httpx.post(self._url("/api/v1/auth/login"), json={"email": email, "password": password}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        self.token = data.get("access_token")
        return data

    def get_me(self) -> dict:
        resp = httpx.get(self._url("/api/v1/auth/me"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    # ── Transactions ─────────────────────────────────────────────────────
    def get_transactions(self, params: dict = None) -> dict:
        resp = httpx.get(self._url("/api/v1/transactions/"), headers=self.headers, params=params or {}, timeout=15)
        resp.raise_for_status()
        return resp.json()

    def get_transaction_stats(self) -> dict:
        resp = httpx.get(self._url("/api/v1/transactions/stats/summary"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def upload_file(self, file_bytes: bytes, filename: str) -> dict:
        files = {"file": (filename, file_bytes)}
        headers = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        resp = httpx.post(self._url("/api/v1/transactions/upload"), headers=headers, files=files, timeout=60)
        resp.raise_for_status()
        return resp.json()

    def review_transaction(self, txn_id: str, status: str, note: str = None) -> dict:
        resp = httpx.post(
            self._url(f"/api/v1/transactions/{txn_id}/review"),
            headers=self.headers, json={"status": status, "auditor_note": note}, timeout=10,
        )
        resp.raise_for_status()
        return resp.json()

    # ── Alerts ───────────────────────────────────────────────────────────
    def get_alerts(self, params: dict = None) -> dict:
        resp = httpx.get(self._url("/api/v1/alerts/"), headers=self.headers, params=params or {}, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_alert_stats(self) -> dict:
        resp = httpx.get(self._url("/api/v1/alerts/stats"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def acknowledge_alert(self, alert_id: str) -> dict:
        resp = httpx.post(self._url(f"/api/v1/alerts/{alert_id}/acknowledge"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def resolve_alert(self, alert_id: str, note: str = None) -> dict:
        resp = httpx.post(
            self._url(f"/api/v1/alerts/{alert_id}/resolve"),
            headers=self.headers, json={"resolution_note": note}, timeout=10,
        )
        resp.raise_for_status()
        return resp.json()

    # ── Audit ────────────────────────────────────────────────────────────
    def get_audit_logs(self, params: dict = None) -> dict:
        resp = httpx.get(self._url("/api/v1/audit/logs"), headers=self.headers, params=params or {}, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_audit_checks(self, params: dict = None) -> dict:
        resp = httpx.get(self._url("/api/v1/audit/checks"), headers=self.headers, params=params or {}, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def run_audit_check(self) -> dict:
        resp = httpx.post(self._url("/api/v1/audit/checks/run"), headers=self.headers, timeout=30)
        resp.raise_for_status()
        return resp.json()

    # ── Analytics ────────────────────────────────────────────────────────
    def get_dashboard_kpis(self) -> dict:
        resp = httpx.get(self._url("/api/v1/analytics/dashboard/kpis"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_flagged_trend(self, days: int = 30) -> list:
        resp = httpx.get(self._url("/api/v1/analytics/trends/flagged"), headers=self.headers, params={"days": days}, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_volume_trend(self, days: int = 30) -> list:
        resp = httpx.get(self._url("/api/v1/analytics/trends/volume"), headers=self.headers, params={"days": days}, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_category_distribution(self) -> list:
        resp = httpx.get(self._url("/api/v1/analytics/distribution/categories"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_risk_distribution(self) -> dict:
        resp = httpx.get(self._url("/api/v1/analytics/distribution/risk"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    # ── ML Models ────────────────────────────────────────────────────────
    def get_model_status(self) -> dict:
        resp = httpx.get(self._url("/api/v1/ml/status"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def get_models(self) -> list:
        resp = httpx.get(self._url("/api/v1/ml/models"), headers=self.headers, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def train_model(self, model_type: str = "anomaly_detector", algorithm: str = None) -> dict:
        resp = httpx.post(
            self._url("/api/v1/ml/train"), headers=self.headers,
            json={"model_type": model_type, "algorithm": algorithm}, timeout=30,
        )
        resp.raise_for_status()
        return resp.json()

    # ── Users ────────────────────────────────────────────────────────────
    def get_users(self, params: dict = None) -> dict:
        resp = httpx.get(self._url("/api/v1/users/"), headers=self.headers, params=params or {}, timeout=10)
        resp.raise_for_status()
        return resp.json()

    def create_user(self, data: dict) -> dict:
        resp = httpx.post(self._url("/api/v1/users/"), headers=self.headers, json=data, timeout=10)
        resp.raise_for_status()
        return resp.json()

"""Unit tests for service layer: report builder, helpers."""

import os
import tempfile

import pytest

from src.services.report_builder import ReportBuilder
from src.dashboard.utils.helpers import (
    format_currency, format_number, format_percentage,
    risk_color, severity_color, status_emoji, time_ago,
)


class TestReportBuilder:
    def test_build_csv_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            builder = ReportBuilder(output_dir=tmpdir)
            data = [
                {"id": "1", "amount": 100, "category": "Food"},
                {"id": "2", "amount": 200, "category": "Transport"},
            ]
            path = builder.build_csv_report(data, "test_report.csv")
            assert os.path.exists(path)
            with open(path) as f:
                content = f.read()
            assert "Food" in content
            assert "Transport" in content

    def test_build_csv_empty(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            builder = ReportBuilder(output_dir=tmpdir)
            path = builder.build_csv_report([], "empty.csv")
            assert os.path.exists(path)

    def test_build_summary_report(self):
        builder = ReportBuilder()
        result = builder.build_summary_report(
            transactions=[{"is_flagged": True, "risk_score": 80}],
            alerts=[{"status": "active"}],
            stats={"total_transactions": 100, "total_amount": 50000,
                   "flagged_count": 5, "flagged_percentage": 5.0, "avg_risk_score": 22.5},
        )
        assert result["title"] == "Audit Summary Report"
        assert result["summary"]["total_transactions"] == 100
        assert len(result["top_flagged_transactions"]) == 1


class TestHelpers:
    def test_format_currency(self):
        assert format_currency(1234.56) == "$1,234.56"
        assert format_currency(-500.00) == "-$500.00"
        assert format_currency(100.00, "EUR") == "€100.00"
        assert format_currency(100.00, "GBP") == "£100.00"

    def test_format_number(self):
        assert format_number(500) == "500"
        assert format_number(1500) == "1.5K"
        assert format_number(2500000) == "2.5M"

    def test_format_percentage(self):
        assert format_percentage(5.123) == "5.1%"
        assert format_percentage(0.0) == "0.0%"

    def test_risk_color(self):
        assert risk_color("low") == "#22c55e"
        assert risk_color("critical") == "#dc2626"
        assert risk_color("unknown") == "#6b7280"

    def test_severity_color(self):
        assert severity_color("info") == "#3b82f6"
        assert severity_color("critical") == "#ef4444"

    def test_status_emoji(self):
        assert status_emoji("active") == "🔴"
        assert status_emoji("resolved") == "🟢"
        assert status_emoji("pass") == "✅"

    def test_time_ago(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        assert time_ago(now) == "just now"

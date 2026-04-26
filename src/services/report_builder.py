"""
Report generation service: creates PDF, CSV, and Excel audit reports.
"""

import csv
import io
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd


class ReportBuilder:
    """Generates downloadable audit reports in multiple formats."""

    def __init__(self, output_dir: str = "./data/reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def build_csv_report(self, data: list[dict], filename: str) -> str:
        """Generate a CSV report from transaction data."""
        filepath = self.output_dir / filename
        if not data:
            filepath.write_text("No data available")
            return str(filepath)

        with open(filepath, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)

        return str(filepath)

    def build_excel_report(self, data: list[dict], filename: str, sheet_name: str = "Audit Report") -> str:
        """Generate an Excel report with formatted data."""
        filepath = self.output_dir / filename
        df = pd.DataFrame(data)
        with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name=sheet_name, index=False)
        return str(filepath)

    def build_summary_report(
        self,
        transactions: list[dict],
        alerts: list[dict],
        stats: dict,
        title: str = "Audit Summary Report",
    ) -> dict:
        """Build a structured summary report (returned as dict for JSON/HTML)."""
        return {
            "title": title,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "summary": {
                "total_transactions": stats.get("total_transactions", 0),
                "total_amount": stats.get("total_amount", 0),
                "flagged_count": stats.get("flagged_count", 0),
                "flagged_percentage": stats.get("flagged_percentage", 0),
                "avg_risk_score": stats.get("avg_risk_score", 0),
                "active_alerts": len([a for a in alerts if a.get("status") == "active"]),
            },
            "risk_distribution": stats.get("risk_distribution", {}),
            "top_flagged_transactions": sorted(
                [t for t in transactions if t.get("is_flagged")],
                key=lambda x: x.get("risk_score", 0),
                reverse=True,
            )[:20],
            "recent_alerts": alerts[:20],
        }

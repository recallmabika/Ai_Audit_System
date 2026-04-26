"""Dashboard utility functions for formatting, dates, and display helpers."""

from datetime import datetime, timedelta, timezone
from typing import Any


def format_currency(amount: float, currency: str = "USD") -> str:
    """Format a number as currency."""
    symbols = {"USD": "$", "EUR": "€", "GBP": "£", "ZAR": "R", "ZWL": "ZWL"}
    symbol = symbols.get(currency, currency + " ")
    if amount < 0:
        return f"-{symbol}{abs(amount):,.2f}"
    return f"{symbol}{amount:,.2f}"


def format_number(n: int | float) -> str:
    """Format large numbers with K/M suffixes."""
    if abs(n) >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if abs(n) >= 1_000:
        return f"{n / 1_000:.1f}K"
    return f"{n:,.0f}"


def format_percentage(value: float) -> str:
    """Format as percentage."""
    return f"{value:.1f}%"


def time_ago(dt: datetime | str) -> str:
    """Return a human-friendly 'time ago' string."""
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    diff = now - dt
    if diff.days > 365:
        return f"{diff.days // 365}y ago"
    if diff.days > 30:
        return f"{diff.days // 30}mo ago"
    if diff.days > 0:
        return f"{diff.days}d ago"
    if diff.seconds > 3600:
        return f"{diff.seconds // 3600}h ago"
    if diff.seconds > 60:
        return f"{diff.seconds // 60}m ago"
    return "just now"


def risk_color(level: str) -> str:
    """Return a color hex for a risk level."""
    colors = {
        "low": "#22c55e",
        "medium": "#f59e0b",
        "high": "#ef4444",
        "critical": "#dc2626",
    }
    return colors.get(level, "#6b7280")


def severity_color(severity: str) -> str:
    """Return a color for alert severity."""
    colors = {
        "info": "#3b82f6",
        "warning": "#f59e0b",
        "critical": "#ef4444",
    }
    return colors.get(severity, "#6b7280")


def status_emoji(status: str) -> str:
    """Return an emoji for a status value."""
    emojis = {
        "active": "🔴",
        "acknowledged": "🟡",
        "resolved": "🟢",
        "false_positive": "⚪",
        "pending": "⏳",
        "reviewed": "👁️",
        "approved": "✅",
        "rejected": "❌",
        "pass": "✅",
        "warning": "⚠️",
        "critical": "🚨",
    }
    return emojis.get(status, "•")

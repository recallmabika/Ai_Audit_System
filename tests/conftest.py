"""Pytest fixtures for the AI Audit System tests."""

import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import pandas as pd

# Add project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Use SQLite for tests
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///test.db"
os.environ["DATABASE_URL_SYNC"] = "sqlite:///test.db"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-testing-only"


@pytest.fixture
def sample_df():
    """Sample transaction DataFrame for testing."""
    csv_path = Path(__file__).parent / "test_data" / "sample_transactions.csv"
    return pd.read_csv(csv_path)


@pytest.fixture
def sample_transactions():
    """List of sample transaction dicts."""
    return [
        {"timestamp": "2024-01-15T10:30:00Z", "amount": 125.50, "currency": "USD",
         "category": "Food & Dining", "description": "Restaurant"},
        {"timestamp": "2024-01-15T23:30:00Z", "amount": 75000.00, "currency": "USD",
         "category": "Transfers", "description": "Large wire transfer"},
        {"timestamp": "2024-01-16T02:00:00Z", "amount": 49999.00, "currency": "USD",
         "category": "Investments", "description": "Suspicious trade"},
        {"timestamp": "2024-01-16T09:00:00Z", "amount": 45.99, "currency": "USD",
         "category": "Shopping", "description": "Online purchase"},
    ]


@pytest.fixture
def large_sample_df():
    """Generate a larger DataFrame for ML testing."""
    import random
    import numpy as np

    random.seed(42)
    np.random.seed(42)
    n = 500
    categories = ["Food & Dining", "Transportation", "Shopping", "Transfers", "Income"]
    now = datetime.now(timezone.utc)

    data = {
        "timestamp": pd.date_range(end=now, periods=n, freq="h", tz=timezone.utc),
        "amount": np.random.exponential(500, n).round(2),
        "currency": ["USD"] * n,
        "category": [random.choice(categories) for _ in range(n)],
        "description": [f"Transaction {i}" for i in range(n)],
    }
    # Inject anomalies
    for i in random.sample(range(n), int(n * 0.05)):
        data["amount"][i] = round(random.uniform(50000, 200000), 2)

    return pd.DataFrame(data)

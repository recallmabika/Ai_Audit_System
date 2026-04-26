"""
Data validation: schema checks, null handling, duplicate detection, type coercion.
"""

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd


class DataValidator:
    """Validates and cleans transaction DataFrames before loading."""

    REQUIRED_COLUMNS = {"timestamp", "amount", "category"}
    OPTIONAL_COLUMNS = {"currency", "description", "external_id", "sub_category"}

    def validate(self, df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
        """
        Validate a DataFrame. Returns (clean_df, errors).
        """
        errors = []
        df = df.copy()

        # Normalize column names
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

        # Map common aliases
        aliases = {"date": "timestamp", "time": "timestamp", "amt": "amount", "cat": "category", "desc": "description"}
        df.rename(columns={k: v for k, v in aliases.items() if k in df.columns and v not in df.columns}, inplace=True)

        # Check required columns
        missing = self.REQUIRED_COLUMNS - set(df.columns)
        if missing:
            errors.append({"error": f"Missing required columns: {missing}"})
            return pd.DataFrame(), errors

        original_len = len(df)

        # Remove completely empty rows
        df.dropna(how="all", inplace=True)

        # Coerce types
        df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
        df.dropna(subset=["amount"], inplace=True)

        # Parse timestamps
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
        null_ts = df["timestamp"].isna().sum()
        if null_ts > 0:
            errors.append({"warning": f"{null_ts} rows had unparseable timestamps (dropped)"})
            df.dropna(subset=["timestamp"], inplace=True)

        # Fill missing categories
        df["category"] = df["category"].fillna("Uncategorized")

        # Fill currency
        if "currency" not in df.columns:
            df["currency"] = "USD"
        else:
            df["currency"] = df["currency"].fillna("USD")

        # Remove duplicates
        dup_count = df.duplicated(subset=["timestamp", "amount", "category", "description"], keep="first").sum()
        if dup_count > 0:
            errors.append({"warning": f"{dup_count} duplicate rows removed"})
            df.drop_duplicates(subset=["timestamp", "amount", "category", "description"], keep="first", inplace=True)

        dropped = original_len - len(df)
        if dropped > 0:
            errors.append({"info": f"{dropped} total rows dropped during validation"})

        return df.reset_index(drop=True), errors

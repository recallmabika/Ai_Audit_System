"""
ETL Pipeline: batch extraction, transformation, and loading of transaction data.
Handles CSV, Excel, and JSON files with validation and normalization.
"""

import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.ingestion.data_validator import DataValidator
from src.ingestion.normalizer import Normalizer


class ETLPipeline:
    """Orchestrates the full extract-transform-load pipeline for transaction data."""

    def __init__(self):
        self.validator = DataValidator()
        self.normalizer = Normalizer()

    def process_file(self, file_path: str | Path, file_type: str = None) -> tuple[pd.DataFrame, list[dict]]:
        """
        Process an uploaded file through the ETL pipeline.
        Returns (clean_df, errors).
        """
        file_path = Path(file_path)
        if file_type is None:
            file_type = file_path.suffix.lower().lstrip(".")

        # Extract
        df = self._extract(file_path, file_type)
        if df.empty:
            return df, [{"error": "No data extracted from file"}]

        # Validate
        df, validation_errors = self.validator.validate(df)

        # Transform / Normalize
        df = self.normalizer.normalize(df)

        return df, validation_errors

    def process_dataframe(self, df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
        """Process an already-loaded DataFrame."""
        df, errors = self.validator.validate(df)
        df = self.normalizer.normalize(df)
        return df, errors

    def _extract(self, file_path: Path, file_type: str) -> pd.DataFrame:
        """Extract data from file into a DataFrame."""
        try:
            if file_type == "csv":
                return pd.read_csv(file_path)
            elif file_type in ("xlsx", "xls"):
                return pd.read_excel(file_path)
            elif file_type == "json":
                return pd.read_json(file_path)
            else:
                raise ValueError(f"Unsupported file type: {file_type}")
        except Exception as e:
            return pd.DataFrame()

    def extract_from_bytes(self, content: bytes, file_type: str) -> pd.DataFrame:
        """Extract data from file bytes."""
        try:
            if file_type == "csv":
                return pd.read_csv(io.BytesIO(content))
            elif file_type in ("xlsx", "xls"):
                return pd.read_excel(io.BytesIO(content))
            elif file_type == "json":
                return pd.read_json(io.BytesIO(content))
            else:
                return pd.DataFrame()
        except Exception:
            return pd.DataFrame()

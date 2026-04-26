"""Unit tests for data ingestion: validation, normalization, ETL."""

import pandas as pd
import pytest

from src.ingestion.data_validator import DataValidator
from src.ingestion.normalizer import Normalizer


class TestDataValidator:
    def setup_method(self):
        self.validator = DataValidator()

    def test_valid_data_passes(self, sample_df):
        clean, errors = self.validator.validate(sample_df)
        assert len(clean) > 0
        assert "timestamp" in clean.columns
        assert "amount" in clean.columns
        assert "category" in clean.columns

    def test_missing_required_columns(self):
        df = pd.DataFrame({"foo": [1, 2], "bar": [3, 4]})
        clean, errors = self.validator.validate(df)
        assert len(clean) == 0
        assert any("Missing required columns" in str(e) for e in errors)

    def test_removes_duplicates(self):
        df = pd.DataFrame({
            "timestamp": ["2024-01-01T00:00:00Z"] * 3,
            "amount": [100.0] * 3,
            "category": ["Test"] * 3,
            "description": ["Dup"] * 3,
        })
        clean, errors = self.validator.validate(df)
        assert len(clean) == 1

    def test_coerces_amount(self):
        df = pd.DataFrame({
            "timestamp": ["2024-01-01T00:00:00Z", "2024-01-02T00:00:00Z"],
            "amount": ["100.50", "not_a_number"],
            "category": ["Test", "Test"],
        })
        clean, errors = self.validator.validate(df)
        assert len(clean) == 1
        assert clean.iloc[0]["amount"] == 100.50

    def test_column_alias_mapping(self):
        df = pd.DataFrame({
            "date": ["2024-01-01T00:00:00Z"],
            "amt": [50.0],
            "cat": ["Food"],
        })
        clean, errors = self.validator.validate(df)
        assert "timestamp" in clean.columns
        assert "amount" in clean.columns
        assert "category" in clean.columns


class TestNormalizer:
    def setup_method(self):
        self.normalizer = Normalizer()

    def test_normalizes_categories(self):
        df = pd.DataFrame({
            "category": ["food", "TRANSPORT", "grocery", "unknown_cat"],
            "amount": [10, 20, 30, 40],
        })
        result = self.normalizer.normalize(df)
        assert result.iloc[0]["category"] == "Food & Dining"
        assert result.iloc[1]["category"] == "Transportation"
        assert result.iloc[2]["category"] == "Food & Dining"

    def test_normalizes_currency(self):
        df = pd.DataFrame({
            "currency": ["usd", " eur ", "GBP"],
            "amount": [10, 20, 30],
        })
        result = self.normalizer.normalize(df)
        assert list(result["currency"]) == ["USD", "EUR", "GBP"]

    def test_rounds_amounts(self):
        df = pd.DataFrame({"amount": [10.123456, 20.999]})
        result = self.normalizer.normalize(df)
        assert result.iloc[0]["amount"] == 10.12
        assert result.iloc[1]["amount"] == 21.0

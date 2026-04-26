"""Unit tests for feature engineering."""

import numpy as np
import pandas as pd
import pytest

from src.features.feature_engineering import engineer_features, get_feature_columns


class TestFeatureEngineering:
    def test_engineer_features_creates_columns(self, large_sample_df):
        result = engineer_features(large_sample_df)
        assert "hour_of_day" in result.columns
        assert "day_of_week" in result.columns
        assert "amount_zscore_global" in result.columns
        assert "is_unusual_time" in result.columns
        assert "log_amount" in result.columns
        assert "category_encoded" in result.columns

    def test_time_features(self, large_sample_df):
        result = engineer_features(large_sample_df)
        assert result["hour_of_day"].between(0, 23).all()
        assert result["day_of_week"].between(0, 6).all()
        assert result["is_weekend"].isin([0, 1]).all()

    def test_amount_features(self, large_sample_df):
        result = engineer_features(large_sample_df)
        assert result["amount_percentile_global"].between(0, 1).all()
        assert "rolling_mean_7d" in result.columns

    def test_get_feature_columns(self, large_sample_df):
        result = engineer_features(large_sample_df)
        cols = get_feature_columns(result)
        assert len(cols) > 5
        assert "timestamp" not in cols
        assert "category" not in cols
        assert "description" not in cols

    def test_handles_single_row(self):
        df = pd.DataFrame({
            "timestamp": ["2024-01-15T10:00:00Z"],
            "amount": [100.0],
            "category": ["Test"],
            "currency": ["USD"],
        })
        result = engineer_features(df)
        assert len(result) == 1
        assert "hour_of_day" in result.columns

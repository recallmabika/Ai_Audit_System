"""
Feature engineering for financial transaction data.
Creates time-based, amount-based, categorical, and behavioral features.
"""

from typing import Optional

import numpy as np
import pandas as pd

from config.model_config import feature_config as cfg


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply full feature engineering pipeline to a transactions DataFrame.
    Expected columns: timestamp, amount, category, currency.
    Returns DataFrame with all engineered features added.
    """
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values("timestamp").reset_index(drop=True)

    df = _add_time_features(df)
    df = _add_amount_features(df)
    df = _add_behavioral_features(df)
    df = _encode_categoricals(df)
    return df


def _add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """Extract time-based features from timestamp."""
    df["hour_of_day"] = df["timestamp"].dt.hour
    df["day_of_week"] = df["timestamp"].dt.dayofweek
    df["day_of_month"] = df["timestamp"].dt.day
    df["month"] = df["timestamp"].dt.month
    df["quarter"] = df["timestamp"].dt.quarter
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["is_month_end"] = df["timestamp"].dt.is_month_end.astype(int)
    df["is_month_start"] = df["timestamp"].dt.is_month_start.astype(int)

    # Days since last transaction per category
    df["days_since_last_txn"] = (
        df.groupby("category")["timestamp"]
        .diff()
        .dt.total_seconds()
        .div(86400)
        .fillna(0)
    )

    # Transaction frequency windows
    for window_hours in cfg.frequency_windows_hours:
        col_name = f"txn_freq_{window_hours}h"
        df[col_name] = (
            df.groupby("category")["timestamp"]
            .transform(lambda x: x.rolling(f"{window_hours}h", closed="left").count())
            .fillna(0)
        )
    return df


def _add_amount_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create amount-based statistical features."""
    # Global z-score
    global_mean = df["amount"].mean()
    global_std = df["amount"].std()
    if global_std > 0:
        df["amount_zscore_global"] = (df["amount"] - global_mean) / global_std
    else:
        df["amount_zscore_global"] = 0.0

    # Per-category z-score
    cat_stats = df.groupby("category")["amount"].transform
    cat_mean = cat_stats("mean")
    cat_std = cat_stats("std").replace(0, 1)
    df["amount_zscore_category"] = (df["amount"] - cat_mean) / cat_std

    # Percentiles
    df["amount_percentile_global"] = df["amount"].rank(pct=True)

    # Rolling statistics
    for window in cfg.rolling_windows:
        df[f"rolling_mean_{window}d"] = (
            df.groupby("category")["amount"]
            .transform(lambda x: x.rolling(window, min_periods=1).mean())
        )
        df[f"rolling_std_{window}d"] = (
            df.groupby("category")["amount"]
            .transform(lambda x: x.rolling(window, min_periods=1).std().fillna(0))
        )

    # Amount to average ratio
    df["amount_to_avg_ratio"] = df["amount"] / cat_mean.replace(0, 1)

    # Log amount
    df["log_amount"] = np.log1p(df["amount"].abs())

    return df


def _add_behavioral_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create behavioral / velocity features."""
    # Unusual time flag
    df["is_unusual_time"] = (
        (df["hour_of_day"] >= cfg.unusual_hour_start) | (df["hour_of_day"] < cfg.unusual_hour_end)
    ).astype(int)

    # Rapid succession flag (multiple transactions within N minutes)
    time_diff_seconds = df.groupby("category")["timestamp"].diff().dt.total_seconds().fillna(9999)
    df["rapid_succession"] = (time_diff_seconds < cfg.rapid_succession_minutes * 60).astype(int)

    # Velocity: total amount in last 24h per category
    df["velocity_24h"] = (
        df.groupby("category")["amount"]
        .transform(lambda x: x.rolling("24h", on=df.loc[x.index, "timestamp"], closed="left").sum())
        .fillna(0)
    ) if "timestamp" in df.columns else 0

    # Is negative amount (refunds, reversals)
    df["is_negative"] = (df["amount"] < 0).astype(int)

    # Is round amount
    df["is_round_amount"] = (df["amount"] % 100 == 0).astype(int)

    return df


def _encode_categoricals(df: pd.DataFrame) -> pd.DataFrame:
    """Encode categorical features using label encoding."""
    for col in ["category", "currency"]:
        if col in df.columns:
            df[f"{col}_encoded"] = df[col].astype("category").cat.codes

    if "source" in df.columns:
        df["source_encoded"] = df["source"].astype("category").cat.codes

    return df


def get_feature_columns(df: pd.DataFrame) -> list[str]:
    """Return the list of feature columns suitable for ML models."""
    exclude = {
        "id", "user_id", "external_id", "timestamp", "description",
        "source_file", "raw_data", "ai_explanation", "auditor_note",
        "reviewed_by", "reviewed_at", "created_at", "updated_at",
        "category", "sub_category", "currency", "source",
        "risk_score", "risk_level", "anomaly_score", "fraud_probability",
        "is_flagged", "is_false_positive", "false_positive_reported_by",
        "false_positive_reported_at", "status",
    }
    feature_cols = [c for c in df.columns if c not in exclude and df[c].dtype in [np.float64, np.int64, np.int32, np.float32]]
    return feature_cols

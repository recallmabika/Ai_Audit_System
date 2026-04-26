"""
Data normalization: standardizes categories, formats, and currencies.
"""

import pandas as pd


# Standard category mappings
CATEGORY_MAP = {
    "food": "Food & Dining",
    "dining": "Food & Dining",
    "restaurant": "Food & Dining",
    "groceries": "Food & Dining",
    "grocery": "Food & Dining",
    "transport": "Transportation",
    "transportation": "Transportation",
    "travel": "Transportation",
    "uber": "Transportation",
    "taxi": "Transportation",
    "fuel": "Transportation",
    "gas": "Transportation",
    "entertainment": "Entertainment",
    "movies": "Entertainment",
    "games": "Entertainment",
    "subscription": "Subscriptions",
    "subscriptions": "Subscriptions",
    "streaming": "Subscriptions",
    "health": "Healthcare",
    "healthcare": "Healthcare",
    "medical": "Healthcare",
    "pharmacy": "Healthcare",
    "insurance": "Insurance",
    "rent": "Housing",
    "housing": "Housing",
    "mortgage": "Housing",
    "utilities": "Utilities",
    "electric": "Utilities",
    "water": "Utilities",
    "internet": "Utilities",
    "phone": "Utilities",
    "salary": "Income",
    "income": "Income",
    "payroll": "Income",
    "wages": "Income",
    "transfer": "Transfers",
    "wire": "Transfers",
    "shopping": "Shopping",
    "retail": "Shopping",
    "education": "Education",
    "tuition": "Education",
    "investment": "Investments",
    "trading": "Investments",
    "stocks": "Investments",
}


class Normalizer:
    """Standardizes transaction data formats and categories."""

    def normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply all normalizations to a DataFrame."""
        df = df.copy()
        df = self._normalize_categories(df)
        df = self._normalize_currencies(df)
        df = self._normalize_amounts(df)
        df = self._normalize_descriptions(df)
        return df

    def _normalize_categories(self, df: pd.DataFrame) -> pd.DataFrame:
        """Map categories to standard names."""
        if "category" in df.columns:
            df["category"] = df["category"].str.strip().str.lower()
            df["category"] = df["category"].map(
                lambda x: CATEGORY_MAP.get(x, x.title() if isinstance(x, str) else "Uncategorized")
            )
        return df

    def _normalize_currencies(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize currency codes to uppercase 3-letter format."""
        if "currency" in df.columns:
            df["currency"] = df["currency"].str.strip().str.upper().str[:3]
        return df

    def _normalize_amounts(self, df: pd.DataFrame) -> pd.DataFrame:
        """Round amounts to 2 decimal places."""
        if "amount" in df.columns:
            df["amount"] = df["amount"].round(2)
        return df

    def _normalize_descriptions(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean description text."""
        if "description" in df.columns:
            df["description"] = df["description"].fillna("").str.strip()
        return df

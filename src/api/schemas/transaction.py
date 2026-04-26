"""Pydantic schemas for Transaction-related API operations."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class TransactionBase(BaseModel):
    timestamp: datetime
    amount: float = Field(..., ge=-999999999.99, le=999999999.99)
    currency: str = Field(default="USD", max_length=3)
    category: str = Field(..., max_length=100)
    sub_category: Optional[str] = None
    description: Optional[str] = None
    external_id: Optional[str] = None


class TransactionCreate(TransactionBase):
    source: str = "manual"


class TransactionUpdate(BaseModel):
    amount: Optional[float] = None
    category: Optional[str] = None
    sub_category: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    auditor_note: Optional[str] = None


class TransactionResponse(TransactionBase):
    id: uuid.UUID
    user_id: uuid.UUID
    source: str
    source_file: Optional[str] = None
    risk_score: Optional[float] = None
    risk_level: Optional[str] = None
    anomaly_score: Optional[float] = None
    fraud_probability: Optional[float] = None
    ai_explanation: Optional[str] = None
    is_flagged: bool
    is_false_positive: bool
    status: str
    auditor_note: Optional[str] = None
    reviewed_by: Optional[uuid.UUID] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int


class TransactionReviewRequest(BaseModel):
    status: str = Field(..., pattern="^(approved|rejected)$")
    auditor_note: Optional[str] = None


class TransactionStatsResponse(BaseModel):
    total_transactions: int
    total_amount: float
    flagged_count: int
    flagged_percentage: float
    avg_risk_score: float
    risk_distribution: dict
    category_breakdown: dict
    recent_trend: list[dict]


class FalsePositiveRequest(BaseModel):
    reason: Optional[str] = None

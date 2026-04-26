"""Pydantic schemas for Alert-related API operations."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class AlertResponse(BaseModel):
    id: uuid.UUID
    transaction_id: uuid.UUID
    alert_type: str
    severity: str
    title: str
    description: Optional[str] = None
    status: str
    acknowledged_by: Optional[uuid.UUID] = None
    acknowledged_at: Optional[datetime] = None
    resolved_by: Optional[uuid.UUID] = None
    resolved_at: Optional[datetime] = None
    resolution_note: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertListResponse(BaseModel):
    items: list[AlertResponse]
    total: int
    page: int
    page_size: int


class AlertResolveRequest(BaseModel):
    resolution_note: Optional[str] = None


class AlertStatsResponse(BaseModel):
    total_alerts: int
    active_count: int
    acknowledged_count: int
    resolved_count: int
    false_positive_count: int
    by_severity: dict
    by_type: dict
    recent_trend: list[dict]

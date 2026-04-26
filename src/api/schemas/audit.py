"""Pydantic schemas for Audit-related API operations."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    action: str
    entity_type: Optional[str] = None
    entity_id: Optional[uuid.UUID] = None
    old_values: Optional[dict] = None
    new_values: Optional[dict] = None
    ip_address: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditLogListResponse(BaseModel):
    items: list[AuditLogResponse]
    total: int
    page: int
    page_size: int


class AuditCheckResponse(BaseModel):
    id: uuid.UUID
    check_timestamp: datetime
    transactions_checked: int
    transactions_flagged: int
    transactions_new: int
    duration_ms: int
    status: str
    triggered_by: str
    details: Optional[dict] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AuditCheckListResponse(BaseModel):
    items: list[AuditCheckResponse]
    total: int
    page: int
    page_size: int

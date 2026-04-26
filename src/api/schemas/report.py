"""Pydantic schemas for Report-related API operations."""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class ReportGenerateRequest(BaseModel):
    report_type: str = "custom"
    title: str
    description: Optional[str] = None
    date_range_start: Optional[datetime] = None
    date_range_end: Optional[datetime] = None
    filters: Optional[dict] = None
    format: str = "pdf"


class ReportResponse(BaseModel):
    id: uuid.UUID
    generated_by: uuid.UUID
    report_type: str
    title: str
    description: Optional[str] = None
    date_range_start: Optional[datetime] = None
    date_range_end: Optional[datetime] = None
    format: str
    file_path: Optional[str] = None
    is_scheduled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportListResponse(BaseModel):
    items: list[ReportResponse]
    total: int
    page: int
    page_size: int


class ScheduleReportRequest(BaseModel):
    report_type: str
    title: str
    schedule_cron: str
    format: str = "pdf"
    recipients: Optional[list[str]] = None
    filters: Optional[dict] = None


class MLModelResponse(BaseModel):
    id: uuid.UUID
    name: str
    version: str
    model_type: str
    algorithm: str
    training_data_size: int
    training_date: datetime
    accuracy: Optional[float] = None
    precision_score: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    false_positive_rate: Optional[float] = None
    is_active: bool
    is_deployed: bool
    deployed_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class TrainModelRequest(BaseModel):
    model_type: str = "anomaly_detector"
    algorithm: Optional[str] = None
    hyperparameters: Optional[dict] = None


class DashboardKPIsResponse(BaseModel):
    total_transactions: int
    total_amount: float
    flagged_transactions: int
    flagged_percentage: float
    active_alerts: int
    avg_risk_score: float
    model_accuracy: Optional[float] = None
    last_audit_status: Optional[str] = None
    transactions_today: int
    alerts_today: int

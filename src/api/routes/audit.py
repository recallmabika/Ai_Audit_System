"""Audit log and continuous audit check routes."""

import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import get_async_session
from src.api.dependencies import get_current_user, require_auditor_or_admin
from src.api.schemas.audit import AuditCheckListResponse, AuditCheckResponse, AuditLogListResponse, AuditLogResponse
from src.models import (
    AuditCheck,
    AuditCheckStatus,
    AuditCheckTrigger,
    AuditLog,
    RiskLevel,
    Transaction,
    User,
)

router = APIRouter(prefix="/api/v1/audit", tags=["Audit"])


@router.get("/logs", response_model=AuditLogListResponse)
async def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: str | None = None,
    entity_type: str | None = None,
    user_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Retrieve audit logs with filtering and pagination."""
    query = select(AuditLog)
    count_q = select(func.count(AuditLog.id))

    if action:
        query = query.where(AuditLog.action == action)
        count_q = count_q.where(AuditLog.action == action)
    if entity_type:
        query = query.where(AuditLog.entity_type == entity_type)
        count_q = count_q.where(AuditLog.entity_type == entity_type)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)
        count_q = count_q.where(AuditLog.user_id == user_id)

    total = (await db.execute(count_q)).scalar() or 0
    offset = (page - 1) * page_size
    result = await db.execute(query.order_by(AuditLog.created_at.desc()).offset(offset).limit(page_size))
    logs = result.scalars().all()

    return AuditLogListResponse(
        items=[AuditLogResponse.model_validate(l) for l in logs],
        total=total, page=page, page_size=page_size,
    )


@router.get("/checks", response_model=AuditCheckListResponse)
async def get_audit_checks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List continuous audit check results."""
    count_q = select(func.count(AuditCheck.id))
    total = (await db.execute(count_q)).scalar() or 0
    offset = (page - 1) * page_size
    result = await db.execute(
        select(AuditCheck).order_by(AuditCheck.check_timestamp.desc()).offset(offset).limit(page_size)
    )
    checks = result.scalars().all()

    return AuditCheckListResponse(
        items=[AuditCheckResponse.model_validate(c) for c in checks],
        total=total, page=page, page_size=page_size,
    )


@router.post("/checks/run", response_model=AuditCheckResponse)
async def run_manual_audit_check(
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Trigger a manual audit check across all transactions."""
    start = time.perf_counter()

    total_txn = (await db.execute(select(func.count(Transaction.id)))).scalar() or 0
    flagged = (await db.execute(
        select(func.count(Transaction.id)).where(Transaction.is_flagged == True)
    )).scalar() or 0

    high_risk = (await db.execute(
        select(func.count(Transaction.id)).where(
            Transaction.risk_level.in_([RiskLevel.HIGH, RiskLevel.CRITICAL])
        )
    )).scalar() or 0

    duration_ms = int((time.perf_counter() - start) * 1000)

    # Determine status
    if high_risk > total_txn * 0.1:
        check_status = AuditCheckStatus.CRITICAL
    elif flagged > total_txn * 0.05:
        check_status = AuditCheckStatus.WARNING
    else:
        check_status = AuditCheckStatus.PASS

    check = AuditCheck(
        transactions_checked=total_txn,
        transactions_flagged=flagged,
        transactions_new=0,
        duration_ms=duration_ms,
        status=check_status,
        triggered_by=AuditCheckTrigger.MANUAL,
        details={
            "high_risk_count": high_risk,
            "flagged_percentage": round((flagged / total_txn * 100) if total_txn > 0 else 0, 2),
        },
    )
    db.add(check)
    db.add(AuditLog(user_id=user.id, action="MANUAL_AUDIT_CHECK", entity_type="audit_check"))
    await db.commit()
    await db.refresh(check)
    return AuditCheckResponse.model_validate(check)


@router.get("/statistics")
async def audit_statistics(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get audit effectiveness metrics."""
    total_checks = (await db.execute(select(func.count(AuditCheck.id)))).scalar() or 0
    pass_checks = (await db.execute(
        select(func.count(AuditCheck.id)).where(AuditCheck.status == AuditCheckStatus.PASS)
    )).scalar() or 0
    total_logs = (await db.execute(select(func.count(AuditLog.id)))).scalar() or 0

    return {
        "total_checks": total_checks,
        "pass_rate": round((pass_checks / total_checks * 100) if total_checks > 0 else 0, 2),
        "total_audit_logs": total_logs,
    }

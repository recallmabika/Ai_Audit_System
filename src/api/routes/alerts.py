"""Alert management routes."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import get_async_session
from src.api.dependencies import get_current_user, require_auditor_or_admin
from src.api.schemas.alert import AlertListResponse, AlertResolveRequest, AlertResponse, AlertStatsResponse
from src.models import Alert, AlertSeverity, AlertStatus, AlertType, AuditLog, User

router = APIRouter(prefix="/api/v1/alerts", tags=["Alerts"])


@router.get("/", response_model=AlertListResponse)
async def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    severity: str | None = None,
    alert_type: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List alerts with pagination and filters."""
    query = select(Alert)
    count_query = select(func.count(Alert.id))

    if status_filter:
        query = query.where(Alert.status == AlertStatus(status_filter))
        count_query = count_query.where(Alert.status == AlertStatus(status_filter))
    if severity:
        query = query.where(Alert.severity == AlertSeverity(severity))
        count_query = count_query.where(Alert.severity == AlertSeverity(severity))
    if alert_type:
        query = query.where(Alert.alert_type == AlertType(alert_type))
        count_query = count_query.where(Alert.alert_type == AlertType(alert_type))

    total = (await db.execute(count_query)).scalar() or 0
    offset = (page - 1) * page_size
    result = await db.execute(query.order_by(Alert.created_at.desc()).offset(offset).limit(page_size))
    alerts = result.scalars().all()

    return AlertListResponse(
        items=[AlertResponse.model_validate(a) for a in alerts],
        total=total, page=page, page_size=page_size,
    )


@router.get("/active", response_model=AlertListResponse)
async def list_active_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List only active (unresolved) alerts."""
    query = select(Alert).where(Alert.status == AlertStatus.ACTIVE)
    count_q = select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACTIVE)
    total = (await db.execute(count_q)).scalar() or 0
    offset = (page - 1) * page_size
    result = await db.execute(query.order_by(Alert.created_at.desc()).offset(offset).limit(page_size))
    alerts = result.scalars().all()
    return AlertListResponse(
        items=[AlertResponse.model_validate(a) for a in alerts],
        total=total, page=page, page_size=page_size,
    )


@router.get("/stats", response_model=AlertStatsResponse)
async def alert_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get alert statistics."""
    total = (await db.execute(select(func.count(Alert.id)))).scalar() or 0
    active = (await db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACTIVE))).scalar() or 0
    ack = (await db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACKNOWLEDGED))).scalar() or 0
    resolved = (await db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.RESOLVED))).scalar() or 0
    fp = (await db.execute(select(func.count(Alert.id)).where(Alert.status == AlertStatus.FALSE_POSITIVE))).scalar() or 0

    sev_result = await db.execute(
        select(Alert.severity, func.count(Alert.id)).group_by(Alert.severity)
    )
    by_severity = {str(r[0].value): r[1] for r in sev_result.all()}

    type_result = await db.execute(
        select(Alert.alert_type, func.count(Alert.id)).group_by(Alert.alert_type)
    )
    by_type = {str(r[0].value): r[1] for r in type_result.all()}

    return AlertStatsResponse(
        total_alerts=total, active_count=active, acknowledged_count=ack,
        resolved_count=resolved, false_positive_count=fp,
        by_severity=by_severity, by_type=by_type, recent_trend=[],
    )


@router.get("/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get a single alert."""
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return AlertResponse.model_validate(alert)


@router.post("/{alert_id}/acknowledge")
async def acknowledge_alert(
    alert_id: uuid.UUID,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Acknowledge an alert."""
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_by = user.id
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.add(AuditLog(user_id=user.id, action="ACKNOWLEDGE_ALERT", entity_type="alert", entity_id=alert_id))
    await db.commit()
    return {"detail": "Alert acknowledged"}


@router.post("/{alert_id}/resolve")
async def resolve_alert(
    alert_id: uuid.UUID,
    body: AlertResolveRequest,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Resolve an alert."""
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = AlertStatus.RESOLVED
    alert.resolved_by = user.id
    alert.resolved_at = datetime.now(timezone.utc)
    alert.resolution_note = body.resolution_note
    db.add(AuditLog(user_id=user.id, action="RESOLVE_ALERT", entity_type="alert", entity_id=alert_id))
    await db.commit()
    return {"detail": "Alert resolved"}


@router.post("/{alert_id}/false-positive")
async def mark_alert_false_positive(
    alert_id: uuid.UUID,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Mark an alert as false positive."""
    result = await db.execute(select(Alert).where(Alert.id == alert_id))
    alert = result.scalar_one_or_none()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = AlertStatus.FALSE_POSITIVE
    alert.resolved_by = user.id
    alert.resolved_at = datetime.now(timezone.utc)
    db.add(AuditLog(user_id=user.id, action="ALERT_FALSE_POSITIVE", entity_type="alert", entity_id=alert_id))
    await db.commit()
    return {"detail": "Alert marked as false positive"}

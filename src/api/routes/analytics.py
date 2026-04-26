"""Analytics routes: KPIs, trends, distributions, heatmaps."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import get_async_session
from src.api.dependencies import get_current_user
from src.api.schemas.report import DashboardKPIsResponse
from src.models import Alert, AlertStatus, AuditCheck, MLModel, RiskLevel, Transaction, User

router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/dashboard/kpis", response_model=DashboardKPIsResponse)
async def dashboard_kpis(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get all dashboard KPIs in a single call."""
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total = (await db.execute(select(func.count(Transaction.id)))).scalar() or 0
    total_amount = float((await db.execute(select(func.sum(Transaction.amount)))).scalar() or 0)
    flagged = (await db.execute(
        select(func.count(Transaction.id)).where(Transaction.is_flagged == True)
    )).scalar() or 0

    active_alerts = (await db.execute(
        select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACTIVE)
    )).scalar() or 0

    avg_risk = float((await db.execute(
        select(func.avg(Transaction.risk_score)).where(Transaction.risk_score.isnot(None))
    )).scalar() or 0)

    # Model accuracy (latest deployed)
    model_result = await db.execute(
        select(MLModel.accuracy).where(MLModel.is_deployed == True).order_by(MLModel.deployed_at.desc()).limit(1)
    )
    model_accuracy = model_result.scalar_one_or_none()

    # Last audit check status
    audit_result = await db.execute(
        select(AuditCheck.status).order_by(AuditCheck.check_timestamp.desc()).limit(1)
    )
    last_audit = audit_result.scalar_one_or_none()

    # Today counts
    txn_today = (await db.execute(
        select(func.count(Transaction.id)).where(Transaction.created_at >= today_start)
    )).scalar() or 0

    alerts_today = (await db.execute(
        select(func.count(Alert.id)).where(Alert.created_at >= today_start)
    )).scalar() or 0

    return DashboardKPIsResponse(
        total_transactions=total,
        total_amount=total_amount,
        flagged_transactions=flagged,
        flagged_percentage=round((flagged / total * 100) if total > 0 else 0, 2),
        active_alerts=active_alerts,
        avg_risk_score=round(avg_risk, 2),
        model_accuracy=model_accuracy,
        last_audit_status=last_audit.value if last_audit else None,
        transactions_today=txn_today,
        alerts_today=alerts_today,
    )


@router.get("/trends/flagged")
async def flagged_trend(
    days: int = Query(30, ge=7, le=365),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Flagged transactions trend over time."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(
            func.date(Transaction.timestamp).label("date"),
            func.count(Transaction.id).label("total"),
            func.sum(func.cast(Transaction.is_flagged, type_=func.count(Transaction.id).type)).label("flagged"),
        )
        .where(Transaction.timestamp >= since)
        .group_by(func.date(Transaction.timestamp))
        .order_by(func.date(Transaction.timestamp))
    )
    return [{"date": str(r[0]), "total": r[1], "flagged": int(r[2] or 0)} for r in result.all()]


@router.get("/trends/volume")
async def volume_trend(
    days: int = Query(30, ge=7, le=365),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Transaction volume trend over time."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(
            func.date(Transaction.timestamp).label("date"),
            func.count(Transaction.id).label("count"),
            func.sum(Transaction.amount).label("total_amount"),
        )
        .where(Transaction.timestamp >= since)
        .group_by(func.date(Transaction.timestamp))
        .order_by(func.date(Transaction.timestamp))
    )
    return [{"date": str(r[0]), "count": r[1], "total_amount": float(r[2] or 0)} for r in result.all()]


@router.get("/distribution/categories")
async def category_distribution(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Transaction category distribution."""
    result = await db.execute(
        select(Transaction.category, func.count(Transaction.id), func.sum(Transaction.amount))
        .group_by(Transaction.category)
        .order_by(func.count(Transaction.id).desc())
    )
    return [
        {"category": r[0], "count": r[1], "total_amount": float(r[2] or 0)}
        for r in result.all()
    ]


@router.get("/distribution/risk")
async def risk_level_distribution(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Risk level distribution."""
    result = await db.execute(
        select(Transaction.risk_level, func.count(Transaction.id))
        .where(Transaction.risk_level.isnot(None))
        .group_by(Transaction.risk_level)
    )
    return {str(r[0].value): r[1] for r in result.all()}


@router.get("/heatmap/time")
async def time_heatmap(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Hourly/daily transaction heatmap data."""
    result = await db.execute(
        select(
            extract("dow", Transaction.timestamp).label("day_of_week"),
            extract("hour", Transaction.timestamp).label("hour"),
            func.count(Transaction.id).label("count"),
        )
        .group_by("day_of_week", "hour")
        .order_by("day_of_week", "hour")
    )
    return [
        {"day_of_week": int(r[0]), "hour": int(r[1]), "count": r[2]}
        for r in result.all()
    ]

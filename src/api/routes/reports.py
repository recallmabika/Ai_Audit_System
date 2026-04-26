"""Report generation and ML model management routes."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import get_async_session
from src.api.dependencies import get_current_user, require_auditor_or_admin
from src.api.schemas.report import (
    MLModelResponse,
    ReportGenerateRequest,
    ReportListResponse,
    ReportResponse,
    TrainModelRequest,
)
from src.models import AuditLog, MLModel, ModelType, Report, ReportFormat, ReportType, User

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


@router.get("/", response_model=ReportListResponse)
async def list_reports(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List generated reports."""
    count_q = select(func.count(Report.id))
    total = (await db.execute(count_q)).scalar() or 0
    offset = (page - 1) * page_size
    result = await db.execute(
        select(Report).order_by(Report.created_at.desc()).offset(offset).limit(page_size)
    )
    reports = result.scalars().all()
    return ReportListResponse(
        items=[ReportResponse.model_validate(r) for r in reports],
        total=total, page=page, page_size=page_size,
    )


@router.post("/generate", response_model=ReportResponse, status_code=201)
async def generate_report(
    body: ReportGenerateRequest,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Generate a new report (stored as metadata; file generation is async)."""
    report = Report(
        generated_by=user.id,
        report_type=ReportType(body.report_type),
        title=body.title,
        description=body.description,
        date_range_start=body.date_range_start,
        date_range_end=body.date_range_end,
        filters=body.filters,
        format=ReportFormat(body.format),
        file_path=f"data/reports/{uuid.uuid4()}.{body.format}",
    )
    db.add(report)
    db.add(AuditLog(user_id=user.id, action="GENERATE_REPORT", entity_type="report"))
    await db.commit()
    await db.refresh(report)
    return ReportResponse.model_validate(report)


@router.delete("/{report_id}")
async def delete_report(
    report_id: uuid.UUID,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Delete a report."""
    result = await db.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    await db.delete(report)
    await db.commit()
    return {"detail": "Report deleted"}


# ─── ML Models ───────────────────────────────────────────────────────────────

ml_router = APIRouter(prefix="/api/v1/ml", tags=["ML Models"])


@ml_router.get("/models", response_model=list[MLModelResponse])
async def list_models(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List all trained ML models."""
    result = await db.execute(select(MLModel).order_by(MLModel.training_date.desc()))
    models = result.scalars().all()
    return [MLModelResponse.model_validate(m) for m in models]


@ml_router.get("/status")
async def model_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get current deployed model status."""
    result = await db.execute(select(MLModel).where(MLModel.is_deployed == True))
    deployed = result.scalars().all()
    return {
        "deployed_models": [
            {
                "id": str(m.id), "name": m.name, "algorithm": m.algorithm,
                "model_type": m.model_type.value, "accuracy": m.accuracy,
                "f1_score": m.f1_score, "deployed_at": m.deployed_at.isoformat() if m.deployed_at else None,
            }
            for m in deployed
        ],
        "total_models": (await db.execute(select(func.count(MLModel.id)))).scalar() or 0,
    }


@ml_router.post("/train")
async def train_model(
    body: TrainModelRequest,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Trigger model training (returns immediately, training runs in background)."""
    # In production, this would dispatch to a Celery task
    model = MLModel(
        name=f"{body.model_type}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
        version="1.0",
        model_type=ModelType(body.model_type),
        algorithm=body.algorithm or "IsolationForest",
        hyperparameters=body.hyperparameters or {},
        training_data_size=0,
        trained_by=user.id,
    )
    db.add(model)
    db.add(AuditLog(user_id=user.id, action="TRAIN_MODEL", entity_type="ml_model"))
    await db.commit()
    await db.refresh(model)

    return {"detail": "Training started", "model_id": str(model.id), "status": "pending"}


@ml_router.post("/{model_id}/deploy")
async def deploy_model(
    model_id: uuid.UUID,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Deploy a trained model to production."""
    result = await db.execute(select(MLModel).where(MLModel.id == model_id))
    model = result.scalar_one_or_none()
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")

    # Deactivate other deployed models of same type
    others = await db.execute(
        select(MLModel).where(MLModel.model_type == model.model_type, MLModel.is_deployed == True)
    )
    for m in others.scalars().all():
        m.is_deployed = False
        m.is_active = False

    model.is_deployed = True
    model.is_active = True
    model.deployed_at = datetime.now(timezone.utc)
    model.deployed_by = user.id

    db.add(AuditLog(user_id=user.id, action="DEPLOY_MODEL", entity_type="ml_model", entity_id=model_id))
    await db.commit()
    return {"detail": "Model deployed successfully"}


@ml_router.get("/performance")
async def model_performance(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get performance metrics of deployed models."""
    result = await db.execute(select(MLModel).where(MLModel.is_deployed == True))
    deployed = result.scalars().all()
    return [
        {
            "id": str(m.id), "name": m.name, "model_type": m.model_type.value,
            "algorithm": m.algorithm, "accuracy": m.accuracy,
            "precision": m.precision_score, "recall": m.recall,
            "f1_score": m.f1_score, "false_positive_rate": m.false_positive_rate,
            "training_data_size": m.training_data_size,
        }
        for m in deployed
    ]

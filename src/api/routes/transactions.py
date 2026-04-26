"""Transaction management routes: CRUD, batch upload, review, statistics."""

import csv
import io
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import get_async_session
from src.api.dependencies import get_current_user, require_auditor_or_admin
from src.api.schemas.transaction import (
    FalsePositiveRequest,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionReviewRequest,
    TransactionStatsResponse,
    TransactionUpdate,
)
from src.models import AuditLog, RiskLevel, Transaction, TransactionSource, TransactionStatus, User

router = APIRouter(prefix="/api/v1/transactions", tags=["Transactions"])


@router.get("/", response_model=TransactionListResponse)
async def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: Optional[str] = None,
    risk_level: Optional[str] = None,
    is_flagged: Optional[bool] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    search: Optional[str] = None,
    sort_by: str = "timestamp",
    sort_order: str = "desc",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List transactions with pagination, filtering, and sorting."""
    query = select(Transaction)
    count_query = select(func.count(Transaction.id))

    # Apply filters
    filters = []
    if category:
        filters.append(Transaction.category == category)
    if risk_level:
        filters.append(Transaction.risk_level == RiskLevel(risk_level))
    if is_flagged is not None:
        filters.append(Transaction.is_flagged == is_flagged)
    if status_filter:
        filters.append(Transaction.status == TransactionStatus(status_filter))
    if min_amount is not None:
        filters.append(Transaction.amount >= min_amount)
    if max_amount is not None:
        filters.append(Transaction.amount <= max_amount)
    if date_from:
        filters.append(Transaction.timestamp >= date_from)
    if date_to:
        filters.append(Transaction.timestamp <= date_to)
    if search:
        pattern = f"%{search}%"
        filters.append(
            Transaction.description.ilike(pattern)
            | Transaction.external_id.ilike(pattern)
            | Transaction.category.ilike(pattern)
        )

    for f in filters:
        query = query.where(f)
        count_query = count_query.where(f)

    total = (await db.execute(count_query)).scalar() or 0

    # Sorting
    sort_col = getattr(Transaction, sort_by, Transaction.timestamp)
    order = sort_col.desc() if sort_order == "desc" else sort_col.asc()
    offset = (page - 1) * page_size
    result = await db.execute(query.order_by(order).offset(offset).limit(page_size))
    txns = result.scalars().all()

    return TransactionListResponse(
        items=[TransactionResponse.model_validate(t) for t in txns],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/stats/summary", response_model=TransactionStatsResponse)
async def transaction_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get transaction statistics summary."""
    total = (await db.execute(select(func.count(Transaction.id)))).scalar() or 0
    total_amount = (await db.execute(select(func.sum(Transaction.amount)))).scalar() or 0.0
    flagged = (await db.execute(
        select(func.count(Transaction.id)).where(Transaction.is_flagged == True)
    )).scalar() or 0

    avg_risk = (await db.execute(select(func.avg(Transaction.risk_score)))).scalar() or 0.0

    # Risk distribution
    risk_dist_result = await db.execute(
        select(Transaction.risk_level, func.count(Transaction.id))
        .where(Transaction.risk_level.isnot(None))
        .group_by(Transaction.risk_level)
    )
    risk_distribution = {str(row[0].value) if row[0] else "unscored": row[1] for row in risk_dist_result.all()}

    # Category breakdown
    cat_result = await db.execute(
        select(Transaction.category, func.count(Transaction.id), func.sum(Transaction.amount))
        .group_by(Transaction.category)
        .order_by(func.count(Transaction.id).desc())
        .limit(10)
    )
    category_breakdown = {
        row[0]: {"count": row[1], "total_amount": float(row[2] or 0)}
        for row in cat_result.all()
    }

    return TransactionStatsResponse(
        total_transactions=total,
        total_amount=float(total_amount),
        flagged_count=flagged,
        flagged_percentage=round((flagged / total * 100) if total > 0 else 0, 2),
        avg_risk_score=round(float(avg_risk), 2),
        risk_distribution=risk_distribution,
        category_breakdown=category_breakdown,
        recent_trend=[],
    )


@router.get("/categories")
async def list_categories(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List all distinct transaction categories."""
    result = await db.execute(
        select(Transaction.category, func.count(Transaction.id))
        .group_by(Transaction.category)
        .order_by(func.count(Transaction.id).desc())
    )
    return [{"category": row[0], "count": row[1]} for row in result.all()]


@router.get("/risk-distribution")
async def risk_distribution(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get risk level distribution."""
    result = await db.execute(
        select(Transaction.risk_level, func.count(Transaction.id))
        .where(Transaction.risk_level.isnot(None))
        .group_by(Transaction.risk_level)
    )
    return {str(row[0].value): row[1] for row in result.all()}


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get a single transaction by ID."""
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return TransactionResponse.model_validate(txn)


@router.post("/", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    body: TransactionCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Create a manual transaction entry."""
    txn = Transaction(
        user_id=user.id,
        timestamp=body.timestamp,
        amount=body.amount,
        currency=body.currency,
        category=body.category,
        sub_category=body.sub_category,
        description=body.description,
        external_id=body.external_id,
        source=TransactionSource.MANUAL,
    )
    db.add(txn)
    db.add(AuditLog(user_id=user.id, action="CREATE_TRANSACTION", entity_type="transaction"))
    await db.commit()
    await db.refresh(txn)
    return TransactionResponse.model_validate(txn)


@router.put("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: uuid.UUID,
    body: TransactionUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Update a transaction."""
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")

    update_data = body.model_dump(exclude_unset=True)
    if "status" in update_data:
        update_data["status"] = TransactionStatus(update_data["status"])
    for key, value in update_data.items():
        setattr(txn, key, value)

    db.add(AuditLog(user_id=user.id, action="UPDATE_TRANSACTION", entity_type="transaction", entity_id=transaction_id))
    await db.commit()
    await db.refresh(txn)
    return TransactionResponse.model_validate(txn)


@router.delete("/{transaction_id}")
async def delete_transaction(
    transaction_id: uuid.UUID,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Delete a transaction."""
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")

    await db.delete(txn)
    db.add(AuditLog(user_id=user.id, action="DELETE_TRANSACTION", entity_type="transaction", entity_id=transaction_id))
    await db.commit()
    return {"detail": "Transaction deleted"}


@router.post("/upload")
async def upload_transactions(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Upload transactions from CSV or Excel file."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    ext = file.filename.rsplit(".", 1)[-1].lower()
    content = await file.read()

    transactions_created = 0
    errors = []

    if ext == "csv":
        try:
            text = content.decode("utf-8")
            reader = csv.DictReader(io.StringIO(text))
            for idx, row in enumerate(reader):
                try:
                    txn = Transaction(
                        user_id=user.id,
                        timestamp=datetime.fromisoformat(row.get("timestamp", row.get("date", ""))),
                        amount=float(row.get("amount", 0)),
                        currency=row.get("currency", "USD"),
                        category=row.get("category", "Uncategorized"),
                        sub_category=row.get("sub_category"),
                        description=row.get("description", ""),
                        external_id=row.get("external_id", row.get("id", "")),
                        source=TransactionSource.CSV_UPLOAD,
                        source_file=file.filename,
                        raw_data=dict(row),
                    )
                    db.add(txn)
                    transactions_created += 1
                except Exception as e:
                    errors.append({"row": idx + 1, "error": str(e)})
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to parse CSV: {str(e)}")

    elif ext in ("xlsx", "xls"):
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(content))
            ws = wb.active
            headers = [cell.value for cell in ws[1]]
            for idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
                try:
                    row_dict = dict(zip(headers, row))
                    ts = row_dict.get("timestamp") or row_dict.get("date")
                    if isinstance(ts, str):
                        ts = datetime.fromisoformat(ts)
                    elif not isinstance(ts, datetime):
                        ts = datetime.now(timezone.utc)

                    txn = Transaction(
                        user_id=user.id,
                        timestamp=ts,
                        amount=float(row_dict.get("amount", 0)),
                        currency=str(row_dict.get("currency", "USD")),
                        category=str(row_dict.get("category", "Uncategorized")),
                        sub_category=str(row_dict.get("sub_category", "")) or None,
                        description=str(row_dict.get("description", "")) or None,
                        external_id=str(row_dict.get("external_id", "")) or None,
                        source=TransactionSource.EXCEL_UPLOAD,
                        source_file=file.filename,
                        raw_data={k: str(v) for k, v in row_dict.items() if v is not None},
                    )
                    db.add(txn)
                    transactions_created += 1
                except Exception as e:
                    errors.append({"row": idx, "error": str(e)})
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to parse Excel: {str(e)}")
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use CSV or XLSX.")

    db.add(AuditLog(
        user_id=user.id,
        action="UPLOAD_TRANSACTIONS",
        entity_type="transaction",
        new_values={"file": file.filename, "count": transactions_created},
    ))
    await db.commit()

    return {
        "detail": f"Uploaded {transactions_created} transactions",
        "created": transactions_created,
        "errors": errors[:20],  # Limit error output
    }


@router.post("/{transaction_id}/review")
async def review_transaction(
    transaction_id: uuid.UUID,
    body: TransactionReviewRequest,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Add an auditor review to a transaction."""
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")

    txn.status = TransactionStatus(body.status)
    txn.reviewed_by = user.id
    txn.reviewed_at = datetime.now(timezone.utc)
    if body.auditor_note:
        txn.auditor_note = body.auditor_note

    db.add(AuditLog(
        user_id=user.id,
        action="REVIEW_TRANSACTION",
        entity_type="transaction",
        entity_id=transaction_id,
        new_values={"status": body.status, "note": body.auditor_note},
    ))
    await db.commit()
    return {"detail": "Transaction reviewed"}


@router.post("/{transaction_id}/false-positive")
async def mark_false_positive(
    transaction_id: uuid.UUID,
    body: FalsePositiveRequest,
    user: User = Depends(require_auditor_or_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Mark a flagged transaction as false positive."""
    result = await db.execute(select(Transaction).where(Transaction.id == transaction_id))
    txn = result.scalar_one_or_none()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")

    txn.is_false_positive = True
    txn.false_positive_reported_by = user.id
    txn.false_positive_reported_at = datetime.now(timezone.utc)
    if body.reason:
        txn.auditor_note = body.reason

    db.add(AuditLog(user_id=user.id, action="MARK_FALSE_POSITIVE", entity_type="transaction", entity_id=transaction_id))
    await db.commit()
    return {"detail": "Marked as false positive"}


@router.get("/export")
async def export_transactions(
    format: str = Query("csv", pattern="^(csv|json)$"),
    category: Optional[str] = None,
    risk_level: Optional[str] = None,
    is_flagged: Optional[bool] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Export filtered transactions as CSV or JSON."""
    query = select(Transaction)
    if category:
        query = query.where(Transaction.category == category)
    if risk_level:
        query = query.where(Transaction.risk_level == RiskLevel(risk_level))
    if is_flagged is not None:
        query = query.where(Transaction.is_flagged == is_flagged)

    result = await db.execute(query.order_by(Transaction.timestamp.desc()).limit(10000))
    txns = result.scalars().all()

    if format == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["id", "timestamp", "amount", "currency", "category", "risk_score", "risk_level", "is_flagged", "status"])
        for t in txns:
            writer.writerow([
                str(t.id), t.timestamp.isoformat(), float(t.amount), t.currency,
                t.category, t.risk_score, t.risk_level.value if t.risk_level else "",
                t.is_flagged, t.status.value,
            ])
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=transactions_export.csv"},
        )

    # JSON
    import json
    data = [
        {
            "id": str(t.id), "timestamp": t.timestamp.isoformat(),
            "amount": float(t.amount), "currency": t.currency,
            "category": t.category, "risk_score": t.risk_score,
            "risk_level": t.risk_level.value if t.risk_level else None,
            "is_flagged": t.is_flagged, "status": t.status.value,
        }
        for t in txns
    ]
    return StreamingResponse(
        iter([json.dumps(data, indent=2)]),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=transactions_export.json"},
    )

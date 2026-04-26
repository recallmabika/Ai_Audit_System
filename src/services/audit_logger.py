"""
Audit logging service: writes a complete audit trail to the database
for every significant action in the system.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from src.models import AuditLog


class AuditLogger:
    """Writes immutable audit log entries for all system actions."""

    def __init__(self, db: Session):
        self.db = db

    def log(
        self,
        action: str,
        user_id: Optional[uuid.UUID] = None,
        entity_type: Optional[str] = None,
        entity_id: Optional[uuid.UUID] = None,
        old_values: Optional[dict] = None,
        new_values: Optional[dict] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Create an audit log entry."""
        entry = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_values=old_values,
            new_values=new_values,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.db.add(entry)
        return entry

    def log_login(self, user_id: uuid.UUID, ip: str = None, ua: str = None) -> AuditLog:
        return self.log("LOGIN", user_id=user_id, entity_type="user", entity_id=user_id, ip_address=ip, user_agent=ua)

    def log_logout(self, user_id: uuid.UUID) -> AuditLog:
        return self.log("LOGOUT", user_id=user_id, entity_type="user", entity_id=user_id)

    def log_upload(self, user_id: uuid.UUID, filename: str, count: int) -> AuditLog:
        return self.log(
            "UPLOAD_TRANSACTIONS", user_id=user_id, entity_type="transaction",
            new_values={"filename": filename, "count": count},
        )

    def log_review(self, user_id: uuid.UUID, txn_id: uuid.UUID, status: str, note: str = None) -> AuditLog:
        return self.log(
            "REVIEW_TRANSACTION", user_id=user_id, entity_type="transaction",
            entity_id=txn_id, new_values={"status": status, "note": note},
        )

    def log_model_training(self, user_id: uuid.UUID, model_type: str, metrics: dict) -> AuditLog:
        return self.log(
            "TRAIN_MODEL", user_id=user_id, entity_type="ml_model",
            new_values={"model_type": model_type, "metrics": metrics},
        )

    def log_model_deployment(self, user_id: uuid.UUID, model_id: uuid.UUID) -> AuditLog:
        return self.log("DEPLOY_MODEL", user_id=user_id, entity_type="ml_model", entity_id=model_id)

    def log_system_event(self, action: str, details: dict = None) -> AuditLog:
        return self.log(action, entity_type="system", new_values=details)

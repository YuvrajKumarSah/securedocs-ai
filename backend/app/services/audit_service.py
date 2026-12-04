from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def record_audit_event(
    db: Session,
    action: str,
    user_id: int | None = None,
    resource: str | None = None,
    details: str | None = None,
) -> None:
    """
    Record a security event.

    Never pass passwords, JWTs, API keys, or document contents
    in the details field.
    """

    try:
        event = AuditLog(
            user_id=user_id,
            action=action,
            resource=resource,
            details=details,
        )

        db.add(event)
        db.commit()

    except Exception:
        db.rollback()

        # Audit failure must not leave the current transaction broken.
        # Avoid logging sensitive event details here.
        raise
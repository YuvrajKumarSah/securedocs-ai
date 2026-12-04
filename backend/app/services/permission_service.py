
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.document_permission import DocumentPermission
from app.models.user import User


from app.services.audit_service import record_audit_event

def has_document_permission(
    db: Session,
    user: User,
    document: Document,
    required_permission: str
) -> bool:

    if required_permission not in {"read", "write", "delete"}:
        raise ValueError("Invalid permission type.")

    # Admin has complete access.
    if user.role and user.role.name == "Admin":
        return True

    # Document owner has complete access.
    if document.uploaded_by == user.id:
        return True

    # Permission hierarchy.
    allowed_permissions = {
        "read": {"read", "write", "delete"},
        "write": {"write", "delete"},
        "delete": {"delete"}
    }

    permitted_values = allowed_permissions[required_permission]

    permission = db.query(DocumentPermission).filter(
        DocumentPermission.document_id == document.id,
        DocumentPermission.permission.in_(permitted_values),
        (
            (DocumentPermission.user_id == user.id)
            |
            (DocumentPermission.role_id == user.role_id)
        )
    ).first()

    return permission is not None


def require_document_permission(
    db: Session,
    user: User,
    document: Document,
    required_permission: str
):
    if not has_document_permission(
        db=db,
        user=user,
        document=document,
        required_permission=required_permission
    ):
        record_audit_event(
            db=db,
            action="access_denied",
            user_id=user.id,
            resource=f"document:{document.id}",
            details="User attempted to access a document without permission.",
    )

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this document."
    )

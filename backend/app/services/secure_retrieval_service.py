
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.user import User
from app.services.permission_service import has_document_permission


def get_allowed_document_ids(
    db: Session,
    user: User,
) -> list[int]:
    """
    Return document IDs the authenticated user can read.

    Access is determined by the existing permission service:
    - Admin
    - Document owner
    - User-specific read/write/delete permission
    - Role-based read/write/delete permission
    """

    documents = db.query(Document).all()

    allowed_document_ids = []

    for document in documents:
        if has_document_permission(
            db=db,
            user=user,
            document=document,
            required_permission="read",
        ):
            allowed_document_ids.append(document.id)

    return allowed_document_ids

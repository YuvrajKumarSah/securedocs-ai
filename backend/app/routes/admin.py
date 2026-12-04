
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db

from app.models.user import User
from app.models.role import Role
from app.models.document import Document
from app.models.document_permission import DocumentPermission

from app.models.audit_log import AuditLog

from app.routes.auth import get_current_user

from app.schemas.admin import (
    RoleAssignmentRequest,
    DocumentPermissionCreate
)

from sqlalchemy import func

router = APIRouter(
    prefix="/admin",
    tags=["Administration"]
)


def require_admin(
    current_user: User = Depends(get_current_user)
):
    if current_user.role is None or current_user.role.name != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required."
        )

    return current_user


@router.post("/users/{user_id}/role")
def assign_user_role(
    user_id: int,
    request: RoleAssignmentRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found."
        )

    role = db.query(Role).filter(
        Role.name == request.role_name
    ).first()

    if role is None:
        raise HTTPException(
            status_code=404,
            detail="Role not found. Run seed_roles.py."
        )

    user.role_id = role.id
    db.commit()
    db.refresh(user)

    return {
        "message": "User role updated successfully.",
        "user_id": user.id,
        "email": user.email,
        "role": role.name
    }


@router.post("/documents/{document_id}/permissions")
def grant_document_permission(
    document_id: int,
    request: DocumentPermissionCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    if request.user_id is not None:
        target = db.query(User).filter(
            User.id == request.user_id
        ).first()

        if target is None:
            raise HTTPException(
                status_code=404,
                detail="Target user not found."
            )

    if request.role_id is not None:
        target = db.query(Role).filter(
            Role.id == request.role_id
        ).first()

        if target is None:
            raise HTTPException(
                status_code=404,
                detail="Target role not found."
            )

    filters = [
        DocumentPermission.document_id == document_id
    ]

    if request.user_id is not None:
        filters.append(
            DocumentPermission.user_id == request.user_id
        )
    else:
        filters.append(
            DocumentPermission.role_id == request.role_id
        )

    existing = db.query(DocumentPermission).filter(
        *filters
    ).first()

    if existing:
        existing.permission = request.permission
        permission = existing
    else:
        permission = DocumentPermission(
            document_id=document_id,
            user_id=request.user_id,
            role_id=request.role_id,
            permission=request.permission
        )
        db.add(permission)

    
    try:
        target_type = (
            "user" if request.user_id is not None else "role"
        )

        target_id = (
            request.user_id
            if request.user_id is not None
            else request.role_id
        )

        db.add(
            AuditLog(
                user_id=admin.id,
                action="permission_granted",
                resource=f"document:{document_id}",
                details=(
                    f"Granted {request.permission} permission "
                    f"to {target_type}:{target_id}."
                ),
            )
        )

        db.commit()
        db.refresh(permission)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Permission conflicts with an existing record."
        )


    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Permission conflicts with an existing record."
        )

    return {
        "message": "Document permission saved successfully.",
        "permission_id": permission.id,
        "document_id": document_id,
        "user_id": permission.user_id,
        "role_id": permission.role_id,
        "permission": permission.permission
    }


@router.get("/documents/{document_id}/permissions")
def get_document_permissions(
    document_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    document = db.query(Document).filter(
        Document.id == document_id
    ).first()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    permissions = db.query(DocumentPermission).filter(
        DocumentPermission.document_id == document_id
    ).all()

    return {
        "document_id": document_id,
        "permissions": [
            {
                "id": item.id,
                "user_id": item.user_id,
                "role_id": item.role_id,
                "permission": item.permission
            }
            for item in permissions
        ]
    }


@router.delete(
    "/documents/{document_id}/permissions/{permission_id}"
)
def revoke_document_permission(
    document_id: int,
    permission_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    permission = db.query(DocumentPermission).filter(
        DocumentPermission.id == permission_id,
        DocumentPermission.document_id == document_id
    ).first()

    
    if permission is None:
        raise HTTPException(
            status_code=404,
            detail="Permission not found."
        )

    # Capture permission details before deleting it
    target_type = (
        "user" if permission.user_id is not None else "role"
    )

    target_id = (
        permission.user_id
        if permission.user_id is not None
        else permission.role_id
    )

    permission_level = permission.permission

    # Record the audit event
    db.add(
        AuditLog(
            user_id=admin.id,
            action="permission_revoked",
            resource=f"document:{document_id}",
            details=(
                f"Revoked {permission_level} permission "
                f"from {target_type}:{target_id} "
                f"(permission ID: {permission_id})."
            ),
        )
    )

    # Delete permission and commit both operations together
    db.delete(permission)
    db.commit()


    return {
        "message": "Document permission revoked successfully."
    }




@router.get("/dashboard/stats")
def get_admin_dashboard_stats(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    total_users = db.query(func.count(User.id)).scalar() or 0

    active_users = db.query(func.count(User.id)).filter(
        User.is_active == 1
    ).scalar() or 0

    total_documents = db.query(
        func.count(Document.id)
    ).scalar() or 0

    status_rows = db.query(
        Document.processing_status,
        func.count(Document.id)
    ).group_by(
        Document.processing_status
    ).all()

    document_status_counts = {
        status_name: count
        for status_name, count in status_rows
    }

    return {
        "total_users": total_users,
        "active_users": active_users,
        "total_documents": total_documents,
        "document_status_counts": document_status_counts
    }


@router.get("/users")
def get_admin_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    users = db.query(User).order_by(User.id.desc()).all()

    return {
        "users": [
            {
                "id": user.id,
                "full_name": user.full_name,
                "email": user.email,
                "role_id": user.role_id,
                "role_name": user.role.name if user.role else None,
                "is_active": bool(user.is_active),
                "created_at": user.created_at
            }
            for user in users
        ]
    }


@router.get("/roles")
def get_admin_roles(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    roles = db.query(Role).order_by(Role.id.asc()).all()

    return {
        "roles": [
            {
                "id": role.id,
                "name": role.name
            }
            for role in roles
        ]
    }

@router.get("/documents")
def get_admin_documents(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    documents = db.query(Document).order_by(
        Document.created_at.desc()
    ).all()

    return {
        "documents": [
            {
                "id": document.id,
                "title": document.title,
                "file_name": document.file_name,
                "file_type": document.file_type,
                "file_size": document.file_size,
                "uploaded_by": document.uploaded_by,
                "uploader_name": (
                    document.uploader.full_name
                    if document.uploader else None
                ),
                "created_at": document.created_at,
                "processing_status": document.processing_status
            }
            for document in documents
        ]
    }
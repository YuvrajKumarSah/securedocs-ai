
from sqlalchemy import (
    Column,
    Integer,
    String,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint
)
from sqlalchemy.orm import relationship

from app.database import Base


class DocumentPermission(Base):
    __tablename__ = "document_permissions"

    id = Column(Integer, primary_key=True, index=True)

    document_id = Column(
        Integer,
        ForeignKey("documents.id"),
        nullable=False
    )

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    role_id = Column(
        Integer,
        ForeignKey("roles.id"),
        nullable=True
    )

    permission = Column(
        String(20),
        nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "(user_id IS NOT NULL AND role_id IS NULL) OR "
            "(user_id IS NULL AND role_id IS NOT NULL)",
            name="check_permission_target"
        ),
        CheckConstraint(
            "permission IN ('read', 'write', 'delete')",
            name="check_permission_type"
        ),
        UniqueConstraint(
            "document_id",
            "user_id",
            name="unique_document_user_permission"
        ),
        UniqueConstraint(
            "document_id",
            "role_id",
            name="unique_document_role_permission"
        )
    )

    document = relationship(
        "Document",
        back_populates="permissions"
    )

    user = relationship(
        "User",
        back_populates="document_permissions"
    )

    role = relationship(
        "Role",
        back_populates="document_permissions"
    )

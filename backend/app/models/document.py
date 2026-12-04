
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)

    title = Column(String(255), nullable=False)

    file_name = Column(String(255), nullable=False)

    file_path = Column(String(500), nullable=False)

    file_type = Column(String(100), nullable=True)

    file_size = Column(Integer, nullable=True)

    processing_status = Column(
    String(30),
    nullable=False,
    default="uploaded",
    server_default="uploaded"
    )

    uploaded_by = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    uploader = relationship(
        "User",
        back_populates="documents"
    )

    permissions = relationship(
        "DocumentPermission",
        back_populates="document"
    )

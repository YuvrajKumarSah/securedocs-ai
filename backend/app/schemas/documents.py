
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class DocumentUploadResponse(BaseModel):
    id: int
    title: str
    file_name: str
    file_type: str | None
    file_size: int | None
    uploaded_by: int
    created_at: datetime | None
    processing_status: str

    model_config = ConfigDict(from_attributes=True)

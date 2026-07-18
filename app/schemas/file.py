import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.file import FileStatus


class FileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    content_type: str
    status: FileStatus
    error_message: str | None
    created_at: datetime

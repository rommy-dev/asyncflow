from typing import Any

from pydantic import BaseModel, ConfigDict

from app.models.job import JobStatus


class JobResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: JobStatus
    result: dict[str, Any] | None
    error: str | None

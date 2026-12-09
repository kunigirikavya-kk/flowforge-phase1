from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

class WorkflowCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = None

class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=150)
    description: str | None = None
    status: str | None = Field(default=None, pattern="^(draft|active|paused)$")

class WorkflowRead(BaseModel):
    id: int
    name: str
    description: str | None
    status: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

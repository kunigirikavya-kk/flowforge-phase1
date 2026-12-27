from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WorkflowCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = None
    graph_json: dict | None = None
    category: str | None = None
    tags: list[str] | None = None

class WorkflowUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=150)
    description: str | None = None
    status: str | None = Field(default=None, pattern="^(draft|active|paused|archived)$")
    graph_json: dict | None = None
    category: str | None = None
    tags: list[str] | None = None

class WorkflowRead(BaseModel):
    id: int
    name: str
    description: str | None
    status: str
    graph_json: dict
    category: str | None = None
    tags: list[str]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

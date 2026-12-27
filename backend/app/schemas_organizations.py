from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class OrganizationRead(BaseModel):
    id: int
    name: str
    slug: str
    created_at: datetime
    model_config = {"from_attributes": True}
class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
class InvitationCreate(BaseModel):
    email: EmailStr
    role: str = Field(pattern="^(admin|manager|employee)$")
class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
class DepartmentUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
class DepartmentRead(BaseModel):
    id: int
    organization_id: int
    name: str
    created_at: datetime
    model_config = {"from_attributes": True}

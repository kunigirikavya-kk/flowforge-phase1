from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.database import get_db
from app.models import Department, User
from app.schemas_organizations import DepartmentCreate, DepartmentRead, DepartmentUpdate

router = APIRouter(prefix="/departments", tags=["Departments"])

@router.get("", response_model=list[DepartmentRead])
def list_departments(
    user: User = Depends(require_roles("admin", "manager", "employee")),
    db: Session = Depends(get_db),
):
    if user.organization_id is None:
        return []
    return db.scalars(select(Department).where(
        Department.organization_id == user.organization_id
    ).order_by(Department.name)).all()

@router.post("", response_model=DepartmentRead, status_code=201)
def create_department(
    payload: DepartmentCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(Department).where(
        Department.organization_id == user.organization_id,
        Department.name == payload.name,
    ))
    if existing:
        raise HTTPException(409, "Department already exists")
    department = Department(organization_id=user.organization_id, name=payload.name)
    db.add(department)
    db.commit()
    db.refresh(department)
    return department

@router.patch("/{department_id}", response_model=DepartmentRead)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    department = db.get(Department, department_id)
    if department is None or department.organization_id != user.organization_id:
        raise HTTPException(404, "Department not found")
    department.name = payload.name
    db.commit()
    db.refresh(department)
    return department

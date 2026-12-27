from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.database import get_db
from app.models import OrganizationMembership, User
from app.schemas_auth import UserRead

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("", response_model=list[UserRead])
def list_users(
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    if user.organization_id is None:
        return []
    return db.scalars(select(User).where(User.organization_id == user.organization_id).order_by(User.full_name)).all()

@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None or target.organization_id != user.organization_id:
        raise HTTPException(404, "User not found")
    if user.role not in ("admin", "manager") and target.id != user.id:
        raise HTTPException(403, "Insufficient permissions")
    return target

@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: int,
    payload: dict,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None or target.organization_id != user.organization_id:
        raise HTTPException(404, "User not found")
    allowed = {"full_name", "department_id", "is_active"}
    for key, value in payload.items():
        if key in allowed:
            setattr(target, key, value)
    db.commit()
    db.refresh(target)
    return target

@router.patch("/{user_id}/role", response_model=UserRead)
def change_role(
    user_id: int,
    payload: dict,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    role = payload.get("role")
    if role not in ("admin", "manager", "employee"):
        raise HTTPException(422, "Role must be admin, manager or employee")
    target = db.get(User, user_id)
    if target is None or target.organization_id != user.organization_id:
        raise HTTPException(404, "User not found")
    target.role = role
    membership = db.scalar(select(OrganizationMembership).where(
        OrganizationMembership.organization_id == user.organization_id,
        OrganizationMembership.user_id == target.id,
    ))
    if membership:
        membership.role = role
    db.commit()
    db.refresh(target)
    return target

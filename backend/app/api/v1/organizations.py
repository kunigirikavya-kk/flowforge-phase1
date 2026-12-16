from datetime import datetime, timedelta, timezone
import re
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Organization, OrganizationMembership, Invitation, User
from app.schemas_organizations import OrganizationRead, OrganizationCreate, InvitationCreate
from app.api.dependencies import get_current_user, require_roles
from app.core.security import random_token, token_hash

router = APIRouter(prefix="/organizations", tags=["Organizations"])

@router.get("", response_model=list[OrganizationRead])
def list_organizations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.organization_id is None:
        return []
    return db.scalars(select(Organization).where(Organization.id == user.organization_id)).all()

@router.post("", response_model=OrganizationRead, status_code=201)
def create_organization(payload: OrganizationCreate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    raise HTTPException(409, "Organization already exists for this workspace")

@router.post("/{organization_id}/invitations")
def invite(
    organization_id: int,
    payload: InvitationCreate,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if organization_id != user.organization_id:
        raise HTTPException(404, "Organization not found")
    token = random_token()
    invitation = Invitation(
        organization_id=organization_id,
        email=payload.email.lower(),
        role=payload.role,
        token_hash=token_hash(token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )
    db.add(invitation)
    db.commit()
    return {"detail": "Invitation created", "invite_token": token}

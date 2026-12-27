from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, EmailStr, Field, field_validator, model_validator

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


def strip_text(value):
    return value.strip() if isinstance(value, str) else value


def validate_password(value: str) -> str:
    # Preserve whitespace in passwords; only reject all-whitespace passwords.
    if not value.strip():
        raise ValueError("Password must not consist only of whitespace")
    return value


Name = Annotated[str, Field(min_length=2, max_length=150), BeforeValidator(strip_text)]
NewPassword = Annotated[str, Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)]
ExistingPassword = Annotated[str, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)]


class EmailRequest(BaseModel):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value):
        if isinstance(value, str):
            value = value.strip()
            if len(value) > 254 or any(char.isspace() or char in "<>" for char in value):
                raise ValueError("Enter a valid email address")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        if len(value) > 254:
            raise ValueError("Email address is too long")
        return value.lower()


class AccountEmailRequest(EmailRequest):
    # Sign-in/reset look up an existing account, rather than create a new
    # mailbox identity. Support internal demo domains such as .local while
    # still requiring a syntactically plausible email and an exact DB match.
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$")


class RegisterRequest(EmailRequest):
    full_name: Name
    password: NewPassword
    # organization_name is required for a brand-new workspace, but optional when
    # the user is redeeming an invitation (the invitation owns the organization).
    organization_name: Name | None = None
    invite_token: str | None = None

    @field_validator("password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        return validate_password(value)

    @model_validator(mode="after")
    def require_organization_or_invitation(self):
        if not self.invite_token and not self.organization_name:
            raise ValueError("Organization name is required unless accepting an invitation")
        return self


class LoginRequest(AccountEmailRequest):
    # Do not apply the new registration minimum to existing accounts.
    password: ExistingPassword


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserRead(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    organization_id: int | None
    department_id: int | None
    created_at: datetime
    model_config = {"from_attributes": True}


class ForgotPasswordRequest(AccountEmailRequest):
    pass


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    new_password: NewPassword

    @field_validator("new_password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        return validate_password(value)


class ChangePasswordRequest(BaseModel):
    current_password: ExistingPassword
    new_password: NewPassword

    @field_validator("new_password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        return validate_password(value)

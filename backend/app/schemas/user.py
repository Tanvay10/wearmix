from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from app.schemas.email import EmailAddress
from app.schemas.text import SingleLineName, SingleLineText, flatten_control_characters, is_blank
from app.utils.locale import DEFAULT_LOCALE

DISPLAY_NAME_MAX_LENGTH = 100
AVATAR_URL_MAX_LENGTH = 500

DisplayName = Annotated[SingleLineName, Field(min_length=1, max_length=DISPLAY_NAME_MAX_LENGTH)]
Latitude = Annotated[Decimal, Field(ge=-90, le=90)]
Longitude = Annotated[Decimal, Field(ge=-180, le=180)]
PlaceName = Annotated[SingleLineText, Field(max_length=100)]


# The IdP owns this name and a refusal would lock the user out on every login, so it is flattened
# and cut to the column width instead of being refused.
def fit_idp_display_name(value: object) -> object:
    flattened = flatten_control_characters(value)
    if not isinstance(flattened, str):
        return flattened
    fitted = flattened[:DISPLAY_NAME_MAX_LENGTH].rstrip()
    return "" if is_blank(fitted) else fitted


# A cut URL would point nowhere, and refusing would lock the user out, so an avatar URL wider
# than the column is dropped.
def _drop_overlong_avatar_url(value: object) -> object:
    if isinstance(value, str) and len(value) > AVATAR_URL_MAX_LENGTH:
        return None
    return value


class UserBase(BaseModel):
    # Plain str because responses must not fail on a detached account's reserved-TLD address.
    email: str
    display_name: str = Field(..., min_length=1, max_length=DISPLAY_NAME_MAX_LENGTH)
    avatar_url: str | None = None
    timezone: str = Field(default="UTC", max_length=50)
    locale: str = Field(default=DEFAULT_LOCALE, max_length=10)
    location_lat: Latitude | None = None
    location_lon: Longitude | None = None
    # Plain str so that a place stored before line breaks were refused still reads back.
    location_name: str | None = Field(None, max_length=100)


class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    external_id: str | None
    family_id: UUID | None = None
    role: str
    is_active: bool
    onboarding_completed: bool
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class RegisterRequest(BaseModel):
    email: EmailAddress
    password: str = Field(..., min_length=8, max_length=128)
    referral_code: str | None = Field(default=None, max_length=16)
    display_name: Annotated[str, BeforeValidator(fit_idp_display_name)] = ""

    @model_validator(mode="after")
    def _name_or_email_local_part(self) -> "RegisterRequest":
        if is_blank(self.display_name):
            self.display_name = str(self.email).split("@")[0]
        return self


class LoginRequest(BaseModel):
    email: EmailAddress
    password: str = Field(..., min_length=1, max_length=128)


class RegisterResponse(BaseModel):
    email: str
    display_name: str
    verification_required: bool = True


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=512)


class VerifyEmailResponse(BaseModel):
    verified: bool = True
    email: str


class ResendVerificationRequest(BaseModel):
    email: EmailAddress


class ForgotPasswordRequest(BaseModel):
    email: EmailAddress


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=1, max_length=512)
    password: str = Field(..., min_length=8, max_length=128)


class AuthTokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    is_new_user: bool
    onboarding_completed: bool
    access_token: str = Field(..., description="JWT token for API authentication")


class SessionUser(BaseModel):
    id: UUID
    external_id: str | None
    email: str
    display_name: str
    family_id: UUID | None = None
    role: str


class AuthStatusResponse(BaseModel):
    configured: bool
    mode: str
    error: str | None = None
    error_code: str | None = None


class AuthConfigResponse(BaseModel):
    beta_registration_enabled: bool = False

"""Email/password authentication: register, login, session.

The only sign-in method. Access tokens are identity-bound JWTs minted by
`create_access_token` and verified by `app.utils.auth.get_current_user`.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, Request, status

from app.config import get_settings
from app.database import DbSession
from app.models.user import User
from app.schemas.auth import IDENTITY_TOKEN
from app.schemas.user import (
    AuthConfigResponse,
    AuthStatusResponse,
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    UserResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.services.ai_quota import (
    attribute_referral,
    credit_referral_on_verification,
    get_or_create_referral_code,
    quota_status,
)
from app.services.scan_credits import referral_stats
from app.services.beta import consume_invitation_for_new_user
from app.services.email_verification import (
    issue_verification_token,
    send_verification_email,
    verify_email_token,
)
from app.services.password_reset import (
    issue_reset_token,
    reset_password_with_token,
    send_reset_email,
)
from app.services.user_service import UserEmailConflictError, UserService
from app.utils.auth import get_current_user
from app.utils.errors import CodedHTTPException, http_error
from app.utils.rate_limit import rate_limit_by_ip

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def create_access_token(
    user_id: UUID, identity_id: UUID, expires_delta: timedelta | None = None
) -> str:
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(days=7))
    to_encode = {
        "sub": str(user_id),
        "iid": str(identity_id),
        "sub_type": IDENTITY_TOKEN,
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(to_encode, settings.secret_key, algorithm="HS256")


@router.get("/config", response_model=AuthConfigResponse)
async def get_auth_config() -> AuthConfigResponse:
    return AuthConfigResponse(
        beta_registration_enabled=settings.beta_registration_enabled
    )


@router.get("/status", response_model=AuthStatusResponse)
async def auth_status() -> AuthStatusResponse:
    return AuthStatusResponse(configured=True, mode="password")


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    request: Request,
    payload: RegisterRequest,
    db: DbSession,
) -> RegisterResponse:
    await rate_limit_by_ip(request, "auth_register", 10, 60)
    service = UserService(db)
    try:
        user, _identity_id = await service.register_with_password(
            str(payload.email), payload.password, payload.display_name.strip()
        )
    except UserEmailConflictError as e:
        raise http_error(status.HTTP_409_CONFLICT, e, "EMAIL_IN_USE") from None
    # Private beta: a new account must redeem a reserved invitation (claimed
    # first via POST /beta/claim with the same email) in this transaction.
    # A friend referral code doubles as an invitation, so referral-link
    # signups need no separate beta token.
    if settings.beta_registration_enabled:
        await consume_invitation_for_new_user(db, user, payload.referral_code)
    # Friend referral: link the referrer now; they are credited only once this
    # account verifies its email (see verify_email below).
    await attribute_referral(db, user, payload.referral_code)
    # Accounts start unverified: login stays blocked until the emailed link is
    # redeemed. Sending happens after the row exists; an SMTP failure never
    # fails registration (the user can request a fresh link).
    token = await issue_verification_token(db, user)
    await send_verification_email(user, token)
    return RegisterResponse(
        email=user.email,
        display_name=user.display_name,
        verification_required=True,
    )


@router.post("/verify-email", response_model=VerifyEmailResponse)
async def verify_email(
    request: Request,
    payload: VerifyEmailRequest,
    db: DbSession,
) -> VerifyEmailResponse:
    await rate_limit_by_ip(request, "auth_verify_email", 20, 60)
    user = await verify_email_token(db, payload.token)
    # A verified friend signup is what earns the referrer more AI uses.
    await credit_referral_on_verification(db, user)
    return VerifyEmailResponse(verified=True, email=user.email)


@router.post("/resend-verification")
async def resend_verification(
    request: Request,
    payload: ResendVerificationRequest,
    db: DbSession,
) -> dict:
    await rate_limit_by_ip(request, "auth_resend_verification", 5, 60)
    # Generic response either way: never reveal whether the email has an account.
    user = await UserService(db).get_by_email(str(payload.email).strip().lower())
    if user is not None and not user.email_verified and user.password_hash:
        token = await issue_verification_token(db, user)
        await send_verification_email(user, token)
    return {"sent": True}


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    request: Request,
    payload: LoginRequest,
    db: DbSession,
) -> AuthTokenResponse:
    await rate_limit_by_ip(request, "auth_login", 10, 60)
    result = await UserService(db).authenticate_password(str(payload.email), payload.password)
    if result is None:
        raise CodedHTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "INVALID_CREDENTIALS",
            "Invalid email or password",
        )
    user, identity_id = result
    if not user.email_verified:
        raise CodedHTTPException(
            status.HTTP_403_FORBIDDEN,
            "EMAIL_NOT_VERIFIED",
            "Please verify your email address before signing in. Check your inbox for the verification link.",
        )
    return AuthTokenResponse(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_new_user=False,
        onboarding_completed=user.onboarding_completed,
        access_token=create_access_token(user.id, identity_id),
    )


@router.post("/forgot-password")
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    db: DbSession,
) -> dict:
    await rate_limit_by_ip(request, "auth_forgot_password", 5, 60)
    # Generic response either way: never reveal whether the email has an account.
    user = await UserService(db).get_by_email(str(payload.email).strip().lower())
    if user is not None and user.password_hash:
        token = await issue_reset_token(db, user)
        await send_reset_email(user, token)
    return {"sent": True}


@router.post("/reset-password")
async def reset_password(
    request: Request,
    payload: ResetPasswordRequest,
    db: DbSession,
) -> dict:
    await rate_limit_by_ip(request, "auth_reset_password", 20, 60)
    user = await reset_password_with_token(db, payload.token, payload.password)
    # Proving inbox control via the reset link also verifies the address; a
    # referred signup earns its credit here if it had not verified before.
    await credit_referral_on_verification(db, user)
    return {"reset": True}


@router.get("/referral")
async def get_referral_status(
    current_user: Annotated[User, Depends(get_current_user)],
    db: DbSession,
) -> dict:
    code = await get_or_create_referral_code(db, current_user)
    status = await quota_status(db, current_user)
    scan_stats = await referral_stats(db, current_user)
    return {
        "code": code,
        "link": settings.app_link(f"/signup?ref={code}"),
        "friends_invited": status.friends_invited,
        "ai_uses_used": status.used,
        "ai_uses_allowance": status.allowance,
        "ai_uses_remaining": status.remaining,
        "unlimited": status.unlimited,
        "successful_this_month": scan_stats["successful_this_month"],
        "monthly_limit": scan_stats["monthly_limit"],
        "total_scans_earned": scan_stats["total_scans_earned"],
        "referral_balance": scan_stats["referral_balance"],
        "history": scan_stats["history"],
    }


@router.get("/session", response_model=UserResponse)
async def get_session(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    return UserResponse.model_validate(current_user)

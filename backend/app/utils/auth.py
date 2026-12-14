from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.database import DbSession
from app.models.user import User
from app.schemas.auth import AuthSession, TokenPayload
from app.services.user_service import UserService
from app.utils.errors import CodedHTTPException

settings = get_settings()

bearer_scheme = HTTPBearer(auto_error=False)
BEARER_CHALLENGE = {"WWW-Authenticate": "Bearer"}


def decode_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=["HS256"],
            options={"verify_exp": True},
        )
        return TokenPayload(**payload)
    except jwt.PyJWTError:
        raise CodedHTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "AUTH_TOKEN_INVALID",
            "Invalid or expired token",
            headers=BEARER_CHALLENGE,
        ) from None
    except Exception:
        raise CodedHTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "AUTH_TOKEN_INVALID",
            "Invalid or expired token",
            headers=BEARER_CHALLENGE,
        ) from None


async def get_current_user_optional(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User | None:
    if not credentials:
        return None
    try:
        token_data = decode_token(credentials.credentials)
        user = await UserService(db).get_by_token(token_data)
    except HTTPException:
        return None
    if user is None or not user.is_active:
        return None
    return user


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User:
    user = None
    if credentials:
        token_data = decode_token(credentials.credentials)
        user = await UserService(db).get_by_token(token_data)

    if not user:
        raise CodedHTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "NOT_AUTHENTICATED",
            "Not authenticated",
            headers=BEARER_CHALLENGE,
        )
    if not user.is_active:
        raise CodedHTTPException(
            status.HTTP_403_FORBIDDEN, "ACCOUNT_INACTIVE", "User account is inactive"
        )
    return user


async def get_current_session(
    user: Annotated[User, Depends(get_current_user)],
) -> AuthSession:
    return AuthSession(
        user_id=user.id,
        external_id=user.external_id,
        email=user.email,
        display_name=user.display_name,
        family_id=user.family_id,
        role=user.role,
    )


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentUserOptional = Annotated[User | None, Depends(get_current_user_optional)]
CurrentSession = Annotated[AuthSession, Depends(get_current_session)]
WriteUser = CurrentUser

"""User accounts: email/password sign-in and token-bound identity lookup."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Select, exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.identity import UserIdentity
from app.models.user import User
from app.schemas.auth import IDENTITY_TOKEN, TokenPayload
from app.schemas.email import normalise_email
from app.services.password_auth import hash_password, verify_password
from app.utils.errors import Coded

PASSWORD_PROVIDER = "password"
EMAIL_IN_USE = "Email already in use by another account."
LEGACY = "legacy"
# Pre-identity tokens name the frozen external_id subject and are accepted only
# while the user still holds that subject as a legacy/oidc/dev identity.
LEGACY_CLAIMING_PROVIDERS = frozenset({"oidc", "dev"})


class UserEmailConflictError(Coded, Exception):
    code = "EMAIL_IN_USE"


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: UUID) -> User | None:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_token(self, token: TokenPayload) -> User | None:
        if token.sub_type == IDENTITY_TOKEN:
            try:
                user_id, identity_id = UUID(token.sub), UUID(token.iid or "")
            except ValueError:
                return None
            # Bound to the identity row, so replacing or deleting that identity ends the token.
            query = (
                select(User)
                .join(
                    UserIdentity,
                    (UserIdentity.id == identity_id) & (UserIdentity.user_id == User.id),
                )
                .where(User.id == user_id)
            )
        elif token.sub_type is None:
            # Minted before identities existed, with the user's external_id as sub.
            query = select(User).where(
                User.external_id == token.sub,
                exists().where(
                    UserIdentity.user_id == User.id,
                    UserIdentity.subject == token.sub,
                    UserIdentity.provider.in_((LEGACY, *LEGACY_CLAIMING_PROVIDERS)),
                ),
            )
        else:
            return None
        return await self._fetch_current(query.options(selectinload(User.preferences)))

    async def get_by_identity(self, provider: str, subject: str) -> User | None:
        return await self._fetch_current(
            select(User)
            .join(UserIdentity, UserIdentity.user_id == User.id)
            .where(UserIdentity.provider == provider, UserIdentity.subject == subject)
        )

    async def get_by_email(self, email: str) -> User | None:
        return await self._fetch_current(select(User).where(User.email == email))

    async def holds_identity(self, user_id: UUID, provider: str, subject: str) -> bool:
        return await self._identity_id(user_id, provider, subject) is not None

    async def _identity_id(self, user_id: UUID, provider: str, subject: str) -> UUID | None:
        return await self.db.scalar(
            select(UserIdentity.id).where(
                UserIdentity.user_id == user_id,
                UserIdentity.provider == provider,
                UserIdentity.subject == subject,
            )
        )

    async def _fetch_current(self, query: Select) -> User | None:
        result = await self.db.execute(query.execution_options(populate_existing=True))
        return result.scalar_one_or_none()

    async def register_with_password(
        self, email: str, password: str, display_name: str
    ) -> tuple[User, UUID]:
        """Create a password account plus its identity. Caller commits."""
        email = normalise_email(email)
        if await self.get_by_email(email) is not None:
            raise UserEmailConflictError(EMAIL_IN_USE)
        user = User(
            email=email,
            password_hash=hash_password(password),
            display_name=display_name or email.split("@")[0],
            email_verified=False,
            last_login_at=datetime.now(UTC),
        )
        try:
            async with self.db.begin_nested():
                self.db.add(user)
                await self.db.flush()
                identity = UserIdentity(
                    user_id=user.id, provider=PASSWORD_PROVIDER, subject=email
                )
                self.db.add(identity)
                await self.db.flush()
        except IntegrityError:
            raise UserEmailConflictError(EMAIL_IN_USE) from None
        return user, identity.id

    async def authenticate_password(
        self, email: str, password: str
    ) -> tuple[User, UUID] | None:
        """Verify email + password. Returns (user, identity_id) or None."""
        email = normalise_email(email)
        user = await self.get_by_email(email)
        stored = user.password_hash if user else None
        verified = verify_password(password, stored)
        if user is None or not verified or not user.is_active:
            return None
        identity_id = await self._identity_id(user.id, PASSWORD_PROVIDER, email)
        if identity_id is None:
            identity = UserIdentity(user_id=user.id, provider=PASSWORD_PROVIDER, subject=email)
            self.db.add(identity)
            await self.db.flush()
            identity_id = identity.id
        user.last_login_at = datetime.now(UTC)
        await self.db.flush()
        return user, identity_id

    async def update_last_login(self, user: User) -> None:
        user.last_login_at = datetime.now(UTC)
        await self.db.flush()

    async def complete_onboarding(self, user: User) -> None:
        user.onboarding_completed = True
        await self.db.flush()

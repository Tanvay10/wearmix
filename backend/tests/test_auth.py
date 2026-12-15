from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy import delete, inspect, select, update

from app.api.auth import create_access_token
from app.config import get_settings
from app.models import User, UserIdentity
from app.models.email_verification import EmailVerificationToken
from app.schemas.auth import IDENTITY_TOKEN
from app.services.user_service import UserService
from app.utils.auth import decode_token, get_current_session
from tests.identity_helpers import (
    add_users_with_identities,
    legacy_token,
    user_of_subject,
)

USER_ID, IDENTITY_ID = uuid4(), uuid4()


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token(**claims) -> str:
    now = datetime.utcnow()
    return jwt.encode(
        {"exp": now + timedelta(days=1), "iat": now, **claims},
        get_settings().secret_key,
        algorithm="HS256",
    )


class TestJWTToken:
    @pytest.mark.parametrize(
        ("mint", "expected"),
        [
            pytest.param(
                lambda: create_access_token(USER_ID, IDENTITY_ID),
                (str(USER_ID), str(IDENTITY_ID), IDENTITY_TOKEN),
                id="identity",
            ),
            pytest.param(
                lambda: legacy_token("legacy-sub"), ("legacy-sub", None, None), id="legacy"
            ),
        ],
    )
    def test_decode_valid_token(self, mint, expected):
        payload = decode_token(mint())
        assert (payload.sub, payload.iid, payload.sub_type) == expected

    def test_decode_expired_token(self):
        token = create_access_token(USER_ID, IDENTITY_ID, expires_delta=timedelta(hours=-1))

        with pytest.raises(HTTPException) as exc_info:
            decode_token(token)
        assert exc_info.value.status_code == 401


class TestAuthConfig:
    @pytest.mark.asyncio
    async def test_get_auth_config(self, client: AsyncClient):
        response = await client.get("/api/v1/auth/config")
        assert response.status_code == 200
        data = response.json()
        assert data == {"beta_registration_enabled": False}

    @pytest.mark.asyncio
    async def test_auth_status(self, client: AsyncClient):
        response = await client.get("/api/v1/auth/status")
        assert response.status_code == 200
        assert response.json()["mode"] == "password"
        assert response.json()["configured"] is True


class TestPasswordAuth:
    """Email/password registration with email verification, then login."""

    @staticmethod
    def _capture_tokens(monkeypatch) -> dict:
        captured = {}

        async def fake_send(user, token):
            captured["token"] = token
            captured["email"] = user.email
            return True

        monkeypatch.setattr("app.api.auth.send_verification_email", fake_send)
        return captured

    @pytest.mark.asyncio
    async def test_register_requires_verification_then_login_works(
        self, client: AsyncClient, db_session, monkeypatch
    ):
        captured = self._capture_tokens(monkeypatch)
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "New.Person@Example.COM",
                "password": "correct-horse-1",
                "display_name": "New Person",
            },
        )
        assert response.status_code == 201
        body = response.json()
        assert body["email"] == "new.person@example.com"
        assert body["verification_required"] is True
        assert "access_token" not in body
        assert captured["email"] == "new.person@example.com"
        assert captured["token"]

        identity = await db_session.scalar(
            select(UserIdentity).where(UserIdentity.subject == "new.person@example.com")
        )
        assert identity is not None and identity.provider == "password"

        # Login is blocked until the emailed link is redeemed.
        blocked = await client.post(
            "/api/v1/auth/login",
            json={"email": "new.person@example.com", "password": "correct-horse-1"},
        )
        assert blocked.status_code == 403
        assert blocked.json()["error_code"] == "EMAIL_NOT_VERIFIED"

        verified = await client.post(
            "/api/v1/auth/verify-email", json={"token": captured["token"]}
        )
        assert verified.status_code == 200
        assert verified.json() == {"verified": True, "email": "new.person@example.com"}

        # The token is single-use.
        again = await client.post("/api/v1/auth/verify-email", json={"token": captured["token"]})
        assert again.status_code == 400
        assert again.json()["error_code"] == "INVALID_VERIFICATION_TOKEN"

        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "new.person@example.com", "password": "correct-horse-1"},
        )
        assert login.status_code == 200
        session = await client.get(
            "/api/v1/auth/session", headers=_bearer(login.json()["access_token"])
        )
        assert session.status_code == 200
        assert session.json()["email"] == "new.person@example.com"

    @pytest.mark.asyncio
    async def test_expired_verification_token_is_refused(self, client: AsyncClient, db_session, monkeypatch):
        captured = self._capture_tokens(monkeypatch)
        registered = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"expire-{uuid4()}@example.com",
                "password": "correct-horse-1",
                "display_name": "E",
            },
        )
        assert registered.status_code == 201
        await db_session.execute(
            update(EmailVerificationToken).values(expires_at=datetime.now(UTC) - timedelta(hours=1))
        )
        await db_session.commit()

        response = await client.post(
            "/api/v1/auth/verify-email", json={"token": captured["token"]}
        )
        assert response.status_code == 400
        assert response.json()["error_code"] == "VERIFICATION_TOKEN_EXPIRED"

    @pytest.mark.asyncio
    async def test_resend_verification_is_generic_and_issues_a_fresh_token(
        self, client: AsyncClient, monkeypatch
    ):
        captured = self._capture_tokens(monkeypatch)
        await client.post(
            "/api/v1/auth/register",
            json={"email": "resend@example.com", "password": "correct-horse-1", "display_name": "R"},
        )
        first_token = captured["token"]

        unknown = await client.post(
            "/api/v1/auth/resend-verification", json={"email": "ghost@example.com"}
        )
        assert unknown.status_code == 200
        assert unknown.json() == {"sent": True}
        assert captured["token"] == first_token  # nothing issued for the unknown email

        resent = await client.post(
            "/api/v1/auth/resend-verification", json={"email": "resend@example.com"}
        )
        assert resent.status_code == 200
        assert captured["token"] != first_token

        # The superseded token no longer works; the fresh one does.
        old = await client.post("/api/v1/auth/verify-email", json={"token": first_token})
        assert old.status_code == 400
        fresh = await client.post("/api/v1/auth/verify-email", json={"token": captured["token"]})
        assert fresh.status_code == 200

    @pytest.mark.asyncio
    async def test_register_duplicate_email_is_refused(self, client: AsyncClient, monkeypatch):
        self._capture_tokens(monkeypatch)
        payload = {
            "email": "dup@example.com",
            "password": "correct-horse-1",
            "display_name": "Dup",
        }
        assert (await client.post("/api/v1/auth/register", json=payload)).status_code == 201
        second = await client.post("/api/v1/auth/register", json=payload)
        assert second.status_code == 409
        assert second.json()["error_code"] == "EMAIL_IN_USE"

    @pytest.mark.asyncio
    async def test_register_rejects_short_password(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": "short@example.com", "password": "short", "display_name": "S"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_forgot_and_reset_password_flow(self, client: AsyncClient, monkeypatch):
        captured = {}

        async def fake_send(user, token):
            captured["token"] = token
            return True

        monkeypatch.setattr("app.api.auth.send_reset_email", fake_send)

        await client.post(
            "/api/v1/auth/register",
            json={"email": "reset-me@example.com", "password": "correct-horse-1", "display_name": "R"},
        )

        # Unknown email: same generic response, no token issued.
        unknown = await client.post(
            "/api/v1/auth/forgot-password", json={"email": "ghost-reset@example.com"}
        )
        assert unknown.status_code == 200
        assert unknown.json() == {"sent": True}
        assert "token" not in captured

        forgot = await client.post(
            "/api/v1/auth/forgot-password", json={"email": "reset-me@example.com"}
        )
        assert forgot.status_code == 200
        assert captured["token"]

        # Redeeming the reset link sets a new password (and verifies the email).
        reset = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": captured["token"], "password": "brand-new-password-2"},
        )
        assert reset.status_code == 200

        # Token is single-use.
        again = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": captured["token"], "password": "another-password-3"},
        )
        assert again.status_code == 400
        assert again.json()["error_code"] == "INVALID_RESET_TOKEN"

        # Old password rejected, new password works (email now verified).
        old_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "reset-me@example.com", "password": "correct-horse-1"},
        )
        assert old_login.status_code == 401
        new_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "reset-me@example.com", "password": "brand-new-password-2"},
        )
        assert new_login.status_code == 200

    @pytest.mark.asyncio
    async def test_login_wrong_password_and_unknown_email(self, client: AsyncClient, monkeypatch):
        captured = self._capture_tokens(monkeypatch)
        await client.post(
            "/api/v1/auth/register",
            json={"email": "login@example.com", "password": "correct-horse-1", "display_name": "Login"},
        )
        await client.post("/api/v1/auth/verify-email", json={"token": captured["token"]})

        wrong = await client.post(
            "/api/v1/auth/login",
            json={"email": "login@example.com", "password": "wrong-password"},
        )
        assert wrong.status_code == 401
        assert wrong.json()["error_code"] == "INVALID_CREDENTIALS"

        unknown = await client.post(
            "/api/v1/auth/login",
            json={"email": "ghost2@example.com", "password": "correct-horse-1"},
        )
        assert unknown.status_code == 401
        assert unknown.json()["error_code"] == "INVALID_CREDENTIALS"


class TestProtectedRoutes:
    """Tests for authentication requirement on protected routes."""

    @pytest.mark.asyncio
    async def test_unauthenticated_request_fails(self, client: AsyncClient):
        """Test that unauthenticated requests to protected routes fail."""
        response = await client.get("/api/v1/users/me")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_invalid_token_fails(self, client: AsyncClient):
        """Test that invalid token is rejected."""
        response = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": "Bearer invalid-token"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    @pytest.mark.parametrize("kind", ["identity", "legacy"])
    async def test_valid_token_succeeds(self, client: AsyncClient, test_user, auth_headers, kind):
        if kind != "identity":
            auth_headers = _bearer(legacy_token(test_user.external_id))
        response = await client.get("/api/v1/users/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user.email

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("is_active", "expected"),
        [
            pytest.param(True, (200, 404), id="active-reaches-the-file-lookup"),
            pytest.param(False, (403, 401), id="inactive-is-refused-everywhere"),
        ],
    )
    async def test_deactivated_account_token_is_refused_on_every_route(
        self, client: AsyncClient, db_session, test_user, auth_headers, is_active, expected
    ):
        test_user.is_active = is_active
        await db_session.commit()

        me = await client.get("/api/v1/users/me", headers=auth_headers)
        image = await client.get(f"/api/v1/images/{test_user.id}/missing.jpg", headers=auth_headers)

        assert (me.status_code, image.status_code) == expected

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "mint",
        [
            pytest.param(
                lambda user, own, other: legacy_token(f"nobody-{uuid4()}"), id="unknown-legacy-sub"
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=str(user.id), iid=str(own.id), sub_type="session"
                ),
                id="unknown-sub-type",
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=other.subject, iid=str(other.id), sub_type=IDENTITY_TOKEN
                ),
                id="identity-sub-is-an-external-id",
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=str(user.id), iid=str(other.id), sub_type=IDENTITY_TOKEN
                ),
                id="identity-of-another-user",
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=str(user.id), iid="not-a-uuid", sub_type=IDENTITY_TOKEN
                ),
                id="unparsable-iid",
            ),
            pytest.param(
                lambda user, own, other: _token(sub=str(user.id), sub_type=IDENTITY_TOKEN),
                id="missing-iid",
            ),
        ],
    )
    async def test_token_not_bound_to_the_user_is_refused(
        self, client: AsyncClient, db_session, test_user, test_user_identity, mint
    ):
        other = User(
            external_id=f"other-{uuid4()}", email=f"other-{uuid4()}@example.com", display_name="O"
        )
        (other_identity,) = await add_users_with_identities(db_session, other)
        await db_session.commit()

        response = await client.get(
            "/api/v1/users/me", headers=_bearer(mint(test_user, test_user_identity, other_identity))
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_replaced_identity_token_is_refused(
        self, client: AsyncClient, db_session, test_user, auth_headers
    ):
        # Tokens are bound to the identity row id: replacing it (new row, new id)
        # ends the old token; a token minted for the new row works.
        await db_session.execute(
            delete(UserIdentity).where(UserIdentity.user_id == test_user.id)
        )
        await db_session.commit()
        new_identity = UserIdentity(
            user_id=test_user.id, provider="password", subject=test_user.email
        )
        db_session.add(new_identity)
        await db_session.commit()

        old = await client.get("/api/v1/users/me", headers=auth_headers)
        new_token = create_access_token(test_user.id, new_identity.id)
        new = await client.get("/api/v1/users/me", headers=_bearer(new_token))
        assert (old.status_code, new.status_code) == (401, 200)

    @pytest.mark.asyncio
    async def test_revoked_identity_stays_revoked(
        self, client: AsyncClient, db_session, test_user
    ):
        subject = test_user.external_id
        token = legacy_token(subject)
        await db_session.execute(
            delete(UserIdentity).where(
                UserIdentity.user_id == test_user.id, UserIdentity.subject == subject
            )
        )
        await db_session.execute(
            update(User)
            .where(User.id == test_user.id, User.external_id == subject)
            .values(external_id=None)
        )
        await db_session.commit()

        assert (await client.get("/api/v1/users/me", headers=_bearer(token))).status_code == 401

    @pytest.mark.asyncio
    @pytest.mark.parametrize("kind", ["identity", "legacy"])
    async def test_valid_token_succeeds(self, client: AsyncClient, test_user, auth_headers, kind):
        if kind != "identity":
            auth_headers = _bearer(legacy_token(test_user.external_id))
        response = await client.get("/api/v1/users/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["email"] == test_user.email

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        ("is_active", "expected"),
        [
            pytest.param(True, (200, 404), id="active-reaches-the-file-lookup"),
            pytest.param(False, (403, 401), id="inactive-is-refused-everywhere"),
        ],
    )
    async def test_deactivated_account_token_is_refused_on_every_route(
        self, client: AsyncClient, db_session, test_user, auth_headers, is_active, expected
    ):
        test_user.is_active = is_active
        await db_session.commit()

        me = await client.get("/api/v1/users/me", headers=auth_headers)
        image = await client.get(f"/api/v1/images/{test_user.id}/missing.jpg", headers=auth_headers)

        assert (me.status_code, image.status_code) == expected

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "mint",
        [
            pytest.param(
                lambda user, own, other: legacy_token(f"nobody-{uuid4()}"), id="unknown-legacy-sub"
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=str(user.id), iid=str(own.id), sub_type="session"
                ),
                id="unknown-sub-type",
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=other.subject, iid=str(other.id), sub_type=IDENTITY_TOKEN
                ),
                id="identity-sub-is-an-external-id",
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=str(user.id), iid=str(other.id), sub_type=IDENTITY_TOKEN
                ),
                id="identity-of-another-user",
            ),
            pytest.param(
                lambda user, own, other: _token(
                    sub=str(user.id), iid="not-a-uuid", sub_type=IDENTITY_TOKEN
                ),
                id="unparsable-iid",
            ),
            pytest.param(
                lambda user, own, other: _token(sub=str(user.id), sub_type=IDENTITY_TOKEN),
                id="missing-iid",
            ),
        ],
    )
    async def test_token_not_bound_to_the_user_is_refused(
        self, client: AsyncClient, db_session, test_user, test_user_identity, mint
    ):
        other = User(
            external_id=f"other-{uuid4()}", email=f"other-{uuid4()}@example.com", display_name="O"
        )
        (other_identity,) = await add_users_with_identities(db_session, other)
        await db_session.commit()

        response = await client.get(
            "/api/v1/users/me", headers=_bearer(mint(test_user, test_user_identity, other_identity))
        )

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_replaced_identity_token_is_refused(
        self, client: AsyncClient, db_session, test_user, auth_headers
    ):
        # Tokens are bound to the identity row id: replacing it (new row, new id)
        # ends the old token; a token minted for the new row works.
        await db_session.execute(
            delete(UserIdentity).where(UserIdentity.user_id == test_user.id)
        )
        await db_session.commit()
        new_identity = UserIdentity(
            user_id=test_user.id, provider="password", subject=test_user.email
        )
        db_session.add(new_identity)
        await db_session.commit()

        old = await client.get("/api/v1/users/me", headers=auth_headers)
        new_token = create_access_token(test_user.id, new_identity.id)
        new = await client.get("/api/v1/users/me", headers=_bearer(new_token))
        assert (old.status_code, new.status_code) == (401, 200)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("kind", ["identity", "legacy"])
    async def test_token_user_has_preferences_loaded(
        self, db_session, test_user_with_preferences, test_user_identity, kind
    ):
        user = test_user_with_preferences
        token = (
            create_access_token(user.id, test_user_identity.id)
            if kind == "identity"
            else legacy_token(user.external_id)
        )
        db_session.expunge_all()

        found = await UserService(db_session).get_by_token(decode_token(token))

        assert found.id == user.id
        assert "preferences" not in inspect(found).unloaded
        assert found.preferences.color_favorites == ["black", "navy", "white"]


@pytest.mark.asyncio
async def test_session_of_a_user_without_a_pre_upgrade_sign_in(db_session, test_user):
    test_user.external_id = None
    await db_session.commit()

    session = await get_current_session(test_user)

    assert (session.user_id, session.external_id) == (test_user.id, None)

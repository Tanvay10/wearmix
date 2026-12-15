"""AI allowance: 1 free use, more granted per verified friend signup."""

from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.config import get_settings
from app.services.ai_quota import (
    AIUsageLimitReached,
    attribute_referral,
    credit_referral_on_verification,
    get_or_create_referral_code,
    quota_status,
    try_consume_ai_use,
)
from app.services.user_service import UserService


async def _make_user(db_session, email: str):
    local, domain = email.split("@", 1)
    email = f"{local}-{uuid4()}@{domain}"
    user, _identity_id = await UserService(db_session).register_with_password(
        email, "correct-horse-1", "Quota Tester"
    )
    await db_session.commit()
    return user


@pytest.mark.asyncio
async def test_one_free_use_then_limit(db_session):
    user = await _make_user(db_session, "quota-one@example.com")
    settings = get_settings()
    status = await quota_status(db_session, user)
    assert status.used == 0
    assert status.allowance == settings.ai_free_uses
    assert status.remaining == settings.ai_free_uses

    await try_consume_ai_use(db_session, user.id)
    await db_session.commit()
    if settings.ai_free_uses >= 1:
        with pytest.raises(AIUsageLimitReached):
            await try_consume_ai_use(db_session, user.id)


@pytest.mark.asyncio
async def test_beta_admin_bypasses_per_user_allowance_and_is_reported_unlimited(db_session):
    user = await _make_user(db_session, "quota-admin@example.com")
    settings = get_settings()
    user.ai_uses_used = settings.ai_free_uses
    user.is_beta_admin = True
    await db_session.commit()

    status = await quota_status(db_session, user)
    assert status.unlimited
    assert status.allowance is None
    assert status.remaining is None

    for _ in range(3):
        await try_consume_ai_use(db_session, user.id)
    await db_session.commit()
    await db_session.refresh(user)
    assert user.ai_uses_used == settings.ai_free_uses + 3


@pytest.mark.asyncio
async def test_verified_referral_grants_more_uses_once(db_session):
    settings = get_settings()
    referrer = await _make_user(db_session, "referrer@example.com")
    code = await get_or_create_referral_code(db_session, referrer)
    await db_session.commit()
    assert code

    friend = await _make_user(db_session, "friend@example.com")
    await attribute_referral(db_session, friend, code)
    await db_session.commit()
    assert friend.referred_by_id == referrer.id

    # No credit before verification; credit is idempotent afterwards.
    assert (await quota_status(db_session, referrer)).friends_invited == 0
    await credit_referral_on_verification(db_session, friend)
    await db_session.commit()
    await credit_referral_on_verification(db_session, friend)
    await db_session.commit()

    status = await quota_status(db_session, referrer)
    assert status.friends_invited == 1
    if settings.ai_uses_per_referral == 0:
        # Unlock-all mode: one verified friend makes the allowance unlimited.
        assert status.unlimited
        assert status.allowance is None
        assert status.remaining is None
        for _ in range(3):
            await try_consume_ai_use(db_session, referrer.id)
        await db_session.commit()
    else:
        assert status.allowance == settings.ai_free_uses + settings.ai_uses_per_referral
        # The granted uses are actually spendable, then the limit bites again.
        for _ in range(max(0, status.allowance - status.used)):
            await try_consume_ai_use(db_session, referrer.id)
        await db_session.commit()
        with pytest.raises(AIUsageLimitReached):
            await try_consume_ai_use(db_session, referrer.id)


@pytest.mark.asyncio
async def test_self_referral_and_unknown_code_are_ignored(db_session):
    user = await _make_user(db_session, "selfref@example.com")
    code = await get_or_create_referral_code(db_session, user)
    await db_session.commit()

    await attribute_referral(db_session, user, code)
    await attribute_referral(db_session, user, "NOPE1234")
    await db_session.commit()
    assert user.referred_by_id is None

    await credit_referral_on_verification(db_session, user)
    await db_session.commit()
    assert (await quota_status(db_session, user)).friends_invited == 0


@pytest.mark.asyncio
async def test_referral_status_endpoint(client: AsyncClient, auth_headers):
    response = await client.get("/api/v1/auth/referral", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["code"]
    assert body["link"].endswith(f"/signup?ref={body['code']}")
    assert body["friends_invited"] == 0
    assert body["ai_uses_allowance"] >= 1
    assert body["ai_uses_remaining"] == body["ai_uses_allowance"] - body["ai_uses_used"]


@pytest.mark.asyncio
async def test_signup_with_referral_code_attributes_on_register(
    client: AsyncClient, db_session, monkeypatch
):
    async def fake_send(user, token):
        return True

    monkeypatch.setattr("app.api.auth.send_verification_email", fake_send)
    referrer = await _make_user(db_session, "link-referrer@example.com")
    code = await get_or_create_referral_code(db_session, referrer)
    await db_session.commit()

    referred_email = f"referred-{uuid4()}@example.com"
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": referred_email,
            "password": "correct-horse-1",
            "display_name": "Referred",
            "referral_code": code,
        },
    )
    assert response.status_code == 201
    friend = await UserService(db_session).get_by_email(referred_email)
    assert friend is not None
    assert friend.referred_by_id == referrer.id

import asyncio
import hashlib
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.api.beta import require_beta_admin
from app.models.beta import BetaCapacity, BetaInvitation
from app.models.user import User
from app.services import beta
from app.services.beta import (
    consume_invitation_for_new_user,
    create_member_invitation,
    invitation_hash,
    reserve_invitation,
)
from app.utils.errors import CodedHTTPException


async def _seed_invite(session_maker, *, email: str | None = None):
    code = "founding-" + uuid4().hex
    async with session_maker() as db:
        invite = BetaInvitation(
            code_hash=invitation_hash(code),
            expires_at=datetime.now(UTC) + timedelta(days=1),
            reserved_email=email,
            reserved_until=datetime.now(UTC) + timedelta(minutes=30) if email else None,
        )
        db.add(invite)
        await db.commit()
        return code, invite.id


@pytest.mark.asyncio
async def test_invalid_invitation_code_is_rejected(session_maker):
    async with session_maker() as db:
        with pytest.raises(CodedHTTPException) as error:
            await reserve_invitation(db, "not-a-real-invitation-code", "beta@example.com")
        assert error.value.error_code == "BETA_INVITE_INVALID"


@pytest.mark.asyncio
async def test_beta_admin_flag_grants_invitation_admin_access(monkeypatch):
    monkeypatch.setattr("app.api.beta.admin_user_ids", lambda: set())
    user = User(
        email=f"beta-admin-{uuid4()}@example.com",
        display_name="Beta Admin",
        is_beta_admin=True,
    )

    assert await require_beta_admin(user) is user


@pytest.mark.asyncio
async def test_non_admin_is_denied_invitation_admin_access(monkeypatch):
    monkeypatch.setattr("app.api.beta.admin_user_ids", lambda: set())
    user = User(email=f"regular-{uuid4()}@example.com", display_name="Regular User")

    with pytest.raises(CodedHTTPException) as error:
        await require_beta_admin(user)

    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_create_beta_admin_creates_unverified_password_account(session_maker):
    from scripts.create_beta_admin import create_beta_admin
    from app.models.email_verification import EmailVerificationToken
    from app.models.identity import UserIdentity
    from app.services.password_auth import verify_password

    email = f"new-beta-admin-{uuid4()}@example.com"
    password = "secure-test-password"
    async with session_maker() as db:
        user, token = await create_beta_admin(db, email, password, "New Beta Admin")
        await db.commit()

        identity = await db.scalar(
            select(UserIdentity).where(
                UserIdentity.user_id == user.id,
                UserIdentity.provider == "password",
            )
        )
        verification = await db.scalar(
            select(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id)
        )
        assert identity is not None
        assert verification is not None
        assert user.is_beta_admin is True
        assert user.email_verified is False
        assert verify_password(password, user.password_hash)
        assert verification.token_hash == hashlib.sha256(token.encode("utf-8")).hexdigest()


@pytest.mark.asyncio
async def test_authenticated_user_can_create_single_use_invite(session_maker, monkeypatch):
    monkeypatch.setattr(
        beta,
        "get_settings",
        lambda: type("Settings", (), {"beta_capacity": 50, "beta_registration_enabled": True})(),
    )
    user = User(email=f"inviter-{uuid4()}@example.com", display_name="Inviter")
    async with session_maker() as db:
        db.add(user)
        await db.flush()
        invitation, code = await create_member_invitation(db, user)
        assert invitation.code_hash == invitation_hash(code)
        assert code not in invitation.code_hash
        await db.rollback()


@pytest.mark.asyncio
async def test_member_invitation_respects_remaining_global_capacity(session_maker, monkeypatch):
    monkeypatch.setattr(
        beta,
        "get_settings",
        lambda: type("Settings", (), {"beta_capacity": 50, "beta_registration_enabled": True})(),
    )
    user = User(email=f"inviter-{uuid4()}@example.com", display_name="Inviter")
    async with session_maker() as db:
        capacity = await db.get(BetaCapacity, 1)
        original_count, original_capacity = capacity.registered_count, capacity.capacity
        capacity.capacity, capacity.registered_count = 50, 50
        db.add(user)
        await db.flush()
        with pytest.raises(CodedHTTPException) as error:
            await create_member_invitation(db, user)
        assert error.value.error_code == "BETA_INVITE_CAPACITY"
        await db.rollback()
        # The test fixture owns the capacity row; restore its original values explicitly.
        async with session_maker() as cleanup:
            row = await cleanup.get(BetaCapacity, 1)
            row.registered_count, row.capacity = original_count, original_capacity
            await cleanup.commit()


@pytest.mark.asyncio
async def test_beta_capacity_can_exceed_original_fifty_person_limit(session_maker, monkeypatch):
    monkeypatch.setattr(
        beta,
        "get_settings",
        lambda: type("Settings", (), {"beta_capacity": 500, "beta_registration_enabled": True})(),
    )
    user = User(email=f"inviter-{uuid4()}@example.com", display_name="Inviter")
    async with session_maker() as db:
        capacity = await db.get(BetaCapacity, 1)
        original_count, original_capacity = capacity.registered_count, capacity.capacity
        capacity.capacity, capacity.registered_count = 500, 50
        db.add(user)
        await db.flush()
        invitation, code = await create_member_invitation(db, user)
        assert invitation.code_hash == invitation_hash(code)
        await db.rollback()
        async with session_maker() as cleanup:
            row = await cleanup.get(BetaCapacity, 1)
            row.registered_count, row.capacity = original_count, original_capacity
            await cleanup.commit()


@pytest.mark.asyncio
async def test_redeemed_invitation_cannot_be_reserved_again(session_maker, monkeypatch):
    monkeypatch.setattr(beta, "get_settings", lambda: type("Settings", (), {"beta_capacity": 50})())
    code, invitation_id = await _seed_invite(session_maker)
    async with session_maker() as db:
        await reserve_invitation(db, code, "first@example.com")
        user = User(email="first@example.com", display_name="First")
        db.add(user)
        await db.flush()
        await consume_invitation_for_new_user(db, user)
        await db.commit()

    async with session_maker() as db:
        with pytest.raises(CodedHTTPException) as error:
            await reserve_invitation(db, code, "second@example.com")
        assert error.value.error_code == "BETA_INVITE_USED"
        invite = await db.get(BetaInvitation, invitation_id)
        await db.execute(User.__table__.delete().where(User.id == invite.redeemed_by))
        await db.delete(invite)
        await db.execute(
            BetaCapacity.__table__.update()
            .where(BetaCapacity.id == 1)
            .values(registered_count=BetaCapacity.registered_count - 1)
        )
        await db.commit()


@pytest.mark.asyncio
async def test_capacity_allows_only_one_of_two_concurrent_registrations(
    session_maker, monkeypatch
):
    monkeypatch.setattr(beta, "get_settings", lambda: type("Settings", (), {"beta_capacity": 50})())
    users = [
        User(email=f"founding-{uuid4()}@example.com", display_name=f"Beta {index}")
        for index in range(2)
    ]
    invites = []
    async with session_maker() as db:
        capacity = await db.get(BetaCapacity, 1)
        original_count = capacity.registered_count
        capacity.capacity = 50
        capacity.registered_count = 49
        for user in users:
            code, invite_id = await _seed_invite(session_maker, email=user.email)
            invites.append(invite_id)
        await db.commit()

    async def register(user: User) -> str:
        async with session_maker() as db:
            db.add(user)
            await db.flush()
            try:
                await consume_invitation_for_new_user(db, user)
                await db.commit()
                return "created"
            except CodedHTTPException as error:
                await db.rollback()
                return error.error_code

    results = await asyncio.gather(*(register(user) for user in users))
    assert sorted(results) == ["BETA_CAPACITY_REACHED", "created"]

    async with session_maker() as db:
        capacity = await db.get(BetaCapacity, 1)
        assert capacity.registered_count == 50
        for invite_id in invites:
            invite = await db.get(BetaInvitation, invite_id)
            if invite.redeemed_by:
                await db.execute(User.__table__.delete().where(User.id == invite.redeemed_by))
            await db.delete(invite)
        capacity.registered_count = original_count
        capacity.capacity = 50
        await db.commit()


@pytest.mark.asyncio
async def test_expired_invitation_reservation_is_rejected(session_maker, monkeypatch):
    monkeypatch.setattr(beta, "get_settings", lambda: type("Settings", (), {"beta_capacity": 50})())
    code, invite_id = await _seed_invite(session_maker)
    async with session_maker() as db:
        invite = await db.get(BetaInvitation, invite_id)
        invite.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        await db.commit()
    async with session_maker() as db:
        with pytest.raises(CodedHTTPException) as error:
            await reserve_invitation(db, code, "expired@example.com")
        assert error.value.error_code == "BETA_INVITE_EXPIRED"
        invite = await db.get(BetaInvitation, invite_id)
        await db.delete(invite)
        await db.commit()


@pytest.mark.asyncio
async def test_valid_referral_code_admits_without_invitation(session_maker, monkeypatch):
    monkeypatch.setattr(beta, "get_settings", lambda: type("Settings", (), {"beta_capacity": 50})())
    referrer = User(
        email=f"referrer-{uuid4()}@example.com", display_name="Referrer", referral_code="TESTREF1"
    )
    new_user = User(email=f"referred-{uuid4()}@example.com", display_name="Referred")
    async with session_maker() as db:
        capacity = await db.get(BetaCapacity, 1)
        original_count, original_capacity = capacity.registered_count, capacity.capacity
        capacity.capacity, capacity.registered_count = 50, 10
        db.add_all([referrer, new_user])
        await db.flush()
        referrer_id, new_user_id = referrer.id, new_user.id
        await consume_invitation_for_new_user(db, new_user, "  testref1 ")
        await db.commit()

    async with session_maker() as db:
        admitted = await db.get(User, new_user_id)
        assert admitted.beta_invitation_id is None
        capacity = await db.get(BetaCapacity, 1)
        assert capacity.registered_count == 11
        capacity.registered_count, capacity.capacity = original_count, original_capacity
        await db.delete(await db.get(User, referrer_id))
        await db.delete(admitted)
        await db.commit()


@pytest.mark.asyncio
async def test_unknown_referral_code_still_requires_invitation(session_maker, monkeypatch):
    monkeypatch.setattr(beta, "get_settings", lambda: type("Settings", (), {"beta_capacity": 50})())
    user = User(email=f"noreferral-{uuid4()}@example.com", display_name="No Referral")
    async with session_maker() as db:
        db.add(user)
        await db.flush()
        user_id = user.id
        with pytest.raises(CodedHTTPException) as error:
            await consume_invitation_for_new_user(db, user, "NOPE1234")
        assert error.value.error_code == "BETA_INVITATION_REQUIRED"
        await db.rollback()
    async with session_maker() as db:
        # The rollback above already removed the uncommitted user row.
        if (user := await db.get(User, user_id)) is not None:
            await db.delete(user)
            await db.commit()


@pytest.mark.asyncio
async def test_full_beta_capacity_still_blocks_referral_signup(session_maker, monkeypatch):
    monkeypatch.setattr(beta, "get_settings", lambda: type("Settings", (), {"beta_capacity": 50})())
    referrer = User(
        email=f"referrer-{uuid4()}@example.com", display_name="Referrer", referral_code="TESTREF2"
    )
    new_user = User(email=f"referred-{uuid4()}@example.com", display_name="Referred")
    async with session_maker() as db:
        capacity = await db.get(BetaCapacity, 1)
        original_count, original_capacity = capacity.registered_count, capacity.capacity
        capacity.capacity, capacity.registered_count = 50, 50
        db.add_all([referrer, new_user])
        await db.flush()
        referrer_id, new_user_id = referrer.id, new_user.id
        with pytest.raises(CodedHTTPException) as error:
            await consume_invitation_for_new_user(db, new_user, "TESTREF2")
        assert error.value.error_code == "BETA_CAPACITY_REACHED"
        await db.rollback()
    async with session_maker() as db:
        # The rollback above already undid the capacity change and user rows.
        capacity = await db.get(BetaCapacity, 1)
        capacity.registered_count, capacity.capacity = original_count, original_capacity
        for user_id in (referrer_id, new_user_id):
            if (user := await db.get(User, user_id)) is not None:
                await db.delete(user)
        await db.commit()

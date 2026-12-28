"""Scan allowance (weekly cycle), referral rewards, and the 12-item gate."""

import asyncio
from datetime import UTC, datetime, timedelta
from functools import partial
from io import BytesIO
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import func, select

from app.services.image_service import ImageService

from app.models.item import ClothingItem, ItemStatus, ProcessingKind
from app.models.referral import Referral
from app.models.scan_credit import ScanCreditLedger
from app.models.user import User
from app.services.recommendation_service import RecommendationService
from app.services.scan_credits import (
    WARDROBE_MIN_ITEMS,
    WEEKLY_CYCLE,
    WEEKLY_FREE_SCANS,
    ScanAllowanceExhausted,
    consume_scan_credit,
    count_valid_wardrobe_items,
    ensure_scan_available,
    get_allowance,
    get_wardrobe_progress,
    ist_month_bounds,
    process_referral_scan_reward,
)

ANCHOR = datetime(2026, 1, 5, 5, 0, tzinfo=UTC)  # signup 10:30 IST
NOW = datetime(2026, 12, 26, 10, 0, tzinfo=UTC)


async def _make_user(db, *, referred_by_id=None, email_verified=True, created_at=ANCHOR) -> User:
    uid = uuid4()
    user = User(
        id=uid,
        external_id=f"scan-test-{uid}",
        email=f"scan-{uid}@example.com",
        display_name="Scan Test",
        timezone="Asia/Kolkata",
        is_active=True,
        onboarding_completed=False,
        email_verified=email_verified,
        referred_by_id=referred_by_id,
        created_at=created_at,
    )
    db.add(user)
    await db.flush()
    return user


async def _ledger_entry(db, user_id, *, source, kind, amount, created_at, reference_id=None):
    entry = ScanCreditLedger(
        user_id=user_id,
        source=source,
        kind=kind,
        amount=amount,
        reference_type="test",
        reference_id=reference_id or uuid4(),
        description="test fixture",
        created_at=created_at,
    )
    db.add(entry)
    await db.flush()
    return entry


async def _spend_weekly_cycle(db, user_id, anchor=ANCHOR):
    for i in range(WEEKLY_FREE_SCANS):
        await _ledger_entry(
            db, user_id, source="recurring_free", kind="consume", amount=-1,
            created_at=anchor + timedelta(hours=i + 1),
        )


@pytest.mark.asyncio
class TestWeeklyAllowance:
    async def test_new_user_gets_four_weekly_scans(self, db_session):
        user = await _make_user(db_session)
        allowance = await get_allowance(db_session, user.id, now=ANCHOR)
        assert allowance.weekly_remaining == 4
        assert allowance.weekly_total == 4
        assert allowance.cycle_start == ANCHOR
        assert allowance.next_reset_at == ANCHOR + WEEKLY_CYCLE
        assert allowance.total_available == 4
        assert allowance.referral_balance == 0

    async def test_scan_count_decreases_after_successful_scan(self, db_session):
        user = await _make_user(db_session)
        entry = await consume_scan_credit(db_session, user.id, uuid4(), now=ANCHOR + timedelta(hours=1))
        assert entry.source == "recurring_free"
        await db_session.commit()
        allowance = await get_allowance(db_session, user.id, now=ANCHOR + timedelta(hours=2))
        assert allowance.weekly_remaining == 3

    async def test_reset_exactly_seven_days_after_signup(self, db_session):
        user = await _make_user(db_session)
        await _spend_weekly_cycle(db_session, user.id)
        await db_session.commit()
        just_before = ANCHOR + WEEKLY_CYCLE - timedelta(minutes=1)
        allowance = await get_allowance(db_session, user.id, now=just_before)
        assert allowance.weekly_remaining == 0
        assert allowance.next_free_at == ANCHOR + WEEKLY_CYCLE
        at_reset = await get_allowance(db_session, user.id, now=ANCHOR + WEEKLY_CYCLE)
        assert at_reset.weekly_remaining == 4

    async def test_unused_scans_do_not_carry_over(self, db_session):
        user = await _make_user(db_session)
        await _ledger_entry(
            db_session, user.id, source="recurring_free", kind="consume", amount=-1,
            created_at=ANCHOR + timedelta(hours=1),
        )
        await db_session.commit()
        next_cycle = await get_allowance(db_session, user.id, now=ANCHOR + timedelta(days=8))
        assert next_cycle.weekly_remaining == 4  # not 3 unused + 4 new

    async def test_different_signup_timestamps_reset_independently(self, db_session):
        early = await _make_user(db_session)
        late_anchor = ANCHOR + timedelta(days=3)
        late = await _make_user(db_session, created_at=late_anchor)
        await _spend_weekly_cycle(db_session, early.id)
        await _spend_weekly_cycle(db_session, late.id, anchor=late_anchor)
        await db_session.commit()
        moment = ANCHOR + WEEKLY_CYCLE + timedelta(hours=1)
        assert (await get_allowance(db_session, early.id, now=moment)).weekly_remaining == 4
        late_allowance = await get_allowance(db_session, late.id, now=moment)
        assert late_allowance.weekly_remaining == 0
        assert late_allowance.next_reset_at == late_anchor + WEEKLY_CYCLE

    async def test_referral_credits_survive_weekly_reset_and_spend_last(self, db_session):
        user = await _make_user(db_session)
        await _ledger_entry(
            db_session, user.id, source="referral_reward", kind="grant", amount=1,
            created_at=ANCHOR + timedelta(hours=1),
        )
        await _spend_weekly_cycle(db_session, user.id)
        await db_session.commit()

        # Weekly exhausted -> next consume spends the referral credit.
        entry = await consume_scan_credit(
            db_session, user.id, uuid4(), now=ANCHOR + timedelta(hours=6)
        )
        assert entry.source == "referral_reward"
        await db_session.commit()
        assert (await get_allowance(db_session, user.id, now=ANCHOR + timedelta(hours=7))).referral_balance == 0

        # A fresh referral credit granted now survives the next reset.
        await _ledger_entry(
            db_session, user.id, source="referral_reward", kind="grant", amount=1,
            created_at=ANCHOR + timedelta(hours=8),
        )
        await db_session.commit()
        next_cycle = await get_allowance(db_session, user.id, now=ANCHOR + timedelta(days=8))
        assert next_cycle.weekly_remaining == 4
        assert next_cycle.referral_balance == 1
        assert next_cycle.total_available == 5

    async def test_failed_consume_writes_no_ledger_entry(self, db_session):
        user = await _make_user(db_session)
        user_id = user.id
        await _spend_weekly_cycle(db_session, user_id)
        await db_session.commit()
        before = await db_session.scalar(select(func.count(ScanCreditLedger.id)))
        with pytest.raises(ScanAllowanceExhausted):
            await consume_scan_credit(db_session, user_id, uuid4(), now=ANCHOR + timedelta(hours=9))
        await db_session.rollback()
        after = await db_session.scalar(select(func.count(ScanCreditLedger.id)))
        assert after == before
        # Re-fetch user after rollback to avoid expired attribute issues
        user_result = await db_session.execute(select(User).where(User.id == user_id))
        fresh_user = user_result.scalar_one()
        with pytest.raises(ScanAllowanceExhausted):
            await ensure_scan_available(db_session, fresh_user, now=ANCHOR + timedelta(hours=9))


@pytest.mark.asyncio
class TestWardrobeGate:
    async def _make_item(self, db, user_id, **overrides):
        idx = uuid4().hex[:8]
        fields = {
            "user_id": user_id,
            "type": "shirt",
            "status": ItemStatus.ready,
            "is_archived": False,
            "processing_kind": None,
            "image_review_required": False,
            "image_path": f"{user_id}/item-{idx}.jpg",
            "image_hash": idx,
        }
        fields.update(overrides)
        item = ClothingItem(**fields)
        db.add(item)
        await db.flush()
        return item

    async def test_only_valid_saved_items_count(self, db_session):
        user = await _make_user(db_session)
        await self._make_item(db_session, user.id, image_hash="aaaa0001")
        await self._make_item(db_session, user.id, image_hash="aaaa0001")  # duplicate
        await self._make_item(db_session, user.id, image_hash=None)
        await self._make_item(db_session, user.id, processing_kind=ProcessingKind.garment_extraction)
        await self._make_item(db_session, user.id, image_review_required=True)
        await self._make_item(db_session, user.id, is_archived=True)
        await self._make_item(db_session, user.id, status=ItemStatus.error)
        await db_session.commit()
        assert await count_valid_wardrobe_items(db_session, user.id) == 2

    async def test_unlocks_at_twelve_items(self, db_session):
        user = await _make_user(db_session)
        for _ in range(WARDROBE_MIN_ITEMS - 1):
            await self._make_item(db_session, user.id)
        await db_session.commit()
        progress = await get_wardrobe_progress(db_session, user)
        assert progress["valid_count"] == WARDROBE_MIN_ITEMS - 1
        assert progress["unlocked"] is False
        assert progress["remaining"] == 1
        await self._make_item(db_session, user.id)
        await db_session.commit()
        progress = await get_wardrobe_progress(db_session, user)
        assert progress["unlocked"] is True
        assert progress["remaining"] == 0

    async def test_suggest_endpoint_blocked_below_twelve_items(self, client, auth_headers, test_user):
        response = await client.post(
            "/api/v1/outfits/suggest-options",
            json={"occasion": "casual"},
            headers=auth_headers,
        )
        assert response.status_code == 403
        assert response.json()["error_code"] == "WARDROBE_TOO_SMALL"


@pytest.mark.asyncio
class TestReferralRewards:
    async def _referred_pair(self, db_session, *, verified=True):
        referrer = await _make_user(db_session)
        referred = await _make_user(
            db_session, referred_by_id=referrer.id, email_verified=verified
        )
        referral = Referral(referrer_id=referrer.id, referred_user_id=referred.id)
        db_session.add(referral)
        await db_session.flush()
        return referrer, referred, referral

    async def test_both_sides_rewarded_exactly_once(self, db_session):
        referrer, referred, referral = await self._referred_pair(db_session)
        await process_referral_scan_reward(db_session, referred, now=NOW)
        await db_session.commit()
        assert (await get_allowance(db_session, referrer.id, now=NOW)).referral_balance == 1
        assert (await get_allowance(db_session, referred.id, now=NOW)).referral_balance == 1

        await process_referral_scan_reward(db_session, referred, now=NOW)
        await db_session.commit()
        assert (await get_allowance(db_session, referrer.id, now=NOW)).referral_balance == 1
        assert (await get_allowance(db_session, referred.id, now=NOW)).referral_balance == 1

    async def test_unverified_friend_gets_no_reward(self, db_session):
        _, referred, _ = await self._referred_pair(db_session, verified=False)
        result = await process_referral_scan_reward(db_session, referred, now=NOW)
        assert result is None
        assert (await get_allowance(db_session, referred.id, now=NOW)).referral_balance == 0

    async def test_self_referral_never_rewarded(self, db_session):
        user = await _make_user(db_session)
        user.referred_by_id = user.id
        await db_session.flush()
        referral = Referral(referrer_id=user.id, referred_user_id=user.id)
        db_session.add(referral)
        await db_session.flush()
        result = await process_referral_scan_reward(db_session, user, now=NOW)
        assert result is None
        assert (await get_allowance(db_session, user.id, now=NOW)).referral_balance == 0

    async def test_existing_account_without_attribution_gets_no_reward(self, db_session):
        user = await _make_user(db_session)
        result = await process_referral_scan_reward(db_session, user, now=NOW)
        assert result is None

    async def test_inviter_capped_at_seven_per_ist_month(self, db_session):
        referrer = await _make_user(db_session)
        friends = []
        for _ in range(9):
            referred = await _make_user(db_session, referred_by_id=referrer.id)
            db_session.add(Referral(referrer_id=referrer.id, referred_user_id=referred.id))
            friends.append(referred)
        await db_session.flush()
        for referred in friends:
            await process_referral_scan_reward(db_session, referred, now=NOW)
            await db_session.commit()
        assert (await get_allowance(db_session, referrer.id, now=NOW)).referral_balance == 7
        for referred in friends:
            assert (await get_allowance(db_session, referred.id, now=NOW)).referral_balance == 1

        jan = datetime(2027, 1, 5, 10, 0, tzinfo=UTC)
        late = await _make_user(db_session, referred_by_id=referrer.id)
        db_session.add(Referral(referrer_id=referrer.id, referred_user_id=late.id))
        await db_session.flush()
        await process_referral_scan_reward(db_session, late, now=jan)
        await db_session.commit()
        assert (await get_allowance(db_session, referrer.id, now=jan)).referral_balance == 8

    def test_ist_month_bounds(self):
        start, end = ist_month_bounds(datetime(2026, 12, 26, 10, 0, tzinfo=UTC))
        assert start == datetime(2026, 11, 30, 18, 30, tzinfo=UTC)
        assert end == datetime(2026, 12, 31, 18, 30, tzinfo=UTC)


@pytest.mark.asyncio
class TestConcurrency:
    async def test_concurrent_consumes_cannot_double_spend_referral_credit(
        self, db_session, session_maker
    ):
        user = await _make_user(db_session, created_at=datetime.now(UTC))
        await _spend_weekly_cycle(db_session, user.id, anchor=user.created_at)
        await _ledger_entry(
            db_session, user.id, source="referral_reward", kind="grant", amount=1,
            created_at=datetime.now(UTC),
        )
        await db_session.commit()

        async def attempt():
            async with session_maker() as session:
                try:
                    await consume_scan_credit(session, user.id, uuid4())
                    await session.commit()
                    return "ok"
                except ScanAllowanceExhausted:
                    await session.rollback()
                    return "exhausted"

        results = await asyncio.gather(attempt(), attempt())
        assert sorted(results) == ["exhausted", "ok"]
        assert (await get_allowance(db_session, user.id)).referral_balance == 0


@pytest.mark.asyncio
class TestEndpoints:
    async def test_manual_additions_are_unlimited_and_spend_no_credits(
        self, client, auth_headers, tmp_path
    ):
        def _image_bytes(i: int) -> bytes:
            img = Image.new("RGB", (128, 128), (15, 15, 20))
            draw = ImageDraw.Draw(img)
            # 16-bit tile pattern yields a distinct perceptual hash per upload.
            for bit in range(16):
                if (i >> bit) & 1:
                    x, y = (bit % 4) * 32, (bit // 4) * 32
                    draw.rectangle([x, y, x + 30, y + 30], fill=(235, 235, 240))
            buf = BytesIO()
            img.save(buf, format="JPEG")
            return buf.getvalue()

        with patch("app.api.items.ImageService", partial(ImageService, storage_path=str(tmp_path))):
            for i in range(WARDROBE_MIN_ITEMS + 2):
                response = await client.post(
                    "/api/v1/items",
                    files={"image": (f"manual-{i}.jpg", _image_bytes(i), "image/jpeg")},
                    data={"skip_ai": "true", "type": "shirt"},
                    headers=auth_headers,
                )
                assert response.status_code == 201, response.text

        allowance = await client.get("/api/v1/users/me/scan-allowance", headers=auth_headers)
        assert allowance.json()["weekly_remaining"] == WEEKLY_FREE_SCANS
        progress = await client.get("/api/v1/users/me/wardrobe-progress", headers=auth_headers)
        assert progress.json()["valid_count"] == WARDROBE_MIN_ITEMS + 2
        assert progress.json()["unlocked"] is True
        # The 12-item server gate lets this request past; it may still fail if AI is
        # unavailable in the test environment, but it must not be a 403 WARDROBE_TOO_SMALL.
        suggest = await client.post(
            "/api/v1/outfits/suggest-options",
            json={"occasion": "casual"},
            headers=auth_headers,
        )
        assert not (suggest.status_code == 403 and suggest.json().get("error_code") == "WARDROBE_TOO_SMALL")

    async def test_scan_allowance_endpoint(self, client, auth_headers, test_user):
        response = await client.get("/api/v1/users/me/scan-allowance", headers=auth_headers)
        assert response.status_code == 200
        body = response.json()
        assert body["weekly_remaining"] == WEEKLY_FREE_SCANS
        assert body["weekly_total"] == WEEKLY_FREE_SCANS
        assert body["total_available"] == WEEKLY_FREE_SCANS
        assert body["referral_balance"] == 0
        assert body["next_reset_at"] is not None

    async def test_feature_interest_is_idempotent(self, client, auth_headers):
        first = await client.post(
            "/api/v1/users/me/feature-interest",
            json={"feature": "before_you_buy"},
            headers=auth_headers,
        )
        assert first.status_code == 201
        assert first.json()["registered"] is True
        assert first.json()["already_registered"] is False
        second = await client.post(
            "/api/v1/users/me/feature-interest",
            json={"feature": "before_you_buy"},
            headers=auth_headers,
        )
        assert second.json()["already_registered"] is True
        status = await client.get(
            "/api/v1/users/me/feature-interest?feature=before_you_buy", headers=auth_headers
        )
        assert status.json()["registered"] is True

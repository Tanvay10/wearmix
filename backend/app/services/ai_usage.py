"""Persistent, fail-closed estimate ledger for hosted AI requests."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
import httpx

from sqlalchemy import Integer, cast, func, select

from app.config import get_settings
from app.database import async_session_maker
from app.models.ai_usage import AIBudgetMonth, AIUsageEvent


class AIBudgetExceeded(RuntimeError):
    pass


async def ai_circuit_is_open(provider: str) -> bool:
    from app.utils.redis_lock import get_redis
    try:
        redis = await get_redis()
        return bool(await redis.exists(f"ai:circuit:{provider}:open"))
    except Exception:
        return False


async def update_ai_circuit(provider: str, *, succeeded: bool) -> None:
    from app.utils.redis_lock import get_redis
    settings = get_settings()
    redis = await get_redis()
    prefix = f"ai:circuit:{provider}"
    if succeeded:
        await redis.delete(f"{prefix}:failures", f"{prefix}:open")
        return
    failures = await redis.incr(f"{prefix}:failures")
    if failures == 1:
        await redis.expire(f"{prefix}:failures", settings.ai_circuit_breaker_seconds)
    if failures >= settings.ai_circuit_breaker_failures:
        await redis.set(f"{prefix}:open", "1", ex=settings.ai_circuit_breaker_seconds)


async def reserve_ai_budget(
    *, user_id: uuid.UUID | None, provider: str, feature: str, model: str, amount_inr: float
) -> uuid.UUID:
    settings = get_settings()
    month = datetime.now(UTC).strftime("%Y-%m")
    estimate = Decimal(str(max(0, amount_inr)))
    async with async_session_maker() as db:
        async with db.begin():
            budget = await db.get(AIBudgetMonth, month, with_for_update=True)
            if budget is None:
                budget = AIBudgetMonth(
                    month=month,
                    budget_inr=Decimal(str(settings.ai_monthly_budget_inr)),
                    reserved_inr=Decimal("0"),
                    spent_inr=Decimal("0"),
                )
                db.add(budget)
                await db.flush()
                # Concurrent creation is protected by the unique month key. Retry
                # is intentionally left to the caller; a duplicate means no call.
            if budget.spent_inr + budget.reserved_inr + estimate > Decimal(
                str(settings.ai_monthly_budget_inr)
            ):
                raise AIBudgetExceeded("Monthly AI budget reached")
            budget.budget_inr = Decimal(str(settings.ai_monthly_budget_inr))
            budget.reserved_inr += estimate
            event = AIUsageEvent(
                id=uuid.uuid4(), user_id=user_id, provider=provider, feature=feature,
                model=model, status="reserved", estimated_cost_inr=estimate,
            )
            db.add(event)
            return event.id


async def settle_ai_budget(
    event_id: uuid.UUID, *, succeeded: bool, error_code: str | None = None,
    latency_ms: int | None = None,
    actual_cost_inr: float | None = None, input_tokens: int = 0, output_tokens: int = 0,
) -> None:
    month = datetime.now(UTC).strftime("%Y-%m")
    triggered: list[int] = []
    async with async_session_maker() as db:
        async with db.begin():
            event = await db.get(AIUsageEvent, event_id)
            if event is None or event.status != "reserved":
                return
            month = event.created_at.strftime("%Y-%m") if event.created_at else month
            budget = await db.get(AIBudgetMonth, month, with_for_update=True)
            if budget is None:
                return
            # A failed provider call can still be billed. Keep its conservative
            # reservation in spent until invoice reconciliation is available.
            reserved = event.estimated_cost_inr
            actual = Decimal(str(actual_cost_inr)) if actual_cost_inr is not None else reserved
            budget.reserved_inr = max(Decimal("0"), budget.reserved_inr - reserved)
            budget.spent_inr += actual
            event.estimated_cost_inr = actual
            event.status = "succeeded" if succeeded else "failed"
            event.error_code = error_code[:80] if error_code else None
            event.latency_ms = latency_ms
            event.input_tokens = input_tokens
            event.output_tokens = output_tokens
            thresholds = []
            for value in get_settings().ai_budget_alert_thresholds.split(","):
                try:
                    threshold = int(value.strip())
                    if 0 < threshold <= 100:
                        thresholds.append(threshold)
                except ValueError:
                    continue
            percent = float(budget.spent_inr / budget.budget_inr * 100) if budget.budget_inr else 100
            already = set(budget.alerted_thresholds or [])
            triggered = [t for t in thresholds if percent >= t and t not in already]
            budget.alerted_thresholds = list(already | set(triggered))
    webhook = get_settings().ai_usage_alert_webhook_url
    if triggered and webhook:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                await client.post(webhook, json={
                    "event": "ai_monthly_budget_threshold",
                    "month": month,
                    "thresholds": triggered,
                    "spent_inr_estimated": float(budget.spent_inr),
                    "budget_inr": float(budget.budget_inr),
                })
        except httpx.HTTPError:
            # Alert delivery cannot reopen a budget-gated provider call.
            pass


async def record_ai_cache_hit(*, user_id: uuid.UUID, provider: str, feature: str, model: str) -> None:
    async with async_session_maker() as db:
        async with db.begin():
            db.add(AIUsageEvent(
                user_id=user_id, provider=provider, feature=feature, model=model,
                status="succeeded", estimated_cost_inr=Decimal("0"), cache_hit=True,
            ))


async def monthly_usage(db, *, start: datetime) -> dict:
    rows = (await db.execute(
        select(
            AIUsageEvent.provider, AIUsageEvent.feature, AIUsageEvent.status,
            func.count(AIUsageEvent.id), func.sum(AIUsageEvent.estimated_cost_inr),
            func.avg(AIUsageEvent.latency_ms), func.sum(cast(AIUsageEvent.cache_hit, Integer)),
            func.sum(AIUsageEvent.input_tokens), func.sum(AIUsageEvent.output_tokens),
        ).where(AIUsageEvent.created_at >= start).group_by(
            AIUsageEvent.provider, AIUsageEvent.feature, AIUsageEvent.status
        )
    )).all()
    by_provider: dict[str, dict] = {}
    by_feature: dict[str, dict] = {}
    requests = successes = failures = cache_hits = 0
    total = 0.0
    weighted_latency = 0.0
    latency_count = 0
    input_tokens_total = output_tokens_total = 0
    for provider, feature, status, count, cost, latency, hits, input_tokens, output_tokens in rows:
        target = by_provider.setdefault(provider, {"requests": 0, "estimated_cost_inr": 0.0})
        feature_target = by_feature.setdefault(feature, {"requests": 0, "estimated_cost_inr": 0.0})
        amount = float(cost or 0)
        target["requests"] += count
        target["estimated_cost_inr"] += amount
        feature_target["requests"] += count
        feature_target["estimated_cost_inr"] += amount
        requests += count
        successes += count if status == "succeeded" else 0
        failures += count if status == "failed" else 0
        cache_hits += int(hits or 0)
        input_tokens_total += int(input_tokens or 0)
        output_tokens_total += int(output_tokens or 0)
        total += amount
        if latency is not None:
            weighted_latency += float(latency) * count
            latency_count += count
    budget = await db.get(AIBudgetMonth, start.strftime("%Y-%m"))
    users = (await db.execute(
        select(AIUsageEvent.user_id, func.count(AIUsageEvent.id), func.sum(AIUsageEvent.estimated_cost_inr))
        .where(AIUsageEvent.created_at >= start, AIUsageEvent.user_id.is_not(None))
        .group_by(AIUsageEvent.user_id).order_by(func.sum(AIUsageEvent.estimated_cost_inr).desc()).limit(100)
    )).all()
    return {
        "month": start.strftime("%Y-%m"), "budget_inr": float(budget.budget_inr) if budget else get_settings().ai_monthly_budget_inr,
        "spent_inr": float(budget.spent_inr) if budget else total,
        "reserved_inr": float(budget.reserved_inr) if budget else 0,
        "remaining_inr": max(0, (float(budget.budget_inr) if budget else get_settings().ai_monthly_budget_inr) - (float(budget.spent_inr) if budget else total) - (float(budget.reserved_inr) if budget else 0)),
        "requests": requests, "successful_requests": successes, "failed_requests": failures,
        "input_tokens": input_tokens_total, "output_tokens": output_tokens_total,
        "cache_hit_ratio": cache_hits / requests if requests else 0,
        "average_processing_ms": round(weighted_latency / latency_count) if latency_count else None,
        "providers": by_provider, "features": by_feature,
        "users": [{"user_id": str(uid), "requests": count, "estimated_cost_inr": float(cost or 0)} for uid, count, cost in users],
        "cost_note": "Estimated from configured per-request reservations, not a provider invoice.",
    }

"""Usage monitoring.

Only facts are stored. Token counts come from the provider's own report; when a
provider reports nothing the record is marked ``unavailable`` and the counts stay
null. Costs appear only when a pricing entry is configured for the model, so the
app never invents savings.
"""

from __future__ import annotations

from datetime import datetime

from app.ai.contracts import TokenUsage
from app.domain.repositories.ai import AIRepository
from app.domain.schemas.ai import AIProvider, UsageRecord, UsageReport, UsageSummary

# USD per one million tokens, keyed by exact model name. Empty by default: the
# user must configure prices before any cost figure is shown.
PRICING_PER_MILLION: dict[str, dict[str, float]] = {}


class UsageRecorder:
    def __init__(self, repo: AIRepository, pricing: dict[str, dict[str, float]] | None = None):
        self.repo = repo
        self.pricing = PRICING_PER_MILLION if pricing is None else pricing

    def record(
        self,
        *,
        task_id: str | None,
        project_id: str | None,
        provider: AIProvider | None,
        model: str | None,
        task: str,
        started_at: str,
        finished_at: str,
        usage: TokenUsage | None,
        success: bool,
        error_category: str | None = None,
    ) -> UsageRecord:
        measured = bool(usage and (usage.total_tokens > 0))
        cost, cost_source = self._cost(model, usage if measured else None)
        return self.repo.record_usage(
            {
                "task_id": task_id,
                "project_id": project_id,
                "provider_id": provider.id if provider else None,
                "provider_kind": str(provider.kind) if provider else None,
                "model": model,
                "task": task,
                "started_at": started_at,
                "finished_at": finished_at,
                "prompt_tokens": usage.prompt_tokens if measured and usage else None,
                "completion_tokens": usage.completion_tokens if measured and usage else None,
                "total_tokens": usage.total_tokens if measured and usage else None,
                "usage_source": "measured" if measured else "unavailable",
                "estimated_cost_usd": cost,
                "cost_source": cost_source,
                "success": success,
                "error_category": error_category,
            }
        )

    def report(self, limit: int = 100) -> UsageReport:
        items, totals = self.repo.list_usage(limit)
        summary = UsageSummary(
            total_runs=int(totals["total_runs"]),
            successful_runs=int(totals["successful_runs"]),
            failed_runs=int(totals["failed_runs"]),
            measured_runs=int(totals["measured_runs"]),
            total_tokens_measured=int(totals["total_tokens_measured"]),
            estimated_cost_usd=(
                float(totals["estimated_cost_usd"])
                if totals["estimated_cost_usd"] is not None
                else None
            ),
        )
        return UsageReport(summary=summary, items=items)

    def _cost(self, model: str | None, usage: TokenUsage | None) -> tuple[float | None, str]:
        if not model or usage is None:
            return None, "none"
        prices = self.pricing.get(model)
        if not prices:
            return None, "none"
        prompt_price = prices.get("prompt", 0.0)
        completion_price = prices.get("completion", 0.0)
        cost = (
            usage.prompt_tokens / 1_000_000 * prompt_price
            + usage.completion_tokens / 1_000_000 * completion_price
        )
        return round(cost, 6), "pricing_table"


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")

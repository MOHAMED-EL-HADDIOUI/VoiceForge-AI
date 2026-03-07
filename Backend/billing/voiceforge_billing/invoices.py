from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from .models import BillingStore


class InvoiceService:
    def __init__(self, *, store: BillingStore) -> None:
        self._store = store

    def generate_monthly_invoice(self, *, customer_id: str, reference_time: datetime | None = None) -> dict[str, Any]:
        now = reference_time.astimezone(UTC) if reference_time else datetime.now(UTC)
        period_end = now
        period_start = now - timedelta(days=30)
        return self._store.generate_invoice(
            customer_id=customer_id,
            period_start=period_start,
            period_end=period_end,
        )

    def mark_invoice_paid(self, *, invoice_id: str, stripe_payment_intent_id: str | None) -> None:
        self._store.mark_invoice_paid(
            invoice_id=invoice_id,
            stripe_payment_intent_id=stripe_payment_intent_id,
        )

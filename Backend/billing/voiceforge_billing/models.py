from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime
from threading import Lock
from typing import Any
from uuid import uuid4

try:
    import psycopg
    from psycopg.rows import dict_row
except Exception:  # pragma: no cover - runtime optional
    psycopg = None
    dict_row = None


DEFAULT_TIERS: tuple[dict[str, Any], ...] = (
    {
        "tier_id": "free",
        "display_name": "Free",
        "daily_call_limit": 100,
        "monthly_price_usd": 0.0,
        "token_price_per_1k_usd": 0.0018,
        "unlimited": False,
    },
    {
        "tier_id": "pro",
        "display_name": "Pro",
        "daily_call_limit": 10000,
        "monthly_price_usd": 49.0,
        "token_price_per_1k_usd": 0.0012,
        "unlimited": False,
    },
    {
        "tier_id": "enterprise",
        "display_name": "Enterprise",
        "daily_call_limit": None,
        "monthly_price_usd": 0.0,
        "token_price_per_1k_usd": 0.0009,
        "unlimited": True,
    },
)


def _normalize_datetime(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _normalize_database_url(raw: str) -> tuple[str, str]:
    normalized = raw.strip()
    if normalized.startswith("postgresql://") or normalized.startswith("postgres://"):
        return "postgres", normalized
    if normalized.startswith("sqlite:///"):
        return "sqlite", normalized.replace("sqlite:///", "", 1)
    if not normalized:
        return "sqlite", ":memory:"
    return "sqlite", normalized


@dataclass(frozen=True, slots=True)
class QuotaCheckResult:
    allowed: bool
    customer_id: str
    tier_id: str
    remaining_calls_today: int | None
    reason: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "customer_id": self.customer_id,
            "tier_id": self.tier_id,
            "remaining_calls_today": self.remaining_calls_today,
            "reason": self.reason,
        }


class BillingStore:
    def __init__(self, *, database_url: str) -> None:
        backend, target = _normalize_database_url(database_url)
        self._backend = backend
        self._target = target
        self._lock = Lock()
        self._sqlite_connection: sqlite3.Connection | None = None
        self._postgres_connection = None

    @property
    def backend(self) -> str:
        return self._backend

    def connect(self) -> None:
        with self._lock:
            if self._backend == "sqlite":
                if self._sqlite_connection is not None:
                    return
                connection = sqlite3.connect(self._target, check_same_thread=False)
                connection.row_factory = sqlite3.Row
                self._sqlite_connection = connection
            else:
                if self._postgres_connection is not None:
                    return
                if psycopg is None:
                    raise RuntimeError("psycopg is required for postgres billing backend")
                self._postgres_connection = psycopg.connect(self._target, row_factory=dict_row)
            self._create_schema_locked()
            self._seed_default_tiers_locked()

    def close(self) -> None:
        with self._lock:
            if self._sqlite_connection is not None:
                self._sqlite_connection.close()
                self._sqlite_connection = None
            if self._postgres_connection is not None:
                self._postgres_connection.close()
                self._postgres_connection = None

    def get_subscription(self, *, customer_id: str) -> dict[str, Any]:
        normalized_customer_id = customer_id.strip()
        if not normalized_customer_id:
            raise ValueError("customer_id must not be blank")

        with self._lock:
            row = self._fetchone_locked(
                """
                SELECT
                    s.customer_id,
                    s.tier_id,
                    s.status,
                    s.custom_monthly_price_usd,
                    s.custom_token_price_per_1k_usd,
                    s.calls_today,
                    s.calls_today_date,
                    s.updated_at,
                    t.display_name,
                    t.daily_call_limit,
                    t.monthly_price_usd,
                    t.token_price_per_1k_usd,
                    t.unlimited
                FROM customer_subscriptions s
                JOIN subscription_tiers t ON t.tier_id = s.tier_id
                WHERE s.customer_id = ?
                """,
                (normalized_customer_id,),
            )
            if row is None:
                self._write_locked(
                    """
                    INSERT INTO customer_subscriptions (
                        customer_id,
                        tier_id,
                        status,
                        custom_monthly_price_usd,
                        custom_token_price_per_1k_usd,
                        calls_today,
                        calls_today_date,
                        metadata,
                        updated_at
                    )
                    VALUES (?, ?, 'active', NULL, NULL, 0, ?, '{}', ?)
                    """,
                    (
                        normalized_customer_id,
                        "free",
                        date.today().isoformat(),
                        datetime.now(UTC).isoformat(),
                    ),
                )
                row = self._fetchone_locked(
                    """
                    SELECT
                        s.customer_id,
                        s.tier_id,
                        s.status,
                        s.custom_monthly_price_usd,
                        s.custom_token_price_per_1k_usd,
                        s.calls_today,
                        s.calls_today_date,
                        s.updated_at,
                        t.display_name,
                        t.daily_call_limit,
                        t.monthly_price_usd,
                        t.token_price_per_1k_usd,
                        t.unlimited
                    FROM customer_subscriptions s
                    JOIN subscription_tiers t ON t.tier_id = s.tier_id
                    WHERE s.customer_id = ?
                    """,
                    (normalized_customer_id,),
                )
            assert row is not None

        return {
            "customer_id": str(row["customer_id"]),
            "tier_id": str(row["tier_id"]),
            "tier_display_name": str(row["display_name"]),
            "status": str(row["status"]),
            "daily_call_limit": row["daily_call_limit"],
            "monthly_price_usd": float(row["custom_monthly_price_usd"] or row["monthly_price_usd"] or 0.0),
            "token_price_per_1k_usd": float(
                row["custom_token_price_per_1k_usd"] or row["token_price_per_1k_usd"] or 0.0
            ),
            "unlimited": bool(row["unlimited"]),
            "calls_today": int(row["calls_today"] or 0),
            "calls_today_date": str(row["calls_today_date"]),
            "updated_at": str(row["updated_at"]),
        }

    def set_subscription_tier(
        self,
        *,
        customer_id: str,
        tier_id: str,
        status: str = "active",
    ) -> dict[str, Any]:
        normalized_customer_id = customer_id.strip()
        normalized_tier_id = tier_id.strip().lower()
        if not normalized_customer_id:
            raise ValueError("customer_id must not be blank")
        if not normalized_tier_id:
            raise ValueError("tier_id must not be blank")

        with self._lock:
            tier = self._fetchone_locked(
                "SELECT tier_id FROM subscription_tiers WHERE tier_id = ?",
                (normalized_tier_id,),
            )
            if tier is None:
                raise ValueError(f"Unknown tier_id '{normalized_tier_id}'")
            today = date.today().isoformat()
            now = datetime.now(UTC).isoformat()
            existing = self._fetchone_locked(
                "SELECT customer_id FROM customer_subscriptions WHERE customer_id = ?",
                (normalized_customer_id,),
            )
            if existing is None:
                self._write_locked(
                    """
                    INSERT INTO customer_subscriptions (
                        customer_id,
                        tier_id,
                        status,
                        custom_monthly_price_usd,
                        custom_token_price_per_1k_usd,
                        calls_today,
                        calls_today_date,
                        metadata,
                        updated_at
                    )
                    VALUES (?, ?, ?, NULL, NULL, 0, ?, '{}', ?)
                    """,
                    (normalized_customer_id, normalized_tier_id, status, today, now),
                )
            else:
                self._write_locked(
                    """
                    UPDATE customer_subscriptions
                    SET tier_id = ?, status = ?, updated_at = ?
                    WHERE customer_id = ?
                    """,
                    (normalized_tier_id, status, now, normalized_customer_id),
                )

        return self.get_subscription(customer_id=normalized_customer_id)

    def set_enterprise_pricing(
        self,
        *,
        customer_id: str,
        monthly_price_usd: float,
        token_price_per_1k_usd: float,
    ) -> dict[str, Any]:
        if monthly_price_usd < 0 or token_price_per_1k_usd < 0:
            raise ValueError("pricing values must be >= 0")
        subscription = self.set_subscription_tier(
            customer_id=customer_id,
            tier_id="enterprise",
            status="active",
        )
        with self._lock:
            self._write_locked(
                """
                UPDATE customer_subscriptions
                SET custom_monthly_price_usd = ?, custom_token_price_per_1k_usd = ?, updated_at = ?
                WHERE customer_id = ?
                """,
                (monthly_price_usd, token_price_per_1k_usd, datetime.now(UTC).isoformat(), customer_id),
            )
        return self.get_subscription(customer_id=subscription["customer_id"])

    def check_and_consume_quota(
        self,
        *,
        customer_id: str,
        calls_requested: int = 1,
    ) -> QuotaCheckResult:
        if calls_requested <= 0:
            raise ValueError("calls_requested must be > 0")

        subscription = self.get_subscription(customer_id=customer_id)
        current_date = date.today().isoformat()
        calls_today = int(subscription["calls_today"])
        calls_date = str(subscription["calls_today_date"])
        if calls_date != current_date:
            calls_today = 0

        if subscription["unlimited"]:
            with self._lock:
                self._write_locked(
                    """
                    UPDATE customer_subscriptions
                    SET calls_today = ?, calls_today_date = ?, updated_at = ?
                    WHERE customer_id = ?
                    """,
                    (
                        calls_today + calls_requested,
                        current_date,
                        datetime.now(UTC).isoformat(),
                        subscription["customer_id"],
                    ),
                )
            return QuotaCheckResult(
                allowed=True,
                customer_id=subscription["customer_id"],
                tier_id=subscription["tier_id"],
                remaining_calls_today=None,
            )

        daily_limit = int(subscription["daily_call_limit"] or 0)
        projected = calls_today + calls_requested
        if projected > daily_limit:
            remaining = max(0, daily_limit - calls_today)
            return QuotaCheckResult(
                allowed=False,
                customer_id=subscription["customer_id"],
                tier_id=subscription["tier_id"],
                remaining_calls_today=remaining,
                reason="daily_quota_exceeded",
            )

        with self._lock:
            self._write_locked(
                """
                UPDATE customer_subscriptions
                SET calls_today = ?, calls_today_date = ?, updated_at = ?
                WHERE customer_id = ?
                """,
                (
                    projected,
                    current_date,
                    datetime.now(UTC).isoformat(),
                    subscription["customer_id"],
                ),
            )

        return QuotaCheckResult(
            allowed=True,
            customer_id=subscription["customer_id"],
            tier_id=subscription["tier_id"],
            remaining_calls_today=max(0, daily_limit - projected),
        )

    def adjust_usage(self, *, customer_id: str, delta_calls: int) -> dict[str, Any]:
        subscription = self.get_subscription(customer_id=customer_id)
        current_date = date.today().isoformat()
        calls_today = int(subscription["calls_today"])
        calls_date = str(subscription["calls_today_date"])
        if calls_date != current_date:
            calls_today = 0
        next_calls = max(0, calls_today + delta_calls)
        with self._lock:
            self._write_locked(
                """
                UPDATE customer_subscriptions
                SET calls_today = ?, calls_today_date = ?, updated_at = ?
                WHERE customer_id = ?
                """,
                (
                    next_calls,
                    current_date,
                    datetime.now(UTC).isoformat(),
                    subscription["customer_id"],
                ),
            )
        return self.get_subscription(customer_id=subscription["customer_id"])

    def ingest_usage_event(
        self,
        *,
        customer_id: str,
        conversation_id: str,
        api_calls: int,
        tokens_in: int,
        tokens_out: int,
        source: str,
        metadata: dict[str, Any] | None,
        occurred_at: datetime | None = None,
    ) -> dict[str, Any]:
        subscription = self.get_subscription(customer_id=customer_id)
        total_tokens = max(0, tokens_in) + max(0, tokens_out)
        token_price = float(subscription["token_price_per_1k_usd"])
        cost_usd = (total_tokens / 1000.0) * token_price
        timestamp = _normalize_datetime(occurred_at).isoformat()
        with self._lock:
            self._write_locked(
                """
                INSERT INTO usage_events (
                    usage_id,
                    customer_id,
                    conversation_id,
                    api_calls,
                    tokens_in,
                    tokens_out,
                    cost_usd,
                    source,
                    metadata,
                    occurred_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    subscription["customer_id"],
                    conversation_id,
                    max(0, api_calls),
                    max(0, tokens_in),
                    max(0, tokens_out),
                    round(cost_usd, 8),
                    source,
                    json.dumps(metadata or {}),
                    timestamp,
                ),
            )

        return {
            "customer_id": subscription["customer_id"],
            "conversation_id": conversation_id,
            "cost_usd": round(cost_usd, 8),
            "tokens_total": total_tokens,
            "tier_id": subscription["tier_id"],
        }

    def list_usage(self, *, customer_id: str, limit: int = 200) -> list[dict[str, Any]]:
        subscription = self.get_subscription(customer_id=customer_id)
        bounded_limit = max(1, min(limit, 1000))
        with self._lock:
            rows = self._fetchall_locked(
                """
                SELECT
                    usage_id,
                    customer_id,
                    conversation_id,
                    api_calls,
                    tokens_in,
                    tokens_out,
                    cost_usd,
                    source,
                    metadata,
                    occurred_at
                FROM usage_events
                WHERE customer_id = ?
                ORDER BY occurred_at DESC
                LIMIT ?
                """,
                (subscription["customer_id"], bounded_limit),
            )
        output: list[dict[str, Any]] = []
        for row in rows:
            raw_metadata = row.get("metadata")
            metadata: dict[str, Any]
            if isinstance(raw_metadata, dict):
                metadata = raw_metadata
            elif isinstance(raw_metadata, str):
                try:
                    parsed = json.loads(raw_metadata)
                    metadata = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    metadata = {}
            else:
                metadata = {}
            output.append(
                {
                    "usage_id": str(row["usage_id"]),
                    "customer_id": str(row["customer_id"]),
                    "conversation_id": str(row["conversation_id"]),
                    "api_calls": int(row["api_calls"]),
                    "tokens_in": int(row["tokens_in"]),
                    "tokens_out": int(row["tokens_out"]),
                    "cost_usd": float(row["cost_usd"]),
                    "source": str(row["source"]),
                    "metadata": metadata,
                    "occurred_at": str(row["occurred_at"]),
                }
            )
        return output

    def generate_invoice(
        self,
        *,
        customer_id: str,
        period_start: datetime,
        period_end: datetime,
    ) -> dict[str, Any]:
        subscription = self.get_subscription(customer_id=customer_id)
        start = _normalize_datetime(period_start).isoformat()
        end = _normalize_datetime(period_end).isoformat()
        with self._lock:
            total_row = self._fetchone_locked(
                """
                SELECT
                    COALESCE(SUM(cost_usd), 0.0) AS total_cost,
                    COALESCE(SUM(tokens_in + tokens_out), 0) AS total_tokens,
                    COALESCE(SUM(api_calls), 0) AS total_calls
                FROM usage_events
                WHERE customer_id = ? AND occurred_at >= ? AND occurred_at <= ?
                """,
                (subscription["customer_id"], start, end),
            )
            assert total_row is not None
            usage_cost = float(total_row["total_cost"] or 0.0)
            monthly_fee = float(subscription["monthly_price_usd"])
            total_usd = round(monthly_fee + usage_cost, 6)
            invoice_id = str(uuid4())
            self._write_locked(
                """
                INSERT INTO invoices (
                    invoice_id,
                    customer_id,
                    period_start,
                    period_end,
                    total_usd,
                    status,
                    metadata,
                    generated_at
                )
                VALUES (?, ?, ?, ?, ?, 'open', ?, ?)
                """,
                (
                    invoice_id,
                    subscription["customer_id"],
                    start,
                    end,
                    total_usd,
                    json.dumps(
                        {
                            "tier_id": subscription["tier_id"],
                            "monthly_fee_usd": monthly_fee,
                            "usage_cost_usd": usage_cost,
                            "total_tokens": int(total_row["total_tokens"] or 0),
                            "total_calls": int(total_row["total_calls"] or 0),
                        }
                    ),
                    datetime.now(UTC).isoformat(),
                ),
            )

        return {
            "invoice_id": invoice_id,
            "customer_id": subscription["customer_id"],
            "period_start": start,
            "period_end": end,
            "total_usd": total_usd,
            "status": "open",
        }

    def mark_invoice_paid(
        self,
        *,
        invoice_id: str,
        stripe_payment_intent_id: str | None,
    ) -> None:
        with self._lock:
            self._write_locked(
                """
                UPDATE invoices
                SET status = 'paid',
                    paid_at = ?,
                    stripe_payment_intent_id = ?,
                    updated_at = ?
                WHERE invoice_id = ?
                """,
                (
                    datetime.now(UTC).isoformat(),
                    stripe_payment_intent_id,
                    datetime.now(UTC).isoformat(),
                    invoice_id,
                ),
            )

    def list_invoices(self, *, customer_id: str, limit: int = 100) -> list[dict[str, Any]]:
        subscription = self.get_subscription(customer_id=customer_id)
        bounded_limit = max(1, min(limit, 1000))
        with self._lock:
            rows = self._fetchall_locked(
                """
                SELECT
                    invoice_id,
                    customer_id,
                    period_start,
                    period_end,
                    total_usd,
                    status,
                    stripe_payment_intent_id,
                    paid_at,
                    generated_at
                FROM invoices
                WHERE customer_id = ?
                ORDER BY generated_at DESC
                LIMIT ?
                """,
                (subscription["customer_id"], bounded_limit),
            )
        return [
            {
                "invoice_id": str(row["invoice_id"]),
                "customer_id": str(row["customer_id"]),
                "period_start": str(row["period_start"]),
                "period_end": str(row["period_end"]),
                "total_usd": float(row["total_usd"]),
                "status": str(row["status"]),
                "stripe_payment_intent_id": row["stripe_payment_intent_id"],
                "paid_at": row["paid_at"],
                "generated_at": str(row["generated_at"]),
            }
            for row in rows
        ]

    def get_customer_privacy(self, *, customer_id: str) -> dict[str, Any]:
        normalized_customer = customer_id.strip()
        if not normalized_customer:
            raise ValueError("customer_id must not be blank")

        with self._lock:
            row = self._fetchone_locked(
                """
                SELECT customer_id, do_not_sell, updated_at
                FROM customer_privacy_preferences
                WHERE customer_id = ?
                """,
                (normalized_customer,),
            )
            if row is None:
                now = datetime.now(UTC).isoformat()
                self._write_locked(
                    """
                    INSERT INTO customer_privacy_preferences (customer_id, do_not_sell, updated_at)
                    VALUES (?, 0, ?)
                    """,
                    (normalized_customer, now),
                )
                row = self._fetchone_locked(
                    """
                    SELECT customer_id, do_not_sell, updated_at
                    FROM customer_privacy_preferences
                    WHERE customer_id = ?
                    """,
                    (normalized_customer,),
                )
        assert row is not None
        return {
            "customer_id": str(row["customer_id"]),
            "do_not_sell": bool(row["do_not_sell"]),
            "updated_at": str(row["updated_at"]),
        }

    def set_customer_do_not_sell(self, *, customer_id: str, enabled: bool) -> dict[str, Any]:
        normalized_customer = customer_id.strip()
        if not normalized_customer:
            raise ValueError("customer_id must not be blank")

        now = datetime.now(UTC).isoformat()
        with self._lock:
            existing = self._fetchone_locked(
                "SELECT customer_id FROM customer_privacy_preferences WHERE customer_id = ?",
                (normalized_customer,),
            )
            if existing is None:
                self._write_locked(
                    """
                    INSERT INTO customer_privacy_preferences (customer_id, do_not_sell, updated_at)
                    VALUES (?, ?, ?)
                    """,
                    (normalized_customer, 1 if enabled else 0, now),
                )
            else:
                self._write_locked(
                    """
                    UPDATE customer_privacy_preferences
                    SET do_not_sell = ?, updated_at = ?
                    WHERE customer_id = ?
                    """,
                    (1 if enabled else 0, now, normalized_customer),
                )
        return self.get_customer_privacy(customer_id=normalized_customer)

    def delete_customer_data(self, *, customer_id: str) -> dict[str, int]:
        normalized_customer = customer_id.strip()
        if not normalized_customer:
            raise ValueError("customer_id must not be blank")

        with self._lock:
            usage_row = self._fetchone_locked(
                "SELECT COUNT(*) AS count FROM usage_events WHERE customer_id = ?",
                (normalized_customer,),
            )
            invoice_row = self._fetchone_locked(
                "SELECT COUNT(*) AS count FROM invoices WHERE customer_id = ?",
                (normalized_customer,),
            )
            privacy_row = self._fetchone_locked(
                "SELECT COUNT(*) AS count FROM customer_privacy_preferences WHERE customer_id = ?",
                (normalized_customer,),
            )
            subscription_row = self._fetchone_locked(
                "SELECT COUNT(*) AS count FROM customer_subscriptions WHERE customer_id = ?",
                (normalized_customer,),
            )

            self._write_locked("DELETE FROM usage_events WHERE customer_id = ?", (normalized_customer,))
            self._write_locked("DELETE FROM invoices WHERE customer_id = ?", (normalized_customer,))
            self._write_locked(
                "DELETE FROM customer_privacy_preferences WHERE customer_id = ?",
                (normalized_customer,),
            )
            self._write_locked("DELETE FROM customer_subscriptions WHERE customer_id = ?", (normalized_customer,))

        return {
            "deleted_usage_events": int((usage_row or {}).get("count", 0)),
            "deleted_invoices": int((invoice_row or {}).get("count", 0)),
            "deleted_privacy_preferences": int((privacy_row or {}).get("count", 0)),
            "deleted_subscriptions": int((subscription_row or {}).get("count", 0)),
        }

    def _create_schema_locked(self) -> None:
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS subscription_tiers (
                tier_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                daily_call_limit INTEGER,
                monthly_price_usd REAL NOT NULL,
                token_price_per_1k_usd REAL NOT NULL,
                unlimited BOOLEAN NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS customer_subscriptions (
                customer_id TEXT PRIMARY KEY,
                tier_id TEXT NOT NULL,
                status TEXT NOT NULL,
                custom_monthly_price_usd REAL,
                custom_token_price_per_1k_usd REAL,
                calls_today INTEGER NOT NULL DEFAULT 0,
                calls_today_date TEXT NOT NULL,
                metadata TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS usage_events (
                usage_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                conversation_id TEXT NOT NULL,
                api_calls INTEGER NOT NULL,
                tokens_in INTEGER NOT NULL,
                tokens_out INTEGER NOT NULL,
                cost_usd REAL NOT NULL,
                source TEXT NOT NULL,
                metadata TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                invoice_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                total_usd REAL NOT NULL,
                status TEXT NOT NULL,
                stripe_payment_intent_id TEXT,
                paid_at TEXT,
                metadata TEXT NOT NULL,
                generated_at TEXT NOT NULL,
                updated_at TEXT
            )
            """
        )
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS customer_privacy_preferences (
                customer_id TEXT PRIMARY KEY,
                do_not_sell BOOLEAN NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            "CREATE INDEX IF NOT EXISTS idx_usage_events_customer_occurred ON usage_events (customer_id, occurred_at DESC)"
        )
        self._write_locked(
            "CREATE INDEX IF NOT EXISTS idx_invoices_customer_generated ON invoices (customer_id, generated_at DESC)"
        )

    def _seed_default_tiers_locked(self) -> None:
        now = datetime.now(UTC).isoformat()
        for row in DEFAULT_TIERS:
            existing = self._fetchone_locked(
                "SELECT tier_id FROM subscription_tiers WHERE tier_id = ?",
                (row["tier_id"],),
            )
            if existing is None:
                self._write_locked(
                    """
                    INSERT INTO subscription_tiers (
                        tier_id,
                        display_name,
                        daily_call_limit,
                        monthly_price_usd,
                        token_price_per_1k_usd,
                        unlimited,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["tier_id"],
                        row["display_name"],
                        row["daily_call_limit"],
                        row["monthly_price_usd"],
                        row["token_price_per_1k_usd"],
                        1 if row["unlimited"] else 0,
                        now,
                    ),
                )

    def _query(self, sql: str) -> str:
        if self._backend == "postgres":
            return sql.replace("?", "%s")
        return sql

    def _write_locked(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        if self._backend == "sqlite":
            connection = self._require_sqlite_connection()
            connection.execute(sql, params)
            connection.commit()
            return

        connection = self._require_postgres_connection()
        with connection.cursor() as cursor:
            cursor.execute(self._query(sql), params)
        connection.commit()

    def _fetchone_locked(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        if self._backend == "sqlite":
            connection = self._require_sqlite_connection()
            row = connection.execute(sql, params).fetchone()
            return dict(row) if row is not None else None

        connection = self._require_postgres_connection()
        with connection.cursor() as cursor:
            cursor.execute(self._query(sql), params)
            row = cursor.fetchone()
        return dict(row) if row is not None else None

    def _fetchall_locked(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        if self._backend == "sqlite":
            connection = self._require_sqlite_connection()
            rows = connection.execute(sql, params).fetchall()
            return [dict(row) for row in rows]

        connection = self._require_postgres_connection()
        with connection.cursor() as cursor:
            cursor.execute(self._query(sql), params)
            rows = cursor.fetchall()
        return [dict(row) for row in rows]

    def _require_sqlite_connection(self) -> sqlite3.Connection:
        if self._sqlite_connection is None:
            raise RuntimeError("billing sqlite connection is not initialized")
        return self._sqlite_connection

    def _require_postgres_connection(self):
        if self._postgres_connection is None:
            raise RuntimeError("billing postgres connection is not initialized")
        return self._postgres_connection

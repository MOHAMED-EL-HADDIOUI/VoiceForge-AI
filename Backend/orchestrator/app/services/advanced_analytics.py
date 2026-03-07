from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from statistics import mean, pstdev
from typing import Any

import httpx


DEFAULT_MODEL_PRICES_PER_1K_TOKENS: dict[str, float] = {
    "personaplex-7b-v1": 0.0040,
    "personaplex-7b-lite": 0.0025,
    "personaplex-7b-fallback": 0.0015,
    "unknown": 0.0020,
}


@dataclass(slots=True)
class ConversationInsights:
    conversation_id: str
    total_turns: int
    avg_response_time_ms: float
    sentiment_score: float
    topics: list[str]
    user_satisfaction: float | None
    language: str
    duration_seconds: float


@dataclass(slots=True)
class UsageAnalytics:
    period_start: datetime
    period_end: datetime
    total_conversations: int
    total_turns: int
    total_tokens: int
    unique_users: int
    avg_conversation_length: float
    peak_hour: int
    top_models: dict[str, int]


class AdvancedAnalyticsService:
    """Analytics aggregations over the analytics microservice metric feed."""

    def __init__(
        self,
        analytics_base_url: str = "",
        timeout_seconds: float = 2.0,
        fail_open: bool = True,
    ) -> None:
        self.analytics_base_url = analytics_base_url.strip().rstrip("/")
        self._enabled = bool(self.analytics_base_url)
        self._timeout_seconds = timeout_seconds
        self._fail_open = fail_open
        self._client: httpx.AsyncClient | None = None

    async def connect(self) -> None:
        if self._enabled and self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout_seconds)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def get_conversation_insights(self, conversation_id: str) -> ConversationInsights:
        metrics = await self._fetch_metrics(limit=5000)
        rows = [item for item in metrics if str(item.get("conversation_id", "")).strip() == conversation_id]
        if not rows:
            return ConversationInsights(
                conversation_id=conversation_id,
                total_turns=0,
                avg_response_time_ms=0.0,
                sentiment_score=0.0,
                topics=[],
                user_satisfaction=None,
                language="unknown",
                duration_seconds=0.0,
            )

        latencies = [self._as_float(item.get("latency_ms")) for item in rows]
        sentiments = [self._as_float(self._metadata(item).get("sentiment_score")) for item in rows]
        satisfactions = [
            self._as_float(self._metadata(item).get("user_satisfaction")) for item in rows if self._metadata(item)
        ]

        topics: list[str] = []
        languages: list[str] = []
        timestamps: list[datetime] = []
        for item in rows:
            metadata = self._metadata(item)
            topic_value = metadata.get("topics") or metadata.get("topic")
            if isinstance(topic_value, list):
                topics.extend(str(topic).strip() for topic in topic_value if str(topic).strip())
            elif isinstance(topic_value, str) and topic_value.strip():
                topics.append(topic_value.strip())
            language = str(metadata.get("language", "")).strip().lower()
            if language:
                languages.append(language)
            occurred_at = self._parse_datetime(item.get("occurred_at"))
            if occurred_at is not None:
                timestamps.append(occurred_at)

        unique_topics = list(dict.fromkeys(topics))
        duration_seconds = 0.0
        if timestamps:
            duration_seconds = max(0.0, (max(timestamps) - min(timestamps)).total_seconds())

        dominant_language = Counter(languages).most_common(1)[0][0] if languages else "unknown"
        satisfaction = round(mean(satisfactions), 3) if satisfactions else None
        sentiment = round(mean([value for value in sentiments if value is not None]), 3) if any(
            value is not None for value in sentiments
        ) else 0.0

        return ConversationInsights(
            conversation_id=conversation_id,
            total_turns=len(rows),
            avg_response_time_ms=round(mean([value for value in latencies if value is not None]), 3),
            sentiment_score=sentiment,
            topics=unique_topics[:20],
            user_satisfaction=satisfaction,
            language=dominant_language,
            duration_seconds=round(duration_seconds, 3),
        )

    async def get_usage_analytics(
        self,
        start_date: datetime,
        end_date: datetime,
        user_id: str | None = None,
        org_id: str | None = None,
    ) -> UsageAnalytics:
        filtered = self._filter_metrics(
            await self._fetch_metrics(limit=5000),
            start_date=start_date,
            end_date=end_date,
            user_id=user_id,
            org_id=org_id,
        )
        if not filtered:
            return UsageAnalytics(
                period_start=start_date,
                period_end=end_date,
                total_conversations=0,
                total_turns=0,
                total_tokens=0,
                unique_users=0,
                avg_conversation_length=0.0,
                peak_hour=0,
                top_models={},
            )

        conversation_ids = {str(item.get("conversation_id", "")).strip() for item in filtered if item.get("conversation_id")}
        user_ids = {
            str(self._metadata(item).get("owner", "")).strip().lower()
            for item in filtered
            if str(self._metadata(item).get("owner", "")).strip()
        }
        total_turns = len(filtered)
        total_tokens = sum(
            self._as_int(item.get("tokens_in")) + self._as_int(item.get("tokens_out"))
            for item in filtered
        )
        avg_length = float(total_turns) / float(len(conversation_ids)) if conversation_ids else 0.0

        hour_counts = Counter()
        model_counts = Counter()
        for item in filtered:
            occurred_at = self._parse_datetime(item.get("occurred_at"))
            if occurred_at is not None:
                hour_counts[occurred_at.hour] += 1
            model_counts[self._extract_model(item)] += 1
        peak_hour = hour_counts.most_common(1)[0][0] if hour_counts else 0

        return UsageAnalytics(
            period_start=start_date,
            period_end=end_date,
            total_conversations=len(conversation_ids),
            total_turns=total_turns,
            total_tokens=total_tokens,
            unique_users=len(user_ids),
            avg_conversation_length=round(avg_length, 3),
            peak_hour=peak_hour,
            top_models=dict(model_counts.most_common(10)),
        )

    async def predict_usage(self, days_ahead: int = 7) -> dict[str, Any]:
        rows = await self._fetch_metrics(limit=5000)
        by_day: dict[datetime, dict[str, int]] = defaultdict(lambda: {"conversations": 0, "tokens": 0})
        for row in rows:
            occurred_at = self._parse_datetime(row.get("occurred_at"))
            if occurred_at is None:
                continue
            day = occurred_at.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
            by_day[day]["conversations"] += 1
            by_day[day]["tokens"] += self._as_int(row.get("tokens_in")) + self._as_int(row.get("tokens_out"))

        if by_day:
            days = sorted(by_day.keys())
            conversations_series = [by_day[day]["conversations"] for day in days]
            tokens_series = [by_day[day]["tokens"] for day in days]
            baseline_conversations = conversations_series[-1]
            baseline_tokens = tokens_series[-1]
            conversation_deltas = [
                conversations_series[index] - conversations_series[index - 1]
                for index in range(1, len(conversations_series))
            ]
            token_deltas = [
                tokens_series[index] - tokens_series[index - 1]
                for index in range(1, len(tokens_series))
            ]
            step_conversations = int(round(mean(conversation_deltas))) if conversation_deltas else 0
            step_tokens = int(round(mean(token_deltas))) if token_deltas else 0
            base_date = days[-1]
        else:
            baseline_conversations = 0
            baseline_tokens = 0
            step_conversations = 0
            step_tokens = 0
            base_date = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)

        predictions = []
        for day in range(1, days_ahead + 1):
            projected_conversations = max(0, baseline_conversations + (step_conversations * day))
            projected_tokens = max(0, baseline_tokens + (step_tokens * day))
            predictions.append(
                {
                    "date": (base_date + timedelta(days=day)).isoformat(),
                    "predicted_conversations": projected_conversations,
                    "predicted_tokens": projected_tokens,
                    "confidence": round(max(0.3, 0.95 - (0.07 * day)), 3),
                }
            )

        return {
            "predictions": predictions,
            "model": "linear-trend-forecast",
            "generated_at": datetime.now(UTC).isoformat(),
        }

    async def detect_anomalies(self, metric: str, window_hours: int = 24) -> list[dict[str, Any]]:
        end_time = datetime.now(UTC)
        start_time = end_time - timedelta(hours=window_hours)
        filtered = self._filter_metrics(
            await self._fetch_metrics(limit=5000),
            start_date=start_time,
            end_date=end_time,
            user_id=None,
            org_id=None,
        )
        grouped: dict[datetime, list[dict[str, Any]]] = defaultdict(list)
        for item in filtered:
            occurred_at = self._parse_datetime(item.get("occurred_at"))
            if occurred_at is None:
                continue
            bucket = occurred_at.replace(minute=0, second=0, microsecond=0)
            grouped[bucket].append(item)

        values: list[tuple[datetime, float]] = []
        for bucket, items in grouped.items():
            if metric == "latency_ms":
                bucket_values = [self._as_float(item.get("latency_ms")) or 0.0 for item in items]
                values.append((bucket, float(mean(bucket_values))))
            elif metric in {"tokens", "token_usage"}:
                total = sum(self._as_int(item.get("tokens_in")) + self._as_int(item.get("tokens_out")) for item in items)
                values.append((bucket, float(total)))
            else:
                values.append((bucket, float(len(items))))

        if len(values) < 3:
            return []

        numeric_values = [value for _, value in values]
        baseline = mean(numeric_values)
        deviation = pstdev(numeric_values)
        if deviation <= 0:
            return []

        anomalies: list[dict[str, Any]] = []
        for bucket, value in sorted(values):
            z_score = abs(value - baseline) / deviation
            if z_score < 2.0:
                continue
            severity = "high" if z_score >= 3.0 else "medium"
            anomalies.append(
                {
                    "timestamp": bucket.isoformat(),
                    "metric": metric,
                    "value": round(value, 3),
                    "expected_range": [
                        round(baseline - (2 * deviation), 3),
                        round(baseline + (2 * deviation), 3),
                    ],
                    "severity": severity,
                    "description": f"{metric} deviated from rolling baseline",
                }
            )
        return anomalies

    async def get_cost_breakdown(
        self,
        start_date: datetime,
        end_date: datetime,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        filtered = self._filter_metrics(
            await self._fetch_metrics(limit=5000),
            start_date=start_date,
            end_date=end_date,
            user_id=user_id,
            org_id=None,
        )

        by_model: dict[str, float] = defaultdict(float)
        by_operation: dict[str, float] = defaultdict(float)
        by_user: dict[str, float] = defaultdict(float)

        for item in filtered:
            model = self._extract_model(item)
            source = str(item.get("source", "unknown")).strip().lower() or "unknown"
            owner = str(self._metadata(item).get("owner", "unknown")).strip().lower() or "unknown"
            tokens = self._as_int(item.get("tokens_in")) + self._as_int(item.get("tokens_out"))
            price = DEFAULT_MODEL_PRICES_PER_1K_TOKENS.get(model, DEFAULT_MODEL_PRICES_PER_1K_TOKENS["unknown"])
            cost = (float(tokens) / 1000.0) * price
            by_model[model] += cost
            by_operation[source] += cost
            by_user[owner] += cost

        total_cost = sum(by_model.values())
        return {
            "period": {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
            },
            "total_cost": round(total_cost, 6),
            "by_model": {key: round(value, 6) for key, value in sorted(by_model.items())},
            "by_operation": {key: round(value, 6) for key, value in sorted(by_operation.items())},
            "by_user": {key: round(value, 6) for key, value in sorted(by_user.items())},
        }

    async def _fetch_metrics(self, *, limit: int) -> list[dict[str, Any]]:
        if not self._enabled:
            return []
        client = self._client
        if client is None:
            await self.connect()
            client = self._client
        if client is None:
            return []

        try:
            response = await client.get(
                f"{self.analytics_base_url}/v1/metrics/conversations/recent",
                params={"limit": max(1, min(limit, 5000))},
            )
            response.raise_for_status()
            payload = response.json()
            items = payload.get("items")
            if isinstance(items, list):
                return [item for item in items if isinstance(item, dict)]
            return []
        except Exception:
            if self._fail_open:
                return []
            raise

    @staticmethod
    def _filter_metrics(
        metrics: list[dict[str, Any]],
        *,
        start_date: datetime,
        end_date: datetime,
        user_id: str | None,
        org_id: str | None,
    ) -> list[dict[str, Any]]:
        normalized_user = user_id.strip().lower() if isinstance(user_id, str) and user_id.strip() else None
        normalized_org = org_id.strip() if isinstance(org_id, str) and org_id.strip() else None
        start = start_date.astimezone(UTC)
        end = end_date.astimezone(UTC)
        filtered: list[dict[str, Any]] = []
        for item in metrics:
            occurred_at = AdvancedAnalyticsService._parse_datetime(item.get("occurred_at"))
            if occurred_at is None or occurred_at < start or occurred_at > end:
                continue
            metadata = AdvancedAnalyticsService._metadata(item)
            owner = str(metadata.get("owner", "")).strip().lower()
            item_org = str(metadata.get("org_id", "")).strip()
            if normalized_user and owner != normalized_user:
                continue
            if normalized_org and item_org != normalized_org:
                continue
            filtered.append(item)
        return filtered

    @staticmethod
    def _metadata(item: dict[str, Any]) -> dict[str, Any]:
        metadata = item.get("metadata")
        return metadata if isinstance(metadata, dict) else {}

    @staticmethod
    def _extract_model(item: dict[str, Any]) -> str:
        metadata = AdvancedAnalyticsService._metadata(item)
        candidates = (
            metadata.get("model"),
            metadata.get("model_name"),
            metadata.get("conversation_model"),
            metadata.get("selected_model"),
        )
        for candidate in candidates:
            value = str(candidate or "").strip()
            if value:
                return value
        return "unknown"

    @staticmethod
    def _parse_datetime(value: Any) -> datetime | None:
        if isinstance(value, datetime):
            return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
        if not isinstance(value, str):
            return None
        raw = value.strip()
        if not raw:
            return None
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)

    @staticmethod
    def _as_int(value: Any) -> int:
        if isinstance(value, bool):
            return 0
        if isinstance(value, int):
            return max(0, value)
        if isinstance(value, float):
            return max(0, int(value))
        if isinstance(value, str):
            try:
                return max(0, int(float(value.strip())))
            except ValueError:
                return 0
        return 0

    @staticmethod
    def _as_float(value: Any) -> float | None:
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return None
            try:
                return float(raw)
            except ValueError:
                return None
        return None

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.core.config import APIKeyPolicy
from app.services.api_key_registry import APIKeyRegistry, build_auth_identifier


class FakeRedis:
    def __init__(self, values: dict[str, str]) -> None:
        self.values = values
        self.get_calls: list[str] = []
        self.set_calls: list[tuple[str, str]] = []
        self.delete_calls: list[str] = []

    async def get(self, key: str) -> str | None:
        self.get_calls.append(key)
        return self.values.get(key)

    async def set(self, key: str, value: str) -> None:
        self.set_calls.append((key, value))
        self.values[key] = value

    async def delete(self, key: str) -> None:
        self.delete_calls.append(key)
        self.values.pop(key, None)


def test_static_revoked_policy_is_denied() -> None:
    async def run_test() -> None:
        registry = APIKeyRegistry(
            policies={
                "k1": APIKeyPolicy(scopes=frozenset({"*"}), revoked=True),
            },
            redis_url="redis://localhost:6379/0",
        )
        assert await registry.is_revoked(
            api_key="k1",
            policy=registry.policies["k1"],
        )

    asyncio.run(run_test())


def test_redis_revocation_is_cached() -> None:
    async def run_test() -> None:
        key = "k-cache"
        policy = APIKeyPolicy(scopes=frozenset({"*"}), kid="kid-cache")
        registry = APIKeyRegistry(
            policies={key: policy},
            redis_url="redis://localhost:6379/0",
            cache_ttl_seconds=30,
        )
        identifier = build_auth_identifier(api_key=key, kid=policy.kid)
        redis_key = f"voiceforge:auth:revoked:{identifier}"
        fake_redis = FakeRedis({redis_key: "1"})
        registry._redis = fake_redis  # type: ignore[attr-defined]

        first = await registry.is_revoked(api_key=key, policy=policy)
        second = await registry.is_revoked(api_key=key, policy=policy)
        assert first is True
        assert second is True
        assert fake_redis.get_calls.count(redis_key) == 1

    asyncio.run(run_test())


def test_redis_expiration_override_enforced() -> None:
    async def run_test() -> None:
        key = "k-exp"
        policy = APIKeyPolicy(scopes=frozenset({"*"}), kid="kid-exp")
        registry = APIKeyRegistry(
            policies={key: policy},
            redis_url="redis://localhost:6379/0",
        )
        identifier = build_auth_identifier(api_key=key, kid=policy.kid)
        redis_key = f"voiceforge:auth:expires:{identifier}"
        fake_redis = FakeRedis({redis_key: "2020-01-01T00:00:00Z"})
        registry._redis = fake_redis  # type: ignore[attr-defined]

        assert await registry.is_expired(api_key=key, policy=policy)

    asyncio.run(run_test())


def test_runtime_revocation_update_uses_redis_key() -> None:
    async def run_test() -> None:
        key = "k-runtime"
        policy = APIKeyPolicy(scopes=frozenset({"*"}), kid="kid-runtime")
        registry = APIKeyRegistry(
            policies={key: policy},
            redis_url="redis://localhost:6379/0",
        )
        fake_redis = FakeRedis({})
        registry._redis = fake_redis  # type: ignore[attr-defined]

        identifier = build_auth_identifier(api_key=key, kid=policy.kid)
        redis_key = f"voiceforge:auth:revoked:{identifier}"

        await registry.set_revoked(identifier=identifier, revoked=True)
        assert fake_redis.set_calls[-1] == (redis_key, "1")
        assert await registry.is_revoked(api_key=key, policy=policy)

        await registry.set_revoked(identifier=identifier, revoked=False)
        assert fake_redis.delete_calls[-1] == redis_key

    asyncio.run(run_test())


def test_static_expiration_enforced() -> None:
    async def run_test() -> None:
        key = "k-static-exp"
        policy = APIKeyPolicy(
            scopes=frozenset({"*"}),
            expires_at=datetime.now(UTC) - timedelta(days=1),
        )
        registry = APIKeyRegistry(
            policies={key: policy},
            redis_url="redis://localhost:6379/0",
        )
        assert await registry.is_expired(api_key=key, policy=policy)

    asyncio.run(run_test())


def test_build_auth_identifier_trims_and_rejects_blank_values() -> None:
    assert build_auth_identifier(kid="  kid-v1  ") == "kid:kid-v1"

    expected = build_auth_identifier(api_key="api-key")
    assert build_auth_identifier(api_key="  api-key  ") == expected

    with pytest.raises(ValueError):
        build_auth_identifier(api_key="   ")


def test_build_identifier_prefers_kid_for_rotated_keys() -> None:
    registry = APIKeyRegistry(
        policies={
            "rot-key": APIKeyPolicy(scopes=frozenset({"write"}), kid="kid-rot"),
        },
        redis_url="redis://localhost:6379/0",
    )

    assert registry.build_identifier(api_key="rot-key", key_id=None) == "kid:kid-rot"
    assert registry.build_identifier(api_key="rot-key", key_id="kid-override") == "kid:kid-override"
    assert registry.build_identifier(api_key="unknown-key", key_id=None).startswith("key:")


def test_create_key_registers_runtime_policy_and_lists_state() -> None:
    async def run_test() -> None:
        registry = APIKeyRegistry(
            policies={
                "admin-key": APIKeyPolicy(scopes=frozenset({"admin"}), kid="kid-admin"),
            },
            redis_url="redis://localhost:6379/0",
        )

        api_key, policy = await registry.create_key(
            scopes=["read", "write"],
            key_id="kid-runtime",
        )
        assert api_key.startswith("vfk_")
        assert policy.kid == "kid-runtime"
        assert policy.scopes == frozenset({"read", "write"})

        state = await registry.get_effective_state(api_key=api_key, key_id="kid-runtime")
        assert state["identifier"] == "kid:kid-runtime"
        assert state["revoked"] is False
        assert state["expired"] is False

        items = await registry.list_key_states()
        runtime_item = next(item for item in items if item["identifier"] == "kid:kid-runtime")
        assert runtime_item["scopes"] == ["read", "write"]
        assert runtime_item["revoked"] is False

    asyncio.run(run_test())


def test_create_key_rejects_duplicate_key_id() -> None:
    async def run_test() -> None:
        registry = APIKeyRegistry(
            policies={
                "existing": APIKeyPolicy(scopes=frozenset({"read"}), kid="kid-existing"),
            },
            redis_url="redis://localhost:6379/0",
        )
        with pytest.raises(ValueError, match="already exists"):
            await registry.create_key(scopes=["write"], key_id="kid-existing")

    asyncio.run(run_test())

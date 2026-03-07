from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from threading import Lock
from typing import Any
from uuid import uuid4


class MongoVoiceAssetStore:
    def __init__(self, *, mongo_url: str, database_name: str) -> None:
        self._mongo_url = mongo_url
        self._database_name = database_name
        self._client: Any | None = None
        self._database: Any | None = None
        self._enrollments: Any | None = None
        self._profiles: Any | None = None
        self._lock = Lock()

    def connect(self) -> None:
        with self._lock:
            if self._client is not None:
                return
            try:
                from pymongo import MongoClient
            except ImportError as exc:
                raise RuntimeError(
                    "MongoDB backend requires pymongo. Install dependencies for Backend/orchestrator first."
                ) from exc

            client = MongoClient(self._mongo_url)
            database = client[self._database_name]
            self._client = client
            self._database = database
            self._enrollments = database["voice_enrollments"]
            self._profiles = database["voice_profiles"]
            self._create_schema_locked()

    def close(self) -> None:
        with self._lock:
            if self._client is not None:
                self._client.close()
            self._client = None
            self._database = None
            self._enrollments = None
            self._profiles = None

    def create_enrollment(
        self,
        *,
        user_id: str,
        sample_b64: str,
        content_type: str,
        sample_rate_hz: int | None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        normalized_user = user_id.strip().lower()
        normalized_sample = sample_b64.strip()
        if not normalized_user:
            raise ValueError("user_id is required")
        if not normalized_sample:
            raise ValueError("sample_b64 is required")

        enrollment_id = str(uuid4())
        created_at = datetime.now(UTC).isoformat()
        normalized_content_type = content_type.strip() or "audio/wav"
        sample_hash = hashlib.sha256(normalized_sample.encode("utf-8")).hexdigest()

        doc = {
            "_id": enrollment_id,
            "enrollment_id": enrollment_id,
            "user_id": normalized_user,
            "content_type": normalized_content_type,
            "sample_rate_hz": sample_rate_hz,
            "sample_b64": normalized_sample,
            "sample_sha256": sample_hash,
            "metadata": dict(metadata or {}),
            "created_at": created_at,
        }
        with self._lock:
            enrollments, _ = self._require_collections()
            enrollments.insert_one(doc)

        return {
            "enrollment_id": enrollment_id,
            "user_id": normalized_user,
            "content_type": normalized_content_type,
            "sample_rate_hz": sample_rate_hz,
            "sample_sha256": sample_hash,
            "created_at": created_at,
        }

    def list_enrollments(self, *, user_id: str, limit: int = 100) -> list[dict[str, Any]]:
        normalized_user = user_id.strip().lower()
        bounded = max(1, min(limit, 1000))
        with self._lock:
            enrollments, _ = self._require_collections()
            cursor = (
                enrollments.find(
                    {"user_id": normalized_user},
                    {
                        "_id": 0,
                        "enrollment_id": 1,
                        "user_id": 1,
                        "content_type": 1,
                        "sample_rate_hz": 1,
                        "sample_sha256": 1,
                        "metadata": 1,
                        "created_at": 1,
                    },
                )
                .sort("created_at", -1)
                .limit(bounded)
            )
            rows = list(cursor)
        return [self._serialize_enrollment(row) for row in rows]

    def get_enrollment(self, *, enrollment_id: str, user_id: str) -> dict[str, Any] | None:
        normalized_user = user_id.strip().lower()
        with self._lock:
            enrollments, _ = self._require_collections()
            row = enrollments.find_one(
                {"_id": enrollment_id, "user_id": normalized_user},
                {
                    "_id": 0,
                    "enrollment_id": 1,
                    "user_id": 1,
                    "content_type": 1,
                    "sample_rate_hz": 1,
                    "sample_sha256": 1,
                    "metadata": 1,
                    "created_at": 1,
                },
            )
        if row is None:
            return None
        return self._serialize_enrollment(row)

    def delete_enrollment(self, *, enrollment_id: str, user_id: str) -> bool:
        normalized_user = user_id.strip().lower()
        updated_at = datetime.now(UTC).isoformat()
        with self._lock:
            enrollments, profiles = self._require_collections()
            result = enrollments.delete_one({"_id": enrollment_id, "user_id": normalized_user})
            if result.deleted_count == 0:
                return False
            profiles.update_many(
                {"user_id": normalized_user, "enrollment_ids": enrollment_id},
                {
                    "$pull": {"enrollment_ids": enrollment_id},
                    "$set": {"updated_at": updated_at},
                },
            )
        return True

    def create_profile(
        self,
        *,
        user_id: str,
        name: str,
        enrollment_ids: list[str],
        seed_sample_b64: str | None,
        is_public: bool,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        normalized_user = user_id.strip().lower()
        normalized_name = name.strip()
        if not normalized_user:
            raise ValueError("user_id is required")
        if not normalized_name:
            raise ValueError("name is required")

        unique_ids: list[str] = []
        seen: set[str] = set()
        for enrollment_id in enrollment_ids:
            candidate = enrollment_id.strip()
            if not candidate or candidate in seen:
                continue
            if self.get_enrollment(enrollment_id=candidate, user_id=normalized_user) is None:
                raise ValueError(f"enrollment not found: {candidate}")
            unique_ids.append(candidate)
            seen.add(candidate)

        profile_id = str(uuid4())
        created_at = datetime.now(UTC).isoformat()
        doc = {
            "_id": profile_id,
            "profile_id": profile_id,
            "user_id": normalized_user,
            "name": normalized_name,
            "enrollment_ids": unique_ids,
            "seed_sample_b64": seed_sample_b64.strip() if isinstance(seed_sample_b64, str) else None,
            "is_public": bool(is_public),
            "metadata": dict(metadata or {}),
            "created_at": created_at,
            "updated_at": created_at,
        }
        with self._lock:
            _, profiles = self._require_collections()
            profiles.insert_one(doc)

        profile = self.get_profile(profile_id=profile_id, requester_user_id=normalized_user)
        assert profile is not None
        return profile

    def get_profile(self, *, profile_id: str, requester_user_id: str) -> dict[str, Any] | None:
        normalized_user = requester_user_id.strip().lower()
        with self._lock:
            _, profiles = self._require_collections()
            row = profiles.find_one(
                {"_id": profile_id},
                {
                    "_id": 0,
                    "profile_id": 1,
                    "user_id": 1,
                    "name": 1,
                    "enrollment_ids": 1,
                    "is_public": 1,
                    "metadata": 1,
                    "created_at": 1,
                    "updated_at": 1,
                },
            )
        if row is None:
            return None
        owner = str(row.get("user_id", ""))
        is_public = bool(row.get("is_public", False))
        if owner != normalized_user and not is_public:
            return None
        return self._serialize_profile(row)

    def list_profiles(
        self,
        *,
        requester_user_id: str,
        include_public: bool = True,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        normalized_user = requester_user_id.strip().lower()
        bounded = max(1, min(limit, 1000))
        if include_public:
            query: dict[str, Any] = {
                "$or": [
                    {"user_id": normalized_user},
                    {"is_public": True},
                ]
            }
        else:
            query = {"user_id": normalized_user}

        with self._lock:
            _, profiles = self._require_collections()
            cursor = (
                profiles.find(
                    query,
                    {
                        "_id": 0,
                        "profile_id": 1,
                        "user_id": 1,
                        "name": 1,
                        "enrollment_ids": 1,
                        "is_public": 1,
                        "metadata": 1,
                        "created_at": 1,
                        "updated_at": 1,
                    },
                )
                .sort("updated_at", -1)
                .limit(bounded)
            )
            rows = list(cursor)
        return [self._serialize_profile(row) for row in rows]

    def set_profile_visibility(self, *, profile_id: str, user_id: str, is_public: bool) -> dict[str, Any]:
        normalized_user = user_id.strip().lower()
        updated_at = datetime.now(UTC).isoformat()
        with self._lock:
            _, profiles = self._require_collections()
            result = profiles.update_one(
                {"_id": profile_id, "user_id": normalized_user},
                {
                    "$set": {
                        "is_public": bool(is_public),
                        "updated_at": updated_at,
                    }
                },
            )
        if result.matched_count == 0:
            raise ValueError("profile not found")
        profile = self.get_profile(profile_id=profile_id, requester_user_id=normalized_user)
        assert profile is not None
        return profile

    def export_owner_data(self, *, user_id: str, limit: int = 500) -> dict[str, list[dict[str, Any]]]:
        normalized_user = user_id.strip().lower()
        if not normalized_user:
            return {"enrollments": [], "profiles": []}
        bounded = max(1, min(limit, 5000))
        return {
            "enrollments": self.list_enrollments(user_id=normalized_user, limit=bounded),
            "profiles": self.list_profiles(
                requester_user_id=normalized_user,
                include_public=True,
                limit=bounded,
            ),
        }

    def delete_owner_data(self, *, user_id: str) -> dict[str, int]:
        normalized_user = user_id.strip().lower()
        if not normalized_user:
            return {
                "deleted_enrollments": 0,
                "deleted_profiles": 0,
            }

        with self._lock:
            enrollments, profiles = self._require_collections()
            enrollment_count = enrollments.count_documents({"user_id": normalized_user})
            profile_count = profiles.count_documents({"user_id": normalized_user})
            profiles.delete_many({"user_id": normalized_user})
            enrollments.delete_many({"user_id": normalized_user})

        return {
            "deleted_enrollments": int(enrollment_count),
            "deleted_profiles": int(profile_count),
        }

    def _create_schema_locked(self) -> None:
        enrollments, profiles = self._require_collections()
        enrollments.create_index([("user_id", 1), ("created_at", -1)], name="idx_voice_enrollments_user_created")
        profiles.create_index([("user_id", 1), ("updated_at", -1)], name="idx_voice_profiles_user_updated")
        profiles.create_index([("is_public", 1), ("updated_at", -1)], name="idx_voice_profiles_public")

    def _serialize_enrollment(self, row: dict[str, Any]) -> dict[str, Any]:
        metadata = row.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}
        return {
            "enrollment_id": str(row.get("enrollment_id", "")),
            "user_id": str(row.get("user_id", "")),
            "content_type": str(row.get("content_type", "audio/wav")),
            "sample_rate_hz": row.get("sample_rate_hz"),
            "sample_sha256": str(row.get("sample_sha256", "")),
            "metadata": metadata,
            "created_at": str(row.get("created_at", "")),
        }

    def _serialize_profile(self, row: dict[str, Any]) -> dict[str, Any]:
        metadata = row.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}
        raw_enrollment_ids = row.get("enrollment_ids")
        if isinstance(raw_enrollment_ids, list):
            enrollment_ids = [str(item) for item in raw_enrollment_ids]
        else:
            enrollment_ids = []
        return {
            "profile_id": str(row.get("profile_id", "")),
            "user_id": str(row.get("user_id", "")),
            "name": str(row.get("name", "")),
            "enrollment_ids": enrollment_ids,
            "is_public": bool(row.get("is_public", False)),
            "metadata": metadata,
            "created_at": str(row.get("created_at", "")),
            "updated_at": str(row.get("updated_at", "")),
        }

    def _require_collections(self) -> tuple[Any, Any]:
        if self._enrollments is None or self._profiles is None:
            raise RuntimeError("voice asset store is not connected")
        return self._enrollments, self._profiles

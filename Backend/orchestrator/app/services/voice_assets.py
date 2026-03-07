from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from threading import Lock
from typing import Any
from uuid import uuid4


class VoiceAssetStore:
    def __init__(self, *, db_path: str) -> None:
        self._db_path = db_path
        self._connection: sqlite3.Connection | None = None
        self._lock = Lock()

    def connect(self) -> None:
        with self._lock:
            if self._connection is not None:
                return
            
            if self._db_path != ":memory:":
                from pathlib import Path
                Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)

            connection = sqlite3.connect(self._db_path, check_same_thread=False)
            connection.row_factory = sqlite3.Row
            self._connection = connection
            self._create_schema_locked()

    def close(self) -> None:
        with self._lock:
            if self._connection is not None:
                self._connection.close()
                self._connection = None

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
        sample_hash = hashlib.sha256(normalized_sample.encode("utf-8")).hexdigest()
        with self._lock:
            self._write_locked(
                """
                INSERT INTO voice_enrollments (
                    enrollment_id,
                    user_id,
                    content_type,
                    sample_rate_hz,
                    sample_b64,
                    sample_sha256,
                    metadata,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    enrollment_id,
                    normalized_user,
                    content_type.strip() or "audio/wav",
                    sample_rate_hz,
                    normalized_sample,
                    sample_hash,
                    json.dumps(metadata or {}),
                    created_at,
                ),
            )

        return {
            "enrollment_id": enrollment_id,
            "user_id": normalized_user,
            "content_type": content_type.strip() or "audio/wav",
            "sample_rate_hz": sample_rate_hz,
            "sample_sha256": sample_hash,
            "created_at": created_at,
        }

    def list_enrollments(self, *, user_id: str, limit: int = 100) -> list[dict[str, Any]]:
        normalized_user = user_id.strip().lower()
        bounded = max(1, min(limit, 1000))
        with self._lock:
            rows = self._fetchall_locked(
                """
                SELECT
                    enrollment_id,
                    user_id,
                    content_type,
                    sample_rate_hz,
                    sample_sha256,
                    metadata,
                    created_at
                FROM voice_enrollments
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (normalized_user, bounded),
            )
        return [self._serialize_with_metadata(row) for row in rows]

    def get_enrollment(self, *, enrollment_id: str, user_id: str) -> dict[str, Any] | None:
        normalized_user = user_id.strip().lower()
        with self._lock:
            row = self._fetchone_locked(
                """
                SELECT
                    enrollment_id,
                    user_id,
                    content_type,
                    sample_rate_hz,
                    sample_sha256,
                    metadata,
                    created_at
                FROM voice_enrollments
                WHERE enrollment_id = ? AND user_id = ?
                """,
                (enrollment_id, normalized_user),
            )
        if row is None:
            return None
        return self._serialize_with_metadata(row)

    def delete_enrollment(self, *, enrollment_id: str, user_id: str) -> bool:
        normalized_user = user_id.strip().lower()
        with self._lock:
            existing = self._fetchone_locked(
                "SELECT enrollment_id FROM voice_enrollments WHERE enrollment_id = ? AND user_id = ?",
                (enrollment_id, normalized_user),
            )
            if existing is None:
                return False
            self._write_locked(
                "DELETE FROM voice_enrollments WHERE enrollment_id = ? AND user_id = ?",
                (enrollment_id, normalized_user),
            )
            profiles = self._fetchall_locked(
                """
                SELECT profile_id, enrollment_ids
                FROM voice_profiles
                WHERE user_id = ?
                """,
                (normalized_user,),
            )
            for profile in profiles:
                raw_ids = profile.get("enrollment_ids")
                parsed_ids: list[str]
                if isinstance(raw_ids, list):
                    parsed_ids = [str(item) for item in raw_ids]
                elif isinstance(raw_ids, str):
                    try:
                        decoded = json.loads(raw_ids)
                        parsed_ids = [str(item) for item in decoded] if isinstance(decoded, list) else []
                    except Exception:
                        parsed_ids = []
                else:
                    parsed_ids = []
                updated_ids = [value for value in parsed_ids if value != enrollment_id]
                self._write_locked(
                    """
                    UPDATE voice_profiles
                    SET enrollment_ids = ?, updated_at = ?
                    WHERE profile_id = ?
                    """,
                    (
                        json.dumps(updated_ids),
                        datetime.now(UTC).isoformat(),
                        str(profile["profile_id"]),
                    ),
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
        with self._lock:
            self._write_locked(
                """
                INSERT INTO voice_profiles (
                    profile_id,
                    user_id,
                    name,
                    enrollment_ids,
                    seed_sample_b64,
                    is_public,
                    metadata,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    normalized_user,
                    normalized_name,
                    json.dumps(unique_ids),
                    seed_sample_b64.strip() if isinstance(seed_sample_b64, str) else None,
                    1 if is_public else 0,
                    json.dumps(metadata or {}),
                    created_at,
                    created_at,
                ),
            )
        profile = self.get_profile(profile_id=profile_id, requester_user_id=normalized_user)
        assert profile is not None
        return profile

    def get_profile(self, *, profile_id: str, requester_user_id: str) -> dict[str, Any] | None:
        normalized_user = requester_user_id.strip().lower()
        with self._lock:
            row = self._fetchone_locked(
                """
                SELECT
                    profile_id,
                    user_id,
                    name,
                    enrollment_ids,
                    is_public,
                    metadata,
                    created_at,
                    updated_at
                FROM voice_profiles
                WHERE profile_id = ?
                """,
                (profile_id,),
            )
        if row is None:
            return None
        owner = str(row["user_id"])
        is_public = bool(row["is_public"])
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
            sql = """
                SELECT
                    profile_id,
                    user_id,
                    name,
                    enrollment_ids,
                    is_public,
                    metadata,
                    created_at,
                    updated_at
                FROM voice_profiles
                WHERE user_id = ? OR is_public = 1
                ORDER BY updated_at DESC
                LIMIT ?
            """
            params: tuple[Any, ...] = (normalized_user, bounded)
        else:
            sql = """
                SELECT
                    profile_id,
                    user_id,
                    name,
                    enrollment_ids,
                    is_public,
                    metadata,
                    created_at,
                    updated_at
                FROM voice_profiles
                WHERE user_id = ?
                ORDER BY updated_at DESC
                LIMIT ?
            """
            params = (normalized_user, bounded)
        with self._lock:
            rows = self._fetchall_locked(sql, params)
        return [self._serialize_profile(row) for row in rows]

    def set_profile_visibility(self, *, profile_id: str, user_id: str, is_public: bool) -> dict[str, Any]:
        normalized_user = user_id.strip().lower()
        with self._lock:
            existing = self._fetchone_locked(
                "SELECT profile_id FROM voice_profiles WHERE profile_id = ? AND user_id = ?",
                (profile_id, normalized_user),
            )
            if existing is None:
                raise ValueError("profile not found")
            self._write_locked(
                """
                UPDATE voice_profiles
                SET is_public = ?, updated_at = ?
                WHERE profile_id = ? AND user_id = ?
                """,
                (1 if is_public else 0, datetime.now(UTC).isoformat(), profile_id, normalized_user),
            )
        profile = self.get_profile(profile_id=profile_id, requester_user_id=normalized_user)
        assert profile is not None
        return profile

    def update_profile(
        self,
        *,
        profile_id: str,
        user_id: str,
        name: str | None = None,
        enrollment_ids: list[str] | None = None,
        is_public: bool | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        normalized_user = user_id.strip().lower()
        with self._lock:
            existing = self._fetchone_locked(
                "SELECT * FROM voice_profiles WHERE profile_id = ? AND user_id = ?",
                (profile_id, normalized_user),
            )
            if existing is None:
                raise ValueError("profile not found")

            updates = []
            params = []

            if name is not None:
                updates.append("name = ?")
                params.append(name.strip())
            if enrollment_ids is not None:
                updates.append("enrollment_ids = ?")
                params.append(json.dumps(enrollment_ids))
            if is_public is not None:
                updates.append("is_public = ?")
                params.append(1 if is_public else 0)
            if metadata is not None:
                current_meta = json.loads(existing["metadata"]) if isinstance(existing["metadata"], str) else {}
                current_meta.update(metadata)
                updates.append("metadata = ?")
                params.append(json.dumps(current_meta))

            if not updates:
                return self._serialize_profile(existing)

            updates.append("updated_at = ?")
            params.append(datetime.now(UTC).isoformat())
            params.append(profile_id)
            params.append(normalized_user)

            sql = f"UPDATE voice_profiles SET {', '.join(updates)} WHERE profile_id = ? AND user_id = ?"
            self._write_locked(sql, tuple(params))

        profile = self.get_profile(profile_id=profile_id, requester_user_id=normalized_user)
        assert profile is not None
        return profile

    def delete_profile(self, *, profile_id: str, user_id: str) -> bool:
        normalized_user = user_id.strip().lower()
        with self._lock:
            existing = self._fetchone_locked(
                "SELECT profile_id FROM voice_profiles WHERE profile_id = ? AND user_id = ?",
                (profile_id, normalized_user),
            )
            if existing is None:
                return False
            self._write_locked(
                "DELETE FROM voice_profiles WHERE profile_id = ? AND user_id = ?",
                (profile_id, normalized_user),
            )
        return True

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
            enrollment_row = self._fetchone_locked(
                "SELECT COUNT(*) AS count FROM voice_enrollments WHERE user_id = ?",
                (normalized_user,),
            )
            profile_row = self._fetchone_locked(
                "SELECT COUNT(*) AS count FROM voice_profiles WHERE user_id = ?",
                (normalized_user,),
            )
            self._write_locked("DELETE FROM voice_profiles WHERE user_id = ?", (normalized_user,))
            self._write_locked("DELETE FROM voice_enrollments WHERE user_id = ?", (normalized_user,))

        return {
            "deleted_enrollments": int((enrollment_row or {}).get("count", 0)),
            "deleted_profiles": int((profile_row or {}).get("count", 0)),
        }

    def _create_schema_locked(self) -> None:
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS voice_enrollments (
                enrollment_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                content_type TEXT NOT NULL,
                sample_rate_hz INTEGER,
                sample_b64 TEXT NOT NULL,
                sample_sha256 TEXT NOT NULL,
                metadata TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS voice_profiles (
                profile_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                enrollment_ids TEXT NOT NULL,
                seed_sample_b64 TEXT,
                is_public INTEGER NOT NULL,
                metadata TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            "CREATE INDEX IF NOT EXISTS idx_voice_enrollments_user_created ON voice_enrollments (user_id, created_at DESC)"
        )
        self._write_locked(
            "CREATE INDEX IF NOT EXISTS idx_voice_profiles_user_updated ON voice_profiles (user_id, updated_at DESC)"
        )
        self._write_locked(
            "CREATE INDEX IF NOT EXISTS idx_voice_profiles_public ON voice_profiles (is_public, updated_at DESC)"
        )

    def _serialize_with_metadata(self, row: dict[str, Any]) -> dict[str, Any]:
        metadata_raw = row.get("metadata")
        metadata: dict[str, Any]
        if isinstance(metadata_raw, dict):
            metadata = metadata_raw
        elif isinstance(metadata_raw, str):
            try:
                parsed = json.loads(metadata_raw)
                metadata = parsed if isinstance(parsed, dict) else {}
            except Exception:
                metadata = {}
        else:
            metadata = {}
        return {
            "enrollment_id": str(row["enrollment_id"]),
            "user_id": str(row["user_id"]),
            "content_type": str(row["content_type"]),
            "sample_rate_hz": row.get("sample_rate_hz"),
            "sample_sha256": str(row["sample_sha256"]),
            "metadata": metadata,
            "created_at": str(row["created_at"]),
        }

    def _serialize_profile(self, row: dict[str, Any]) -> dict[str, Any]:
        metadata_raw = row.get("metadata")
        metadata: dict[str, Any]
        if isinstance(metadata_raw, dict):
            metadata = metadata_raw
        elif isinstance(metadata_raw, str):
            try:
                parsed = json.loads(metadata_raw)
                metadata = parsed if isinstance(parsed, dict) else {}
            except Exception:
                metadata = {}
        else:
            metadata = {}

        enrollment_ids_raw = row.get("enrollment_ids")
        enrollment_ids: list[str]
        if isinstance(enrollment_ids_raw, list):
            enrollment_ids = [str(item) for item in enrollment_ids_raw]
        elif isinstance(enrollment_ids_raw, str):
            try:
                parsed_ids = json.loads(enrollment_ids_raw)
                enrollment_ids = [str(item) for item in parsed_ids] if isinstance(parsed_ids, list) else []
            except Exception:
                enrollment_ids = []
        else:
            enrollment_ids = []

        return {
            "profile_id": str(row["profile_id"]),
            "user_id": str(row["user_id"]),
            "name": str(row["name"]),
            "enrollment_ids": enrollment_ids,
            "is_public": bool(row["is_public"]),
            "metadata": metadata,
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
        }

    def _write_locked(self, sql: str, params: tuple[Any, ...] = ()) -> None:
        connection = self._require_connection()
        connection.execute(sql, params)
        connection.commit()

    def _fetchone_locked(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        connection = self._require_connection()
        row = connection.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def _fetchall_locked(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        connection = self._require_connection()
        rows = connection.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def _require_connection(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("voice asset store is not connected")
        return self._connection

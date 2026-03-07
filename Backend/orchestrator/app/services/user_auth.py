from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Lock
from typing import Any
from uuid import uuid4

try:
    import psycopg
    from psycopg.rows import dict_row
except Exception:  # pragma: no cover - optional dependency for postgres runtime
    psycopg = None
    dict_row = None


ACCESS_TOKEN_TYPE = "access"
REFRESH_TOKEN_TYPE = "refresh"
PASSWORD_HASH_ITERATIONS = 260_000


def _base64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _base64url_decode(value: str) -> bytes:
    padding = "=" * ((4 - len(value) % 4) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PASSWORD_HASH_ITERATIONS,
        dklen=32,
    )
    return (
        f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}$"
        f"{_base64url_encode(salt)}${_base64url_encode(digest)}"
    )


def _verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, raw_iterations, raw_salt, raw_digest = encoded_hash.split("$", maxsplit=3)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    try:
        iterations = int(raw_iterations)
        salt = _base64url_decode(raw_salt)
        expected = _base64url_decode(raw_digest)
    except Exception:
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=len(expected),
    )
    return secrets.compare_digest(actual, expected)


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    email: str


@dataclass(frozen=True, slots=True)
class IssuedAuthTokens:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime


class UserAuthService:
    def __init__(
        self,
        *,
        users: dict[str, str],
        secret: str,
        access_token_ttl_seconds: int,
        refresh_token_ttl_seconds: int,
        db_path: str,
    ) -> None:
        normalized_secret = secret.strip()
        if not normalized_secret:
            raise ValueError("user auth secret must not be blank")

        normalized_db_path = db_path.strip()
        if not normalized_db_path:
            raise ValueError("user auth database path/url must not be blank")

        self._secret = normalized_secret.encode("utf-8")
        self._bootstrap_users = {
            email.strip().lower(): password
            for email, password in users.items()
            if email.strip() and password
        }
        self._access_token_ttl_seconds = access_token_ttl_seconds
        self._refresh_token_ttl_seconds = refresh_token_ttl_seconds
        self._db_path = normalized_db_path
        self._backend = (
            "postgres"
            if normalized_db_path.startswith("postgresql://") or normalized_db_path.startswith("postgres://")
            else "sqlite"
        )
        self._lock = Lock()
        self._sqlite_connection: sqlite3.Connection | None = None
        self._postgres_connection = None

    @property
    def enabled(self) -> bool:
        return True

    def connect(self) -> None:
        with self._lock:
            if self._backend == "sqlite":
                if self._sqlite_connection is not None:
                    return
                if self._db_path != ":memory:":
                    Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
                connection = sqlite3.connect(self._db_path, check_same_thread=False)
                connection.row_factory = sqlite3.Row
                self._sqlite_connection = connection
            else:
                if self._postgres_connection is not None:
                    return
                if psycopg is None:
                    raise RuntimeError(
                        "psycopg is required for PostgreSQL user auth storage. Install psycopg[binary]."
                    )
                self._postgres_connection = psycopg.connect(
                    self._db_path,
                    row_factory=dict_row,
                )

            self._create_schema_locked()
            self._bootstrap_default_users_locked()
            self._delete_expired_refresh_tokens_locked()

    def close(self) -> None:
        with self._lock:
            if self._sqlite_connection is not None:
                self._sqlite_connection.close()
                self._sqlite_connection = None
            if self._postgres_connection is not None:
                self._postgres_connection.close()
                self._postgres_connection = None

    def authenticate(self, *, email: str, password: str) -> AuthenticatedUser | None:
        normalized_email = email.strip().lower()
        if not normalized_email:
            return None
        row = self._get_user_row(normalized_email)
        if row is None:
            return None
        if not _verify_password(password, str(row["password_hash"])):
            return None
        return AuthenticatedUser(email=normalized_email)

    def export_user_profile(self, *, email: str) -> dict[str, Any] | None:
        normalized_email = email.strip().lower()
        if not normalized_email:
            return None
        with self._lock:
            row = self._fetchone_locked(
                "SELECT email, created_at FROM users WHERE email = ?",
                (normalized_email,),
            )
        if row is None:
            return None
        created_at = row.get("created_at")
        created_at_value = created_at if isinstance(created_at, str) else ""
        return {
            "email": str(row.get("email", normalized_email)),
            "created_at": created_at_value,
        }

    def get_privacy_preferences(self, *, email: str) -> dict[str, Any]:
        normalized_email = email.strip().lower()
        if not normalized_email:
            raise ValueError("email must not be blank")

        with self._lock:
            row = self._fetchone_locked(
                """
                SELECT
                    email,
                    do_not_sell,
                    consent_necessary,
                    consent_analytics,
                    consent_marketing,
                    updated_at
                FROM user_privacy_preferences
                WHERE email = ?
                """,
                (normalized_email,),
            )
            if row is None:
                now = datetime.now(UTC).isoformat()
                self._write_locked(
                    """
                    INSERT INTO user_privacy_preferences (
                        email,
                        do_not_sell,
                        consent_necessary,
                        consent_analytics,
                        consent_marketing,
                        updated_at
                    ) VALUES (?, 0, 1, 0, 0, ?)
                    """,
                    (normalized_email, now),
                )
                row = self._fetchone_locked(
                    """
                    SELECT
                        email,
                        do_not_sell,
                        consent_necessary,
                        consent_analytics,
                        consent_marketing,
                        updated_at
                    FROM user_privacy_preferences
                    WHERE email = ?
                    """,
                    (normalized_email,),
                )
        assert row is not None
        return {
            "email": str(row.get("email", normalized_email)),
            "do_not_sell": bool(row.get("do_not_sell")),
            "consent_necessary": bool(row.get("consent_necessary", True)),
            "consent_analytics": bool(row.get("consent_analytics", False)),
            "consent_marketing": bool(row.get("consent_marketing", False)),
            "updated_at": str(row.get("updated_at", "")),
        }

    def set_privacy_preferences(
        self,
        *,
        email: str,
        do_not_sell: bool | None = None,
        consent_necessary: bool | None = None,
        consent_analytics: bool | None = None,
        consent_marketing: bool | None = None,
    ) -> dict[str, Any]:
        normalized_email = email.strip().lower()
        if not normalized_email:
            raise ValueError("email must not be blank")

        current = self.get_privacy_preferences(email=normalized_email)
        next_do_not_sell = current["do_not_sell"] if do_not_sell is None else bool(do_not_sell)
        next_necessary = current["consent_necessary"] if consent_necessary is None else bool(consent_necessary)
        next_analytics = current["consent_analytics"] if consent_analytics is None else bool(consent_analytics)
        next_marketing = current["consent_marketing"] if consent_marketing is None else bool(consent_marketing)
        # Required cookies cannot be disabled.
        next_necessary = True

        with self._lock:
            self._write_locked(
                """
                UPDATE user_privacy_preferences
                SET
                    do_not_sell = ?,
                    consent_necessary = ?,
                    consent_analytics = ?,
                    consent_marketing = ?,
                    updated_at = ?
                WHERE email = ?
                """,
                (
                    1 if next_do_not_sell else 0,
                    1 if next_necessary else 0,
                    1 if next_analytics else 0,
                    1 if next_marketing else 0,
                    datetime.now(UTC).isoformat(),
                    normalized_email,
                ),
            )
        return self.get_privacy_preferences(email=normalized_email)

    def delete_user(self, *, email: str) -> bool:
        normalized_email = email.strip().lower()
        if not normalized_email:
            return False
        with self._lock:
            row = self._fetchone_locked(
                "SELECT email FROM users WHERE email = ?",
                (normalized_email,),
            )
            if row is None:
                return False
            self._write_locked(
                "DELETE FROM refresh_tokens WHERE email = ?",
                (normalized_email,),
            )
            self._write_locked(
                "DELETE FROM users WHERE email = ?",
                (normalized_email,),
            )
            self._write_locked(
                "DELETE FROM user_privacy_preferences WHERE email = ?",
                (normalized_email,),
            )
        return True

    def register_user(self, *, email: str, password: str) -> AuthenticatedUser:
        normalized_email = email.strip().lower()
        if not normalized_email:
            raise ValueError("email must not be blank")
        if not password:
            raise ValueError("password must not be blank")

        with self._lock:
            existing = self._fetchone_locked(
                "SELECT email FROM users WHERE email = ?",
                (normalized_email,),
            )
            if existing is not None:
                raise ValueError("user already exists")
            self._write_locked(
                "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                (normalized_email, _hash_password(password), datetime.now(UTC).isoformat()),
            )
        return AuthenticatedUser(email=normalized_email)

    def issue_token(self, *, user: AuthenticatedUser) -> tuple[str, datetime]:
        tokens = self.issue_tokens(user=user)
        return tokens.access_token, tokens.access_expires_at

    def issue_tokens(self, *, user: AuthenticatedUser) -> IssuedAuthTokens:
        now = datetime.now(UTC)
        access_expires_at = now + timedelta(seconds=self._access_token_ttl_seconds)
        refresh_expires_at = now + timedelta(seconds=self._refresh_token_ttl_seconds)

        access_token = self._encode_jwt(
            {
                "sub": user.email,
                "typ": ACCESS_TOKEN_TYPE,
                "iat": int(now.timestamp()),
                "exp": int(access_expires_at.timestamp()),
                "jti": str(uuid4()),
            }
        )
        refresh_token = self._encode_jwt(
            {
                "sub": user.email,
                "typ": REFRESH_TOKEN_TYPE,
                "iat": int(now.timestamp()),
                "exp": int(refresh_expires_at.timestamp()),
                "jti": str(uuid4()),
            }
        )
        self._store_refresh_token(
            refresh_token=refresh_token,
            email=user.email,
            expires_at=refresh_expires_at,
        )
        return IssuedAuthTokens(
            access_token=access_token,
            access_expires_at=access_expires_at,
            refresh_token=refresh_token,
            refresh_expires_at=refresh_expires_at,
        )

    def verify_access_token(self, token: str) -> AuthenticatedUser | None:
        payload = self._decode_jwt_payload(token)
        if payload is None:
            return None
        if payload.get("typ") != ACCESS_TOKEN_TYPE:
            return None

        subject = payload.get("sub")
        if not isinstance(subject, str):
            return None
        if not self._payload_not_expired(payload):
            return None
        if self._get_user_row(subject) is None:
            return None
        return AuthenticatedUser(email=subject)

    def verify_token(self, token: str) -> AuthenticatedUser | None:
        return self.verify_access_token(token)

    def refresh_tokens(self, *, refresh_token: str) -> IssuedAuthTokens | None:
        payload = self._decode_jwt_payload(refresh_token)
        if payload is None:
            return None
        if payload.get("typ") != REFRESH_TOKEN_TYPE:
            return None
        if not self._payload_not_expired(payload):
            return None

        subject = payload.get("sub")
        if not isinstance(subject, str):
            return None
        if self._get_user_row(subject) is None:
            return None

        token_hash = self._refresh_token_hash(refresh_token)
        now_ts = int(datetime.now(UTC).timestamp())
        with self._lock:
            row = self._fetchone_locked(
                """
                SELECT token_hash, email, expires_at, revoked_at
                FROM refresh_tokens
                WHERE token_hash = ?
                """,
                (token_hash,),
            )
            if row is None:
                return None
            revoked_at = row.get("revoked_at")
            if revoked_at is not None:
                return None
            if row.get("email") != subject:
                return None
            expires_at = row.get("expires_at")
            if not isinstance(expires_at, int) or expires_at <= now_ts:
                return None

            self._write_locked(
                """
                UPDATE refresh_tokens
                SET revoked_at = ?
                WHERE token_hash = ?
                """,
                (now_ts, token_hash),
            )

        return self.issue_tokens(user=AuthenticatedUser(email=subject))

    def revoke_refresh_token(self, *, refresh_token: str) -> None:
        token_hash = self._refresh_token_hash(refresh_token)
        with self._lock:
            self._write_locked(
                """
                UPDATE refresh_tokens
                SET revoked_at = ?
                WHERE token_hash = ? AND revoked_at IS NULL
                """,
                (int(datetime.now(UTC).timestamp()), token_hash),
            )

    def _create_schema_locked(self) -> None:
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS refresh_tokens (
                token_hash TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL,
                revoked_at INTEGER
            )
            """
        )
        self._write_locked(
            """
            CREATE TABLE IF NOT EXISTS user_privacy_preferences (
                email TEXT PRIMARY KEY,
                do_not_sell INTEGER NOT NULL DEFAULT 0,
                consent_necessary INTEGER NOT NULL DEFAULT 1,
                consent_analytics INTEGER NOT NULL DEFAULT 0,
                consent_marketing INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            )
            """
        )
        self._write_locked(
            "CREATE INDEX IF NOT EXISTS idx_refresh_tokens_email ON refresh_tokens (email)"
        )
        self._write_locked(
            "CREATE INDEX IF NOT EXISTS idx_refresh_tokens_expires ON refresh_tokens (expires_at)"
        )

    def _bootstrap_default_users_locked(self) -> None:
        if not self._bootstrap_users:
            return
        for email, password in self._bootstrap_users.items():
            existing = self._fetchone_locked(
                "SELECT email FROM users WHERE email = ?",
                (email,),
            )
            if existing is not None:
                continue
            self._write_locked(
                "INSERT INTO users (email, password_hash, created_at) VALUES (?, ?, ?)",
                (email, _hash_password(password), datetime.now(UTC).isoformat()),
            )

    def _store_refresh_token(
        self,
        *,
        refresh_token: str,
        email: str,
        expires_at: datetime,
    ) -> None:
        token_hash = self._refresh_token_hash(refresh_token)
        created_at = int(datetime.now(UTC).timestamp())
        with self._lock:
            if self._backend == "sqlite":
                self._write_locked(
                    """
                    INSERT OR REPLACE INTO refresh_tokens (
                        token_hash, email, expires_at, created_at, revoked_at
                    ) VALUES (?, ?, ?, ?, NULL)
                    """,
                    (
                        token_hash,
                        email,
                        int(expires_at.timestamp()),
                        created_at,
                    ),
                )
            else:
                self._write_locked(
                    """
                    INSERT INTO refresh_tokens (token_hash, email, expires_at, created_at, revoked_at)
                    VALUES (?, ?, ?, ?, NULL)
                    ON CONFLICT (token_hash)
                    DO UPDATE SET
                        email = EXCLUDED.email,
                        expires_at = EXCLUDED.expires_at,
                        created_at = EXCLUDED.created_at,
                        revoked_at = NULL
                    """,
                    (
                        token_hash,
                        email,
                        int(expires_at.timestamp()),
                        created_at,
                    ),
                )

    def _delete_expired_refresh_tokens_locked(self) -> None:
        self._write_locked(
            "DELETE FROM refresh_tokens WHERE expires_at <= ?",
            (int(datetime.now(UTC).timestamp()),),
        )

    def _get_user_row(self, email: str) -> dict[str, Any] | None:
        with self._lock:
            return self._fetchone_locked(
                "SELECT email, password_hash FROM users WHERE email = ?",
                (email,),
            )

    def _refresh_token_hash(self, refresh_token: str) -> str:
        return hashlib.sha256(refresh_token.encode("utf-8")).hexdigest()

    def _encode_jwt(self, payload: dict[str, Any]) -> str:
        header = {"alg": "HS256", "typ": "JWT"}
        encoded_header = _base64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
        encoded_payload = _base64url_encode(
            json.dumps(payload, separators=(",", ":")).encode("utf-8")
        )
        signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
        signature = hmac.new(self._secret, signing_input, hashlib.sha256).digest()
        encoded_signature = _base64url_encode(signature)
        return f"{encoded_header}.{encoded_payload}.{encoded_signature}"

    def _decode_jwt_payload(self, token: str) -> dict[str, Any] | None:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None

        encoded_header, encoded_payload, encoded_signature = parts
        try:
            signing_input = f"{encoded_header}.{encoded_payload}".encode("ascii")
            expected_signature = hmac.new(self._secret, signing_input, hashlib.sha256).digest()
            actual_signature = _base64url_decode(encoded_signature)
            if not secrets.compare_digest(expected_signature, actual_signature):
                return None

            header = json.loads(_base64url_decode(encoded_header))
            payload = json.loads(_base64url_decode(encoded_payload))
        except Exception:
            return None

        if not isinstance(header, dict) or not isinstance(payload, dict):
            return None
        if header.get("alg") != "HS256":
            return None
        return payload

    @staticmethod
    def _payload_not_expired(payload: dict[str, Any]) -> bool:
        exp = payload.get("exp")
        if not isinstance(exp, int):
            return False
        return exp > int(datetime.now(UTC).timestamp())

    def _query(self, query: str) -> str:
        if self._backend == "postgres":
            return query.replace("?", "%s")
        return query

    def _write_locked(self, query: str, params: tuple[Any, ...] = ()) -> None:
        if self._backend == "sqlite":
            connection = self._require_sqlite_connection()
            connection.execute(query, params)
            connection.commit()
            return

        connection = self._require_postgres_connection()
        with connection.cursor() as cursor:
            cursor.execute(self._query(query), params)
        connection.commit()

    def _fetchone_locked(self, query: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        if self._backend == "sqlite":
            connection = self._require_sqlite_connection()
            row = connection.execute(query, params).fetchone()
            return dict(row) if row is not None else None

        connection = self._require_postgres_connection()
        with connection.cursor() as cursor:
            cursor.execute(self._query(query), params)
            row = cursor.fetchone()
        return dict(row) if row is not None else None

    def _require_sqlite_connection(self) -> sqlite3.Connection:
        if self._sqlite_connection is None:
            raise RuntimeError("User auth service sqlite connection is not initialized")
        return self._sqlite_connection

    def _require_postgres_connection(self):
        if self._postgres_connection is None:
            raise RuntimeError("User auth service postgres connection is not initialized")
        return self._postgres_connection

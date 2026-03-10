from __future__ import annotations

import base64
import csv
import json
import hashlib
import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Generator, Literal
from uuid import uuid4
from secrets import token_urlsafe

import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

try:
    from google import genai
except Exception:  # pragma: no cover - optional runtime dependency
    genai = None

try:
    from google.oauth2 import service_account
except Exception:  # pragma: no cover - optional runtime dependency
    service_account = None

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "notes.sqlite3"
ASSET_DIR = BASE_DIR / "assets"
PRICING_DIR = BASE_DIR / "pricing"
GEMINI_PRICING_CSV = PRICING_DIR / "gemini_vertex_pricing_2026_03.csv"
SESSION_TTL_DAYS = 14
PASSWORD_HASHER = PasswordHasher()


def _fernet() -> Fernet:
    raw = os.environ.get("APP_SECRET_KEY")
    if raw:
        key = raw.encode("utf-8")
        return Fernet(key)
    # MVP/dev fallback key derived from local db path (not for production).
    digest = hashlib.sha256(str(DB_PATH).encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_value(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_value(value: str) -> str:
    return _fernet().decrypt(value.encode("utf-8")).decode("utf-8")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@contextmanager
def get_conn() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    with get_conn() as conn:
        def ensure_column(table: str, column: str, ddl: str) -> None:
            cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
            existing = {c["name"] for c in cols}
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                current_markdown TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS note_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                note_id INTEGER NOT NULL,
                revision INTEGER NOT NULL,
                markdown_snapshot TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(note_id) REFERENCES notes(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                note_id INTEGER,
                original_name TEXT NOT NULL,
                storage_name TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(note_id) REFERENCES notes(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                note_id INTEGER NOT NULL,
                task_type TEXT NOT NULL,
                input_text TEXT NOT NULL,
                status TEXT NOT NULL,
                result_text TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(note_id) REFERENCES notes(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                display_name TEXT,
                role TEXT NOT NULL DEFAULT 'guest',
                status TEXT NOT NULL DEFAULT 'active',
                is_email_whitelisted INTEGER NOT NULL DEFAULT 0,
                timezone TEXT DEFAULT 'Asia/Seoul',
                preferred_language TEXT DEFAULT 'ko',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login_at TEXT,
                last_active_at TEXT,
                created_by TEXT,
                notes TEXT,
                CHECK (role IN ('guest', 'user', 'manager', 'admin')),
                CHECK (status IN ('active', 'invited', 'suspended', 'deleted')),
                FOREIGN KEY(created_by) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_identities (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                provider_subject TEXT,
                email_at_provider TEXT,
                password_hash TEXT,
                password_updated_at TEXT,
                is_primary INTEGER NOT NULL DEFAULT 1,
                is_verified INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login_at TEXT,
                UNIQUE(provider, provider_subject),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
                CHECK (provider IN ('local_password', 'firebase_google', 'firebase_password'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS whitelist_emails (
                email TEXT PRIMARY KEY,
                enabled INTEGER NOT NULL DEFAULT 1,
                role_hint TEXT NOT NULL DEFAULT 'user',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                notes TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_totp (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL UNIQUE,
                secret_encrypted TEXT NOT NULL,
                is_enabled INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_verified_at TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS login_sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                refresh_token_hash TEXT NOT NULL UNIQUE,
                device_label TEXT,
                user_agent TEXT,
                ip_address TEXT,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                last_seen_at TEXT,
                revoked_at TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_provider_keys (
                id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                key_alias TEXT NOT NULL,
                api_key_encrypted TEXT NOT NULL,
                credential_encrypted TEXT,
                auth_mode TEXT NOT NULL DEFAULT 'api_key',
                config_json TEXT,
                enabled INTEGER NOT NULL DEFAULT 1,
                is_primary INTEGER NOT NULL DEFAULT 0,
                default_model_code TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        ensure_column("llm_provider_keys", "credential_encrypted", "TEXT")
        ensure_column("llm_provider_keys", "auth_mode", "TEXT NOT NULL DEFAULT 'api_key'")
        ensure_column("llm_provider_keys", "config_json", "TEXT")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_models (
                id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                model_code TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                is_primary INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(provider, model_code)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_feature_routes (
                id TEXT PRIMARY KEY,
                feature_code TEXT NOT NULL UNIQUE,
                display_name TEXT,
                provider TEXT NOT NULL,
                model_code TEXT NOT NULL,
                key_alias TEXT,
                fallback_provider TEXT,
                fallback_model_code TEXT,
                temperature REAL,
                max_output_tokens INTEGER,
                cost_budget_daily_usd REAL,
                enabled INTEGER NOT NULL DEFAULT 1,
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS llm_model_pricing (
                id TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                model_code TEXT NOT NULL,
                input_price_per_1m_usd REAL,
                output_price_per_1m_usd REAL,
                input_price_long_per_1m_usd REAL,
                output_price_long_per_1m_usd REAL,
                long_context_threshold_tokens INTEGER,
                input_token_limit INTEGER,
                output_token_limit INTEGER,
                exclude_from_picker INTEGER NOT NULL DEFAULT 0,
                notes TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(provider, model_code)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_users_status ON users(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_users_whitelist ON users(is_email_whitelisted)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_auth_user_id ON auth_identities(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_auth_provider ON auth_identities(provider)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON login_sessions(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON login_sessions(expires_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_feature_routes_provider ON llm_feature_routes(provider)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_model_pricing_provider ON llm_model_pricing(provider)")
        # Cleanup invalid TOTP rows that were created with non-user ids by older logic.
        conn.execute(
            """
            DELETE FROM user_totp
            WHERE user_id NOT IN (SELECT id FROM users)
            """
        )


class NoteCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    markdown: str = ""


class NotePatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    markdown: str | None = None
    base_revision: int = Field(ge=1)


class NoteOut(BaseModel):
    id: int
    title: str
    current_markdown: str
    revision: int
    updated_at: str
    created_at: str


class NoteListItem(BaseModel):
    id: int
    title: str
    revision: int
    updated_at: str


class NoteRevisionOut(BaseModel):
    revision: int
    markdown_snapshot: str
    created_at: str


class AssetOut(BaseModel):
    id: int
    note_id: int | None
    original_name: str
    mime_type: str
    size_bytes: int
    created_at: str


class AttachAssetPayload(BaseModel):
    asset_id: int


TaskStatus = Literal["queued", "running", "cancelled", "done"]


class AgentTaskCreate(BaseModel):
    note_id: int
    task_type: str = Field(min_length=2, max_length=40)
    input_text: str = Field(min_length=1, max_length=10000)


class AgentTaskOut(BaseModel):
    id: int
    note_id: int
    task_type: str
    input_text: str
    status: TaskStatus
    result_text: str | None
    created_at: str
    updated_at: str


UserRole = Literal["guest", "user", "manager", "admin"]
UserStatus = Literal["active", "invited", "suspended", "deleted"]


class AuthLoginRequest(BaseModel):
    email: str
    password: str
    totp_code: str | None = None


class AuthUserOut(BaseModel):
    id: str
    email: str
    display_name: str | None
    role: UserRole
    status: UserStatus
    is_email_whitelisted: bool


class AuthLoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: AuthUserOut


class TotpSetupOut(BaseModel):
    provisioning_uri: str
    otpauth_secret: str


class TotpStatusOut(BaseModel):
    has_secret: bool
    is_enabled: bool


class TotpEnableRequest(BaseModel):
    code: str


class UserCreateRequest(BaseModel):
    email: str
    display_name: str | None = None
    role: UserRole = "guest"
    status: UserStatus = "invited"
    password: str | None = None
    whitelisted: bool = True


class UserPatchRequest(BaseModel):
    display_name: str | None = None
    role: UserRole | None = None
    status: UserStatus | None = None
    password: str | None = None
    whitelisted: bool | None = None


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str | None
    role: UserRole
    status: UserStatus
    is_email_whitelisted: bool
    created_at: str
    updated_at: str
    last_login_at: str | None


class WhitelistUpsertRequest(BaseModel):
    email: str
    enabled: bool = True
    role_hint: UserRole = "user"
    notes: str | None = None


class WhitelistOut(BaseModel):
    email: str
    enabled: bool
    role_hint: UserRole
    notes: str | None
    updated_at: str


class LlmProviderKeyUpsertRequest(BaseModel):
    provider: str = Field(min_length=2, max_length=40)
    key_alias: str = Field(min_length=1, max_length=120)
    api_key: str | None = None
    auth_mode: Literal["api_key", "vertex_service_account"] = "api_key"
    project_id: str | None = None
    location: str | None = "us-central1"
    service_account_json: str | None = None
    enabled: bool = True
    is_primary: bool = False
    default_model_code: str | None = None


class LlmProviderKeyOut(BaseModel):
    id: str
    provider: str
    key_alias: str
    auth_mode: Literal["api_key", "vertex_service_account"]
    project_id: str | None = None
    location: str | None = None
    enabled: bool
    is_primary: bool
    default_model_code: str | None
    updated_at: str


class LlmModelUpsertRequest(BaseModel):
    provider: str = Field(min_length=2, max_length=40)
    model_code: str = Field(min_length=2, max_length=120)
    enabled: bool = True
    is_primary: bool = False


class LlmModelOut(BaseModel):
    id: str
    provider: str
    model_code: str
    enabled: bool
    is_primary: bool
    updated_at: str


class LlmFeatureRouteUpsertRequest(BaseModel):
    feature_code: str = Field(min_length=2, max_length=120)
    display_name: str | None = None
    provider: str = Field(min_length=2, max_length=40)
    model_code: str = Field(min_length=2, max_length=140)
    key_alias: str | None = None
    fallback_provider: str | None = None
    fallback_model_code: str | None = None
    temperature: float | None = None
    max_output_tokens: int | None = None
    cost_budget_daily_usd: float | None = None
    enabled: bool = True
    notes: str | None = None


class LlmFeatureRouteOut(BaseModel):
    id: str
    feature_code: str
    display_name: str | None
    provider: str
    model_code: str
    key_alias: str | None
    fallback_provider: str | None
    fallback_model_code: str | None
    temperature: float | None
    max_output_tokens: int | None
    cost_budget_daily_usd: float | None
    enabled: bool
    notes: str | None
    updated_at: str


class LlmModelPricingUpsertRequest(BaseModel):
    provider: str = Field(min_length=2, max_length=40)
    model_code: str = Field(min_length=2, max_length=140)
    input_price_per_1m_usd: float | None = None
    output_price_per_1m_usd: float | None = None
    input_price_long_per_1m_usd: float | None = None
    output_price_long_per_1m_usd: float | None = None
    long_context_threshold_tokens: int | None = None
    input_token_limit: int | None = None
    output_token_limit: int | None = None
    exclude_from_picker: bool = False
    notes: str | None = None


class LlmModelPricingOut(BaseModel):
    id: str
    provider: str
    model_code: str
    input_price_per_1m_usd: float | None
    output_price_per_1m_usd: float | None
    input_price_long_per_1m_usd: float | None
    output_price_long_per_1m_usd: float | None
    long_context_threshold_tokens: int | None
    input_token_limit: int | None
    output_token_limit: int | None
    exclude_from_picker: bool
    notes: str | None
    updated_at: str


class PricingReloadOut(BaseModel):
    provider: str
    csv_path: str
    upserted_count: int


class GeminiKeyValidateRequest(BaseModel):
    auth_mode: Literal["api_key", "vertex_service_account"] = "vertex_service_account"
    api_key: str | None = None
    project_id: str | None = None
    location: str | None = "us-central1"
    service_account_json: str | None = None


class GeminiModelCatalogItem(BaseModel):
    model_code: str
    display_name: str | None = None
    description: str | None = None
    input_token_limit: int | None = None
    output_token_limit: int | None = None
    input_price_per_1m_usd: float | None = None
    output_price_per_1m_usd: float | None = None
    input_price_long_per_1m_usd: float | None = None
    output_price_long_per_1m_usd: float | None = None
    long_context_threshold_tokens: int | None = None
    price_source: Literal["manual_table", "manual_hint", "unknown"] = "unknown"
    price_note: str | None = None


class GeminiKeyValidateResponse(BaseModel):
    valid: bool
    message: str
    models: list[GeminiModelCatalogItem]


class GeminiSavedModelsRequest(BaseModel):
    provider: str = "gemini"
    key_alias: str = Field(min_length=1, max_length=120)


DEFAULT_FEATURE_ROUTES: list[dict[str, Any]] = [
    {
        "feature_code": "note_summarize",
        "display_name": "Note Summarize",
        "provider": "gemini",
        "model_code": "gemini-2.5-flash",
        "key_alias": None,
        "temperature": 0.2,
        "max_output_tokens": 2048,
        "cost_budget_daily_usd": 5.0,
        "enabled": 1,
        "notes": "Default summarization route",
    },
    {
        "feature_code": "note_rewrite",
        "display_name": "Note Rewrite",
        "provider": "gemini",
        "model_code": "gemini-2.5-pro",
        "key_alias": None,
        "temperature": 0.4,
        "max_output_tokens": 4096,
        "cost_budget_daily_usd": 8.0,
        "enabled": 1,
        "notes": "Higher quality rewrite route",
    },
    {
        "feature_code": "agent_action_items",
        "display_name": "Agent Action Items",
        "provider": "gemini",
        "model_code": "gemini-2.5-flash",
        "key_alias": None,
        "temperature": 0.1,
        "max_output_tokens": 2048,
        "cost_budget_daily_usd": 4.0,
        "enabled": 1,
        "notes": "Structured extraction route",
    },
]


app = FastAPI(title="Potion Notes API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    try:
        sync_model_pricing_from_csv("gemini", GEMINI_PRICING_CSV)
    except Exception:
        # Keep service booting even if pricing sync fails.
        pass


def _to_auth_user(row: sqlite3.Row) -> AuthUserOut:
    return AuthUserOut(
        id=row["id"],
        email=row["email"],
        display_name=row["display_name"],
        role=row["role"],
        status=row["status"],
        is_email_whitelisted=bool(row["is_email_whitelisted"]),
    )


def _get_session_from_token(token: str) -> sqlite3.Row | None:
    now = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                s.id AS session_id,
                s.user_id,
                s.expires_at,
                s.revoked_at,
                u.id AS id,
                u.email,
                u.display_name,
                u.role,
                u.status,
                u.is_email_whitelisted
            FROM login_sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.refresh_token_hash = ?
            """,
            (token_hash(token),),
        ).fetchone()
        if row is None:
            return None
        if row["revoked_at"] is not None or row["expires_at"] <= now:
            return None
        conn.execute(
            "UPDATE login_sessions SET last_seen_at = ? WHERE id = ?",
            (now, row["session_id"]),
        )
    return row


def get_current_auth(
    authorization: str | None = Header(default=None),
) -> tuple[str, AuthUserOut]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    row = _get_session_from_token(token)
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid session")
    return token, _to_auth_user(row)


def get_admin_auth(
    authorization: str | None = Header(default=None),
) -> tuple[str, AuthUserOut]:
    token, user = get_current_auth(authorization)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return token, user


def _gemini_price_hints(model_code: str) -> tuple[float | None, float | None, str | None]:
    code = model_code.lower()
    # Indicative values (USD / 1M tokens). Keep as hints only.
    hints: list[tuple[str, float, float, str]] = [
        ("gemini-2.0-flash", 0.10, 0.40, "Indicative; check current Google pricing page."),
        ("gemini-1.5-flash", 0.35, 1.05, "Indicative; check current Google pricing page."),
        ("gemini-1.5-pro", 3.50, 10.50, "Indicative; check current Google pricing page."),
    ]
    for prefix, inp, out, note in hints:
        if code.startswith(prefix):
            return inp, out, note
    return None, None, "Not mapped. Fill from latest pricing policy."


def _load_model_pricing_map(provider: str) -> dict[str, sqlite3.Row]:
    normalized = provider.strip().lower()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM llm_model_pricing
            WHERE provider = ?
            """,
            (normalized,),
        ).fetchall()
    return {str(r["model_code"]).lower(): r for r in rows}


def _to_float_or_none(value: str | None) -> float | None:
    if value is None:
        return None
    raw = value.strip()
    if raw == "":
        return None
    return float(raw)


def _to_int_or_none(value: str | None) -> int | None:
    if value is None:
        return None
    raw = value.strip()
    if raw == "":
        return None
    return int(raw)


def sync_model_pricing_from_csv(provider: str, csv_path: Path) -> int:
    if not csv_path.exists():
        raise HTTPException(status_code=500, detail=f"Pricing CSV not found: {csv_path}")
    now = utc_now_iso()
    normalized = provider.strip().lower()
    upserted = 0
    with csv_path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        rows = list(reader)
    csv_model_codes = {(r.get("model_code") or "").strip() for r in rows if (r.get("model_code") or "").strip()}
    with get_conn() as conn:
        if csv_model_codes:
            placeholders = ",".join("?" for _ in csv_model_codes)
            conn.execute(
                f"""
                DELETE FROM llm_model_pricing
                WHERE provider = ?
                  AND model_code NOT IN ({placeholders})
                """,
                (normalized, *sorted(csv_model_codes)),
            )
        else:
            conn.execute(
                "DELETE FROM llm_model_pricing WHERE provider = ?",
                (normalized,),
            )
        for item in rows:
            model_code = (item.get("model_code") or "").strip()
            if not model_code:
                continue
            existing = conn.execute(
                "SELECT id FROM llm_model_pricing WHERE provider = ? AND model_code = ?",
                (normalized, model_code),
            ).fetchone()
            values = (
                _to_float_or_none(item.get("input_price_per_1m_usd")),
                _to_float_or_none(item.get("output_price_per_1m_usd")),
                _to_float_or_none(item.get("input_price_long_per_1m_usd")),
                _to_float_or_none(item.get("output_price_long_per_1m_usd")),
                _to_int_or_none(item.get("long_context_threshold_tokens")),
                _to_int_or_none(item.get("input_token_limit")),
                _to_int_or_none(item.get("output_token_limit")),
                1 if (item.get("exclude_from_picker") or "0").strip() in {"1", "true", "True", "yes"} else 0,
                (item.get("notes") or None),
            )
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO llm_model_pricing (
                        id, provider, model_code, input_price_per_1m_usd, output_price_per_1m_usd,
                        input_price_long_per_1m_usd, output_price_long_per_1m_usd, long_context_threshold_tokens,
                        input_token_limit, output_token_limit, exclude_from_picker, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (str(uuid4()), normalized, model_code, *values, now, now),
                )
            else:
                conn.execute(
                    """
                    UPDATE llm_model_pricing
                    SET input_price_per_1m_usd = ?, output_price_per_1m_usd = ?,
                        input_price_long_per_1m_usd = ?, output_price_long_per_1m_usd = ?,
                        long_context_threshold_tokens = ?, input_token_limit = ?, output_token_limit = ?,
                        exclude_from_picker = ?, notes = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (*values, now, existing["id"]),
                )
            upserted += 1
    return upserted


def _model_supports_generation(model: Any) -> bool:
    methods = (
        getattr(model, "supported_generation_methods", None)
        or getattr(model, "supportedGenerationMethods", None)
        or getattr(model, "supported_actions", None)
        or []
    )
    if not methods:
        return True
    lowered = {str(m).lower() for m in methods}
    return "generatecontent" in lowered or "generate_content" in lowered


def _gemini_list_models(api_key: str) -> list[GeminiModelCatalogItem]:
    if genai is None:
        raise HTTPException(status_code=500, detail="google-genai is not installed")

    client = genai.Client(api_key=api_key)
    pricing_map = _load_model_pricing_map("gemini")
    items: list[GeminiModelCatalogItem] = []
    for raw in client.models.list():
        raw_name = str(getattr(raw, "name", "") or "")
        model_code = raw_name.split("/")[-1] if raw_name else ""
        if not model_code:
            continue
        if not model_code.startswith("gemini-"):
            continue
        meta = pricing_map.get(model_code.lower())
        if meta is not None and int(meta["exclude_from_picker"] or 0) == 1:
            continue
        if not _model_supports_generation(raw):
            continue
        input_limit = getattr(raw, "input_token_limit", None)
        output_limit = getattr(raw, "output_token_limit", None)
        display_name = getattr(raw, "display_name", None)
        description = getattr(raw, "description", None)
        input_price = None
        output_price = None
        input_price_long = None
        output_price_long = None
        long_threshold = None
        price_source: Literal["manual_table", "manual_hint", "unknown"] = "unknown"
        price_note = None
        if meta is not None:
            input_price = meta["input_price_per_1m_usd"]
            output_price = meta["output_price_per_1m_usd"]
            input_price_long = meta["input_price_long_per_1m_usd"]
            output_price_long = meta["output_price_long_per_1m_usd"]
            long_threshold = meta["long_context_threshold_tokens"]
            price_note = meta["notes"]
            price_source = "manual_table"
            input_limit = meta["input_token_limit"] or input_limit
            output_limit = meta["output_token_limit"] or output_limit
        else:
            hint_in, hint_out, hint_note = _gemini_price_hints(model_code)
            input_price, output_price, price_note = hint_in, hint_out, hint_note
            if hint_in is not None or hint_out is not None:
                price_source = "manual_hint"
        items.append(
            GeminiModelCatalogItem(
                model_code=model_code,
                display_name=display_name,
                description=description,
                input_token_limit=input_limit,
                output_token_limit=output_limit,
                input_price_per_1m_usd=input_price,
                output_price_per_1m_usd=output_price,
                input_price_long_per_1m_usd=input_price_long,
                output_price_long_per_1m_usd=output_price_long,
                long_context_threshold_tokens=long_threshold,
                price_source=price_source,
                price_note=price_note,
            )
        )
    items.sort(key=lambda x: x.model_code)
    return items


def _gemini_list_models_vertex(
    service_account_json: str,
    project_id: str,
    location: str,
) -> list[GeminiModelCatalogItem]:
    if genai is None or service_account is None:
        raise HTTPException(status_code=500, detail="google-genai/google-auth is not installed")
    try:
        info = json.loads(service_account_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid service account JSON: {exc}") from exc
    creds = service_account.Credentials.from_service_account_info(
        info,
        scopes=["https://www.googleapis.com/auth/cloud-platform"],
    )
    client = genai.Client(
        vertexai=True,
        project=project_id,
        location=location,
        credentials=creds,
    )
    pricing_map = _load_model_pricing_map("gemini")
    items: list[GeminiModelCatalogItem] = []
    for raw in client.models.list():
        raw_name = str(getattr(raw, "name", "") or "")
        model_code = raw_name.split("/")[-1] if raw_name else ""
        if not model_code:
            continue
        if not model_code.startswith("gemini-"):
            continue
        meta = pricing_map.get(model_code.lower())
        if meta is not None and int(meta["exclude_from_picker"] or 0) == 1:
            continue
        if not _model_supports_generation(raw):
            continue
        input_limit = getattr(raw, "input_token_limit", None)
        output_limit = getattr(raw, "output_token_limit", None)
        display_name = getattr(raw, "display_name", None)
        description = getattr(raw, "description", None)
        input_price = None
        output_price = None
        input_price_long = None
        output_price_long = None
        long_threshold = None
        price_source: Literal["manual_table", "manual_hint", "unknown"] = "unknown"
        price_note = None
        if meta is not None:
            input_price = meta["input_price_per_1m_usd"]
            output_price = meta["output_price_per_1m_usd"]
            input_price_long = meta["input_price_long_per_1m_usd"]
            output_price_long = meta["output_price_long_per_1m_usd"]
            long_threshold = meta["long_context_threshold_tokens"]
            price_note = meta["notes"]
            price_source = "manual_table"
            input_limit = meta["input_token_limit"] or input_limit
            output_limit = meta["output_token_limit"] or output_limit
        else:
            hint_in, hint_out, hint_note = _gemini_price_hints(model_code)
            input_price, output_price, price_note = hint_in, hint_out, hint_note
            if hint_in is not None or hint_out is not None:
                price_source = "manual_hint"
        items.append(
            GeminiModelCatalogItem(
                model_code=model_code,
                display_name=display_name,
                description=description,
                input_token_limit=input_limit,
                output_token_limit=output_limit,
                input_price_per_1m_usd=input_price,
                output_price_per_1m_usd=output_price,
                input_price_long_per_1m_usd=input_price_long,
                output_price_long_per_1m_usd=output_price_long,
                long_context_threshold_tokens=long_threshold,
                price_source=price_source,
                price_note=price_note,
            )
        )
    items.sort(key=lambda x: x.model_code)
    return items


def _normalize_gemini_auth_error(exc: Exception) -> HTTPException:
    msg = str(exc)
    lowered = msg.lower()
    if "api_key_service_blocked" in lowered or (
        "permission_denied" in lowered and "generativelanguage.googleapis.com" in lowered
    ):
        return HTTPException(
            status_code=400,
            detail=(
                "This key is blocked for Gemini Developer API (generativelanguage.googleapis.com). "
                "For Vertex, use auth_mode=vertex_service_account with service_account_json + project_id + location."
            ),
        )
    return HTTPException(status_code=400, detail=f"Gemini validation failed: {msg}")


def _to_feature_route_out(row: sqlite3.Row) -> LlmFeatureRouteOut:
    return LlmFeatureRouteOut(
        id=row["id"],
        feature_code=row["feature_code"],
        display_name=row["display_name"],
        provider=row["provider"],
        model_code=row["model_code"],
        key_alias=row["key_alias"],
        fallback_provider=row["fallback_provider"],
        fallback_model_code=row["fallback_model_code"],
        temperature=row["temperature"],
        max_output_tokens=row["max_output_tokens"],
        cost_budget_daily_usd=row["cost_budget_daily_usd"],
        enabled=bool(row["enabled"]),
        notes=row["notes"],
        updated_at=row["updated_at"],
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/notes", response_model=list[NoteListItem])
def list_notes() -> list[NoteListItem]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, revision, updated_at FROM notes ORDER BY updated_at DESC"
        ).fetchall()
    return [NoteListItem(**dict(r)) for r in rows]


@app.post("/notes", response_model=NoteOut, status_code=201)
def create_note(payload: NoteCreate) -> NoteOut:
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO notes (title, current_markdown, revision, updated_at, created_at)
            VALUES (?, ?, 1, ?, ?)
            """,
            (payload.title, payload.markdown, now, now),
        )
        note_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO note_revisions (note_id, revision, markdown_snapshot, created_at)
            VALUES (?, 1, ?, ?)
            """,
            (note_id, payload.markdown, now),
        )
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Failed to load created note")
    return NoteOut(**dict(row))


@app.get("/notes/{note_id}", response_model=NoteOut)
def get_note(note_id: int) -> NoteOut:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return NoteOut(**dict(row))


@app.patch("/notes/{note_id}", response_model=NoteOut)
def patch_note(note_id: int, payload: NotePatch) -> NoteOut:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Note not found")

        current = dict(row)
        if payload.base_revision != current["revision"]:
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Revision conflict",
                    "server_revision": current["revision"],
                },
            )

        next_title = payload.title if payload.title is not None else current["title"]
        next_markdown = (
            payload.markdown
            if payload.markdown is not None
            else current["current_markdown"]
        )
        next_revision = current["revision"] + 1
        now = utc_now_iso()

        conn.execute(
            """
            UPDATE notes
            SET title = ?, current_markdown = ?, revision = ?, updated_at = ?
            WHERE id = ?
            """,
            (next_title, next_markdown, next_revision, now, note_id),
        )
        conn.execute(
            """
            INSERT INTO note_revisions (note_id, revision, markdown_snapshot, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (note_id, next_revision, next_markdown, now),
        )

        updated = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()

    if updated is None:
        raise HTTPException(status_code=500, detail="Failed to load updated note")
    return NoteOut(**dict(updated))


@app.get("/notes/{note_id}/history", response_model=list[NoteRevisionOut])
def note_history(note_id: int) -> list[NoteRevisionOut]:
    with get_conn() as conn:
        note = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
        if note is None:
            raise HTTPException(status_code=404, detail="Note not found")
        rows = conn.execute(
            """
            SELECT revision, markdown_snapshot, created_at
            FROM note_revisions
            WHERE note_id = ?
            ORDER BY revision DESC
            """,
            (note_id,),
        ).fetchall()

    return [NoteRevisionOut(**dict(r)) for r in rows]


@app.post("/assets/upload", response_model=AssetOut, status_code=201)
def upload_asset(
    file: UploadFile = File(...),
    note_id: int | None = Form(default=None),
) -> AssetOut:
    now = utc_now_iso()
    suffix = Path(file.filename or "upload.bin").suffix
    storage_name = f"{uuid4().hex}{suffix}"
    target = ASSET_DIR / storage_name

    with target.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    size_bytes = target.stat().st_size
    mime_type = file.content_type or "application/octet-stream"

    with get_conn() as conn:
        if note_id is not None:
            note = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
            if note is None:
                raise HTTPException(status_code=404, detail="Note not found")

        cur = conn.execute(
            """
            INSERT INTO assets (note_id, original_name, storage_name, mime_type, size_bytes, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (note_id, file.filename or storage_name, storage_name, mime_type, size_bytes, now),
        )
        asset_id = cur.lastrowid
        row = conn.execute(
            """
            SELECT id, note_id, original_name, mime_type, size_bytes, created_at
            FROM assets
            WHERE id = ?
            """,
            (asset_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Asset save failed")
    return AssetOut(**dict(row))


@app.post("/notes/{note_id}/attach-asset", response_model=AssetOut)
def attach_asset(note_id: int, payload: AttachAssetPayload) -> AssetOut:
    with get_conn() as conn:
        note = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
        if note is None:
            raise HTTPException(status_code=404, detail="Note not found")

        asset = conn.execute(
            "SELECT id FROM assets WHERE id = ?", (payload.asset_id,)
        ).fetchone()
        if asset is None:
            raise HTTPException(status_code=404, detail="Asset not found")

        conn.execute(
            "UPDATE assets SET note_id = ? WHERE id = ?", (note_id, payload.asset_id)
        )
        row = conn.execute(
            """
            SELECT id, note_id, original_name, mime_type, size_bytes, created_at
            FROM assets
            WHERE id = ?
            """,
            (payload.asset_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Asset attach failed")
    return AssetOut(**dict(row))


@app.get("/notes/{note_id}/assets", response_model=list[AssetOut])
def list_note_assets(note_id: int) -> list[AssetOut]:
    with get_conn() as conn:
        note = conn.execute("SELECT id FROM notes WHERE id = ?", (note_id,)).fetchone()
        if note is None:
            raise HTTPException(status_code=404, detail="Note not found")
        rows = conn.execute(
            """
            SELECT id, note_id, original_name, mime_type, size_bytes, created_at
            FROM assets
            WHERE note_id = ?
            ORDER BY created_at DESC
            """,
            (note_id,),
        ).fetchall()

    return [AssetOut(**dict(r)) for r in rows]


@app.get("/assets/{asset_id}")
def get_asset(asset_id: int) -> FileResponse:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT original_name, storage_name, mime_type FROM assets WHERE id = ?",
            (asset_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Asset not found")

    path = ASSET_DIR / row["storage_name"]
    if not path.exists():
        raise HTTPException(status_code=404, detail="Asset file missing")

    return FileResponse(path, media_type=row["mime_type"], filename=row["original_name"])


@app.post("/agent/tasks", response_model=AgentTaskOut, status_code=201)
def create_agent_task(payload: AgentTaskCreate) -> AgentTaskOut:
    now = utc_now_iso()

    with get_conn() as conn:
        note = conn.execute("SELECT id FROM notes WHERE id = ?", (payload.note_id,)).fetchone()
        if note is None:
            raise HTTPException(status_code=404, detail="Note not found")

        cur = conn.execute(
            """
            INSERT INTO agent_tasks (note_id, task_type, input_text, status, result_text, created_at, updated_at)
            VALUES (?, ?, ?, 'queued', NULL, ?, ?)
            """,
            (payload.note_id, payload.task_type, payload.input_text, now, now),
        )
        task_id = cur.lastrowid

        # MVP behavior: complete immediately with deterministic summary.
        result_text = (
            f"[{payload.task_type}] {payload.input_text[:180]}"
            if len(payload.input_text) > 180
            else f"[{payload.task_type}] {payload.input_text}"
        )
        done_at = utc_now_iso()
        conn.execute(
            """
            UPDATE agent_tasks
            SET status = 'done', result_text = ?, updated_at = ?
            WHERE id = ?
            """,
            (result_text, done_at, task_id),
        )

        row = conn.execute(
            """
            SELECT id, note_id, task_type, input_text, status, result_text, created_at, updated_at
            FROM agent_tasks
            WHERE id = ?
            """,
            (task_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=500, detail="Task create failed")
    return AgentTaskOut(**dict(row))


@app.get("/agent/tasks/{task_id}", response_model=AgentTaskOut)
def get_agent_task(task_id: int) -> AgentTaskOut:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, note_id, task_type, input_text, status, result_text, created_at, updated_at
            FROM agent_tasks
            WHERE id = ?
            """,
            (task_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return AgentTaskOut(**dict(row))


@app.post("/agent/tasks/{task_id}/cancel", response_model=AgentTaskOut)
def cancel_agent_task(task_id: int) -> AgentTaskOut:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT status FROM agent_tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Task not found")
        if row["status"] == "done":
            raise HTTPException(status_code=400, detail="Task already completed")

        now = utc_now_iso()
        conn.execute(
            "UPDATE agent_tasks SET status = 'cancelled', updated_at = ? WHERE id = ?",
            (now, task_id),
        )
        updated = conn.execute(
            """
            SELECT id, note_id, task_type, input_text, status, result_text, created_at, updated_at
            FROM agent_tasks
            WHERE id = ?
            """,
            (task_id,),
        ).fetchone()

    if updated is None:
        raise HTTPException(status_code=500, detail="Task cancel failed")
    return AgentTaskOut(**dict(updated))


@app.post("/auth/login", response_model=AuthLoginResponse)
def auth_login(payload: AuthLoginRequest) -> AuthLoginResponse:
    email = payload.email.strip().lower()
    now = utc_now_iso()
    with get_conn() as conn:
        whitelist = conn.execute(
            "SELECT enabled, role_hint FROM whitelist_emails WHERE email = ?",
            (email,),
        ).fetchone()
        if whitelist is None or int(whitelist["enabled"]) == 0:
            raise HTTPException(status_code=403, detail="Email is not whitelisted")

        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user is None:
            user_id = str(uuid4())
            conn.execute(
                """
                INSERT INTO users (id, email, display_name, role, status, is_email_whitelisted, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'active', 1, ?, ?)
                """,
                (user_id, email, email.split("@")[0], whitelist["role_hint"], now, now),
            )
            user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if user is None:
            raise HTTPException(status_code=500, detail="Failed to load user")
        if user["status"] in {"suspended", "deleted"}:
            raise HTTPException(status_code=403, detail="Account is disabled")

        identity = conn.execute(
            """
            SELECT * FROM auth_identities
            WHERE user_id = ? AND provider = 'local_password'
            """,
            (user["id"],),
        ).fetchone()
        if identity is None or not identity["password_hash"]:
            raise HTTPException(status_code=403, detail="Password login is not configured")

        try:
            PASSWORD_HASHER.verify(identity["password_hash"], payload.password)
        except VerifyMismatchError:
            raise HTTPException(status_code=401, detail="Invalid credentials") from None

        totp = conn.execute(
            "SELECT secret_encrypted, is_enabled FROM user_totp WHERE user_id = ?",
            (user["id"],),
        ).fetchone()
        if user["role"] == "admin" and totp is not None and int(totp["is_enabled"]) == 1:
            if not payload.totp_code:
                raise HTTPException(status_code=401, detail="TOTP code required for admin login")
            secret = decrypt_value(totp["secret_encrypted"])
            valid = pyotp.TOTP(secret).verify(payload.totp_code.strip(), valid_window=1)
            if not valid:
                raise HTTPException(status_code=401, detail="Invalid TOTP code")
            conn.execute(
                "UPDATE user_totp SET last_verified_at = ?, updated_at = ? WHERE user_id = ?",
                (now, now, user["id"]),
            )

        session_id = str(uuid4())
        raw_token = token_urlsafe(42)
        expires_at = (datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)).isoformat()

        conn.execute(
            """
            INSERT INTO login_sessions (id, user_id, refresh_token_hash, created_at, expires_at, last_seen_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, user["id"], token_hash(raw_token), now, expires_at, now),
        )
        conn.execute(
            "UPDATE users SET last_login_at = ?, last_active_at = ?, updated_at = ? WHERE id = ?",
            (now, now, now, user["id"]),
        )
        conn.execute(
            """
            UPDATE auth_identities
            SET last_login_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (now, now, identity["id"]),
        )
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()

    if user_row is None:
        raise HTTPException(status_code=500, detail="Failed to build auth response")
    return AuthLoginResponse(access_token=raw_token, user=_to_auth_user(user_row))


@app.post("/auth/logout")
def auth_logout(authorization: str | None = Header(default=None)) -> dict[str, bool]:
    token, _user = get_current_auth(authorization)
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            "UPDATE login_sessions SET revoked_at = ? WHERE refresh_token_hash = ?",
            (now, token_hash(token)),
        )
    return {"ok": True}


@app.get("/me", response_model=AuthUserOut)
def get_me(authorization: str | None = Header(default=None)) -> AuthUserOut:
    _token, user = get_current_auth(authorization)
    return user


@app.post("/auth/admin/totp/setup", response_model=TotpSetupOut)
def setup_admin_totp(
    rotate: bool = False,
    authorization: str | None = Header(default=None),
) -> TotpSetupOut:
    _token, user = get_admin_auth(authorization)
    now = utc_now_iso()
    secret: str
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id, secret_encrypted, is_enabled FROM user_totp WHERE user_id = ?",
            (user.id,),
        ).fetchone()
        if existing is None:
            secret = pyotp.random_base32()
            encrypted = encrypt_value(secret)
            conn.execute(
                """
                INSERT INTO user_totp (id, user_id, secret_encrypted, is_enabled, created_at, updated_at)
                VALUES (?, ?, ?, 0, ?, ?)
                """,
                (str(uuid4()), user.id, encrypted, now, now),
            )
        else:
            if rotate:
                secret = pyotp.random_base32()
                encrypted = encrypt_value(secret)
                conn.execute(
                    "UPDATE user_totp SET secret_encrypted = ?, is_enabled = 0, updated_at = ? WHERE user_id = ?",
                    (encrypted, now, user.id),
                )
            else:
                secret = decrypt_value(existing["secret_encrypted"])
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="Potion Notes")
    return TotpSetupOut(provisioning_uri=uri, otpauth_secret=secret)


@app.get("/auth/admin/totp/status", response_model=TotpStatusOut)
def admin_totp_status(authorization: str | None = Header(default=None)) -> TotpStatusOut:
    _token, user = get_admin_auth(authorization)
    with get_conn() as conn:
        row = conn.execute(
            "SELECT secret_encrypted, is_enabled FROM user_totp WHERE user_id = ?",
            (user.id,),
        ).fetchone()
    if row is None:
        return TotpStatusOut(has_secret=False, is_enabled=False)
    return TotpStatusOut(has_secret=bool(row["secret_encrypted"]), is_enabled=bool(row["is_enabled"]))


@app.post("/auth/admin/totp/enable")
def enable_admin_totp(
    payload: TotpEnableRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, bool]:
    _token, user = get_admin_auth(authorization)
    now = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT secret_encrypted FROM user_totp WHERE user_id = ?",
            (user.id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=400, detail="Call setup first")
        secret = decrypt_value(row["secret_encrypted"])
        valid = pyotp.TOTP(secret).verify(payload.code.strip(), valid_window=1)
        if not valid:
            raise HTTPException(status_code=400, detail="Invalid TOTP code")
        conn.execute(
            "UPDATE user_totp SET is_enabled = 1, updated_at = ?, last_verified_at = ? WHERE user_id = ?",
            (now, now, user.id),
        )
    return {"ok": True}


@app.get("/admin/users", response_model=list[UserOut])
def admin_list_users(authorization: str | None = Header(default=None)) -> list[UserOut]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, email, display_name, role, status, is_email_whitelisted, created_at, updated_at, last_login_at
            FROM users
            ORDER BY created_at DESC
            """
        ).fetchall()
    return [UserOut(**dict(r)) for r in rows]


@app.post("/admin/users", response_model=UserOut, status_code=201)
def admin_create_user(
    payload: UserCreateRequest,
    authorization: str | None = Header(default=None),
) -> UserOut:
    _token, admin = get_admin_auth(authorization)
    now = utc_now_iso()
    email = payload.email.strip().lower()
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing is not None:
            raise HTTPException(status_code=409, detail="User already exists")
        user_id = str(uuid4())
        conn.execute(
            """
            INSERT INTO users (id, email, display_name, role, status, is_email_whitelisted, created_at, updated_at, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                email,
                payload.display_name,
                payload.role,
                payload.status,
                1 if payload.whitelisted else 0,
                now,
                now,
                admin.id,
            ),
        )
        if payload.whitelisted:
            conn.execute(
                """
                INSERT INTO whitelist_emails (email, enabled, role_hint, created_at, updated_at)
                VALUES (?, 1, ?, ?, ?)
                ON CONFLICT(email) DO UPDATE SET enabled = 1, role_hint = excluded.role_hint, updated_at = excluded.updated_at
                """,
                (email, payload.role, now, now),
            )
        if payload.password:
            conn.execute(
                """
                INSERT INTO auth_identities (
                    id, user_id, provider, provider_subject, email_at_provider, password_hash,
                    password_updated_at, is_primary, is_verified, created_at, updated_at
                ) VALUES (?, ?, 'local_password', ?, ?, ?, ?, 1, 1, ?, ?)
                """,
                (
                    str(uuid4()),
                    user_id,
                    email,
                    email,
                    PASSWORD_HASHER.hash(payload.password),
                    now,
                    now,
                    now,
                ),
            )
        row = conn.execute(
            """
            SELECT id, email, display_name, role, status, is_email_whitelisted, created_at, updated_at, last_login_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="Failed to create user")
    return UserOut(**dict(row))


@app.patch("/admin/users/{user_id}", response_model=UserOut)
def admin_patch_user(
    user_id: str,
    payload: UserPatchRequest,
    authorization: str | None = Header(default=None),
) -> UserOut:
    _token, _admin = get_admin_auth(authorization)
    now = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="User not found")
        next_display_name = payload.display_name if payload.display_name is not None else row["display_name"]
        next_role = payload.role if payload.role is not None else row["role"]
        next_status = payload.status if payload.status is not None else row["status"]
        next_whitelisted = (
            int(payload.whitelisted) if payload.whitelisted is not None else row["is_email_whitelisted"]
        )
        conn.execute(
            """
            UPDATE users
            SET display_name = ?, role = ?, status = ?, is_email_whitelisted = ?, updated_at = ?
            WHERE id = ?
            """,
            (next_display_name, next_role, next_status, next_whitelisted, now, user_id),
        )
        if payload.password:
            identity = conn.execute(
                """
                SELECT id FROM auth_identities
                WHERE user_id = ? AND provider = 'local_password'
                """,
                (user_id,),
            ).fetchone()
            password_hash = PASSWORD_HASHER.hash(payload.password)
            if identity is None:
                conn.execute(
                    """
                    INSERT INTO auth_identities (
                        id, user_id, provider, provider_subject, email_at_provider, password_hash,
                        password_updated_at, is_primary, is_verified, created_at, updated_at
                    ) VALUES (?, ?, 'local_password', ?, ?, ?, ?, 1, 1, ?, ?)
                    """,
                    (str(uuid4()), user_id, row["email"], row["email"], password_hash, now, now, now),
                )
            else:
                conn.execute(
                    """
                    UPDATE auth_identities
                    SET password_hash = ?, password_updated_at = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (password_hash, now, now, identity["id"]),
                )
        if payload.whitelisted is not None:
            conn.execute(
                """
                INSERT INTO whitelist_emails (email, enabled, role_hint, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(email) DO UPDATE SET enabled = excluded.enabled, updated_at = excluded.updated_at
                """,
                (row["email"], 1 if payload.whitelisted else 0, next_role, now, now),
            )
        updated = conn.execute(
            """
            SELECT id, email, display_name, role, status, is_email_whitelisted, created_at, updated_at, last_login_at
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()
    if updated is None:
        raise HTTPException(status_code=500, detail="Failed to update user")
    return UserOut(**dict(updated))


@app.get("/admin/whitelist", response_model=list[WhitelistOut])
def admin_list_whitelist(
    authorization: str | None = Header(default=None),
) -> list[WhitelistOut]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT email, enabled, role_hint, notes, updated_at FROM whitelist_emails ORDER BY email ASC"
        ).fetchall()
    return [
        WhitelistOut(
            email=r["email"],
            enabled=bool(r["enabled"]),
            role_hint=r["role_hint"],
            notes=r["notes"],
            updated_at=r["updated_at"],
        )
        for r in rows
    ]


@app.post("/admin/whitelist", response_model=WhitelistOut)
def admin_upsert_whitelist(
    payload: WhitelistUpsertRequest,
    authorization: str | None = Header(default=None),
) -> WhitelistOut:
    _token, _admin = get_admin_auth(authorization)
    email = payload.email.strip().lower()
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO whitelist_emails (email, enabled, role_hint, created_at, updated_at, notes)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                enabled = excluded.enabled,
                role_hint = excluded.role_hint,
                updated_at = excluded.updated_at,
                notes = excluded.notes
            """,
            (email, 1 if payload.enabled else 0, payload.role_hint, now, now, payload.notes),
        )
        conn.execute(
            "UPDATE users SET is_email_whitelisted = ?, updated_at = ? WHERE email = ?",
            (1 if payload.enabled else 0, now, email),
        )
        row = conn.execute(
            "SELECT email, enabled, role_hint, notes, updated_at FROM whitelist_emails WHERE email = ?",
            (email,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="Failed to upsert whitelist")
    return WhitelistOut(
        email=row["email"],
        enabled=bool(row["enabled"]),
        role_hint=row["role_hint"],
        notes=row["notes"],
        updated_at=row["updated_at"],
    )


@app.delete("/admin/whitelist/{email}")
def admin_delete_whitelist(
    email: str,
    authorization: str | None = Header(default=None),
) -> dict[str, bool]:
    _token, _admin = get_admin_auth(authorization)
    now = utc_now_iso()
    normalized = email.strip().lower()
    with get_conn() as conn:
        conn.execute("DELETE FROM whitelist_emails WHERE email = ?", (normalized,))
        conn.execute(
            "UPDATE users SET is_email_whitelisted = 0, updated_at = ? WHERE email = ?",
            (now, normalized),
        )
    return {"ok": True}


@app.get("/admin/llm/model-pricing", response_model=list[LlmModelPricingOut])
def admin_list_model_pricing(
    provider: str = "gemini",
    authorization: str | None = Header(default=None),
) -> list[LlmModelPricingOut]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM llm_model_pricing
            WHERE provider = ?
            ORDER BY model_code ASC
            """,
            (provider.strip().lower(),),
        ).fetchall()
    return [
        LlmModelPricingOut(
            id=r["id"],
            provider=r["provider"],
            model_code=r["model_code"],
            input_price_per_1m_usd=r["input_price_per_1m_usd"],
            output_price_per_1m_usd=r["output_price_per_1m_usd"],
            input_price_long_per_1m_usd=r["input_price_long_per_1m_usd"],
            output_price_long_per_1m_usd=r["output_price_long_per_1m_usd"],
            long_context_threshold_tokens=r["long_context_threshold_tokens"],
            input_token_limit=r["input_token_limit"],
            output_token_limit=r["output_token_limit"],
            exclude_from_picker=bool(r["exclude_from_picker"]),
            notes=r["notes"],
            updated_at=r["updated_at"],
        )
        for r in rows
    ]


@app.post("/admin/llm/model-pricing", response_model=LlmModelPricingOut)
def admin_upsert_model_pricing(
    payload: LlmModelPricingUpsertRequest,
    authorization: str | None = Header(default=None),
) -> LlmModelPricingOut:
    _token, _admin = get_admin_auth(authorization)
    now = utc_now_iso()
    provider = payload.provider.strip().lower()
    model_code = payload.model_code.strip()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM llm_model_pricing WHERE provider = ? AND model_code = ?",
            (provider, model_code),
        ).fetchone()
        if existing is None:
            row_id = str(uuid4())
            conn.execute(
                """
                INSERT INTO llm_model_pricing (
                    id, provider, model_code, input_price_per_1m_usd, output_price_per_1m_usd,
                    input_price_long_per_1m_usd, output_price_long_per_1m_usd, long_context_threshold_tokens,
                    input_token_limit, output_token_limit, exclude_from_picker, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row_id,
                    provider,
                    model_code,
                    payload.input_price_per_1m_usd,
                    payload.output_price_per_1m_usd,
                    payload.input_price_long_per_1m_usd,
                    payload.output_price_long_per_1m_usd,
                    payload.long_context_threshold_tokens,
                    payload.input_token_limit,
                    payload.output_token_limit,
                    1 if payload.exclude_from_picker else 0,
                    payload.notes,
                    now,
                    now,
                ),
            )
        else:
            row_id = existing["id"]
            conn.execute(
                """
                UPDATE llm_model_pricing
                SET input_price_per_1m_usd = ?, output_price_per_1m_usd = ?,
                    input_price_long_per_1m_usd = ?, output_price_long_per_1m_usd = ?,
                    long_context_threshold_tokens = ?, input_token_limit = ?, output_token_limit = ?,
                    exclude_from_picker = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    payload.input_price_per_1m_usd,
                    payload.output_price_per_1m_usd,
                    payload.input_price_long_per_1m_usd,
                    payload.output_price_long_per_1m_usd,
                    payload.long_context_threshold_tokens,
                    payload.input_token_limit,
                    payload.output_token_limit,
                    1 if payload.exclude_from_picker else 0,
                    payload.notes,
                    now,
                    row_id,
                ),
            )
        row = conn.execute("SELECT * FROM llm_model_pricing WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="Failed to save model pricing")
    return LlmModelPricingOut(
        id=row["id"],
        provider=row["provider"],
        model_code=row["model_code"],
        input_price_per_1m_usd=row["input_price_per_1m_usd"],
        output_price_per_1m_usd=row["output_price_per_1m_usd"],
        input_price_long_per_1m_usd=row["input_price_long_per_1m_usd"],
        output_price_long_per_1m_usd=row["output_price_long_per_1m_usd"],
        long_context_threshold_tokens=row["long_context_threshold_tokens"],
        input_token_limit=row["input_token_limit"],
        output_token_limit=row["output_token_limit"],
        exclude_from_picker=bool(row["exclude_from_picker"]),
        notes=row["notes"],
        updated_at=row["updated_at"],
    )


@app.post("/admin/llm/model-pricing/reload", response_model=PricingReloadOut)
def admin_reload_model_pricing(
    provider: str = "gemini",
    authorization: str | None = Header(default=None),
) -> PricingReloadOut:
    _token, _admin = get_admin_auth(authorization)
    normalized = provider.strip().lower()
    if normalized == "gemini":
        csv_path = GEMINI_PRICING_CSV
    else:
        raise HTTPException(status_code=400, detail=f"No CSV configured for provider: {normalized}")
    count = sync_model_pricing_from_csv(normalized, csv_path)
    return PricingReloadOut(provider=normalized, csv_path=str(csv_path), upserted_count=count)


@app.post("/admin/llm/gemini/validate-key", response_model=GeminiKeyValidateResponse)
def admin_validate_gemini_key(
    payload: GeminiKeyValidateRequest,
    authorization: str | None = Header(default=None),
) -> GeminiKeyValidateResponse:
    _token, _admin = get_admin_auth(authorization)
    auth_mode = payload.auth_mode
    try:
        if auth_mode == "vertex_service_account":
            service_json = (payload.service_account_json or "").strip()
            project_id = (payload.project_id or "").strip()
            if not service_json:
                raise HTTPException(status_code=400, detail="service_account_json is required")
            if not project_id:
                raise HTTPException(status_code=400, detail="project_id is required")
            models = _gemini_list_models_vertex(
                service_account_json=service_json,
                project_id=project_id,
                location=(payload.location or "us-central1").strip(),
            )
        else:
            api_key = (payload.api_key or "").strip()
            if not api_key:
                raise HTTPException(status_code=400, detail="api_key is required")
            models = _gemini_list_models(api_key)
    except HTTPException:
        raise
    except Exception as exc:
        raise _normalize_gemini_auth_error(exc) from exc
    if not models:
        raise HTTPException(status_code=400, detail="No generative Gemini models available")
    return GeminiKeyValidateResponse(
        valid=True,
        message=f"Gemini validation succeeded ({auth_mode}). Loaded {len(models)} models.",
        models=models,
    )


@app.post("/admin/llm/gemini/models-from-saved-key", response_model=GeminiKeyValidateResponse)
def admin_list_gemini_models_from_saved_key(
    payload: GeminiSavedModelsRequest,
    authorization: str | None = Header(default=None),
) -> GeminiKeyValidateResponse:
    _token, _admin = get_admin_auth(authorization)
    provider = payload.provider.strip().lower()
    if provider != "gemini":
        raise HTTPException(status_code=400, detail="Only gemini provider is supported for this endpoint")
    alias = payload.key_alias.strip()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT auth_mode, credential_encrypted, api_key_encrypted, config_json, enabled
            FROM llm_provider_keys
            WHERE provider = ? AND key_alias = ?
            ORDER BY updated_at DESC
            LIMIT 1
            """,
            (provider, alias),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Saved key alias not found")
    if int(row["enabled"] or 0) == 0:
        raise HTTPException(status_code=400, detail="Saved key alias is disabled")
    auth_mode = row["auth_mode"] or "api_key"
    encrypted = row["credential_encrypted"] or row["api_key_encrypted"]
    if not encrypted:
        raise HTTPException(status_code=400, detail="Saved key has no credential")
    credential = decrypt_value(encrypted)
    cfg = {}
    if row["config_json"]:
        try:
            cfg = json.loads(row["config_json"])
        except Exception:
            cfg = {}
    try:
        if auth_mode == "vertex_service_account":
            project_id = str(cfg.get("project_id") or "").strip()
            location = str(cfg.get("location") or "us-central1").strip()
            if not project_id:
                raise HTTPException(status_code=400, detail="Saved key is missing project_id in config")
            models = _gemini_list_models_vertex(
                service_account_json=credential,
                project_id=project_id,
                location=location,
            )
        else:
            models = _gemini_list_models(credential)
    except HTTPException:
        raise
    except Exception as exc:
        raise _normalize_gemini_auth_error(exc) from exc
    return GeminiKeyValidateResponse(
        valid=True,
        message=f"Loaded {len(models)} models from saved key alias `{alias}` ({auth_mode}).",
        models=models,
    )


@app.get("/admin/llm/provider-keys", response_model=list[LlmProviderKeyOut])
def admin_list_llm_provider_keys(
    authorization: str | None = Header(default=None),
) -> list[LlmProviderKeyOut]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, provider, key_alias, auth_mode, config_json, enabled, is_primary, default_model_code, updated_at
            FROM llm_provider_keys
            ORDER BY provider ASC, updated_at DESC
            """
        ).fetchall()
    items: list[LlmProviderKeyOut] = []
    for r in rows:
        cfg = {}
        if r["config_json"]:
            try:
                cfg = json.loads(r["config_json"])
            except Exception:
                cfg = {}
        items.append(
            LlmProviderKeyOut(
                id=r["id"],
                provider=r["provider"],
                key_alias=r["key_alias"],
                auth_mode=r["auth_mode"] or "api_key",
                project_id=cfg.get("project_id"),
                location=cfg.get("location"),
                enabled=bool(r["enabled"]),
                is_primary=bool(r["is_primary"]),
                default_model_code=r["default_model_code"],
                updated_at=r["updated_at"],
            )
        )
    return items


@app.post("/admin/llm/provider-keys", response_model=LlmProviderKeyOut)
def admin_upsert_llm_provider_key(
    payload: LlmProviderKeyUpsertRequest,
    authorization: str | None = Header(default=None),
) -> LlmProviderKeyOut:
    _token, _admin = get_admin_auth(authorization)
    now = utc_now_iso()
    provider = payload.provider.strip().lower()
    auth_mode = payload.auth_mode
    credential_raw = (payload.api_key or "").strip()
    config: dict[str, Any] = {}
    if provider == "gemini":
        try:
            if auth_mode == "vertex_service_account":
                service_json = (payload.service_account_json or "").strip()
                project_id = (payload.project_id or "").strip()
                location = (payload.location or "us-central1").strip()
                if not service_json:
                    raise HTTPException(status_code=400, detail="service_account_json is required")
                if not project_id:
                    raise HTTPException(status_code=400, detail="project_id is required")
                _gemini_list_models_vertex(
                    service_account_json=service_json,
                    project_id=project_id,
                    location=location,
                )
                credential_raw = service_json
                config = {"project_id": project_id, "location": location}
            else:
                if not credential_raw:
                    raise HTTPException(status_code=400, detail="api_key is required")
                _gemini_list_models(credential_raw)
        except HTTPException:
            raise
        except Exception as exc:
            raise _normalize_gemini_auth_error(exc) from exc
    else:
        if not credential_raw:
            raise HTTPException(status_code=400, detail="api_key is required")
        auth_mode = "api_key"
    with get_conn() as conn:
        if payload.is_primary:
            conn.execute("UPDATE llm_provider_keys SET is_primary = 0 WHERE provider = ?", (provider,))
        existing = conn.execute(
            """
            SELECT id FROM llm_provider_keys
            WHERE provider = ? AND key_alias = ?
            """,
            (provider, payload.key_alias),
        ).fetchone()
        encrypted = encrypt_value(credential_raw)
        config_json = json.dumps(config) if config else None
        if existing is None:
            key_id = str(uuid4())
            conn.execute(
                """
                INSERT INTO llm_provider_keys (
                    id, provider, key_alias, api_key_encrypted, credential_encrypted, auth_mode, config_json,
                    enabled, is_primary, default_model_code, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    key_id,
                    provider,
                    payload.key_alias,
                    encrypted,
                    encrypted,
                    auth_mode,
                    config_json,
                    1 if payload.enabled else 0,
                    1 if payload.is_primary else 0,
                    payload.default_model_code,
                    now,
                    now,
                ),
            )
        else:
            key_id = existing["id"]
            conn.execute(
                """
                UPDATE llm_provider_keys
                SET api_key_encrypted = ?, credential_encrypted = ?, auth_mode = ?, config_json = ?,
                    enabled = ?, is_primary = ?, default_model_code = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    encrypted,
                    encrypted,
                    auth_mode,
                    config_json,
                    1 if payload.enabled else 0,
                    1 if payload.is_primary else 0,
                    payload.default_model_code,
                    now,
                    key_id,
                ),
            )
        row = conn.execute(
            """
            SELECT id, provider, key_alias, auth_mode, config_json, enabled, is_primary, default_model_code, updated_at
            FROM llm_provider_keys
            WHERE id = ?
            """,
            (key_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="Failed to save provider key")
    row_cfg = {}
    if row["config_json"]:
        try:
            row_cfg = json.loads(row["config_json"])
        except Exception:
            row_cfg = {}
    return LlmProviderKeyOut(
        id=row["id"],
        provider=row["provider"],
        key_alias=row["key_alias"],
        auth_mode=row["auth_mode"] or "api_key",
        project_id=row_cfg.get("project_id"),
        location=row_cfg.get("location"),
        enabled=bool(row["enabled"]),
        is_primary=bool(row["is_primary"]),
        default_model_code=row["default_model_code"],
        updated_at=row["updated_at"],
    )


@app.get("/admin/llm/models", response_model=list[LlmModelOut])
def admin_list_llm_models(
    authorization: str | None = Header(default=None),
) -> list[LlmModelOut]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, provider, model_code, enabled, is_primary, updated_at
            FROM llm_models
            ORDER BY provider ASC, model_code ASC
            """
        ).fetchall()
    return [
        LlmModelOut(
            id=r["id"],
            provider=r["provider"],
            model_code=r["model_code"],
            enabled=bool(r["enabled"]),
            is_primary=bool(r["is_primary"]),
            updated_at=r["updated_at"],
        )
        for r in rows
    ]


@app.post("/admin/llm/models", response_model=LlmModelOut)
def admin_upsert_llm_model(
    payload: LlmModelUpsertRequest,
    authorization: str | None = Header(default=None),
) -> LlmModelOut:
    _token, _admin = get_admin_auth(authorization)
    now = utc_now_iso()
    provider = payload.provider.strip().lower()
    model_code = payload.model_code.strip()
    with get_conn() as conn:
        if payload.is_primary:
            conn.execute("UPDATE llm_models SET is_primary = 0 WHERE provider = ?", (provider,))
        row = conn.execute(
            "SELECT id FROM llm_models WHERE provider = ? AND model_code = ?",
            (provider, model_code),
        ).fetchone()
        if row is None:
            model_id = str(uuid4())
            conn.execute(
                """
                INSERT INTO llm_models (id, provider, model_code, enabled, is_primary, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (model_id, provider, model_code, 1 if payload.enabled else 0, 1 if payload.is_primary else 0, now, now),
            )
        else:
            model_id = row["id"]
            conn.execute(
                """
                UPDATE llm_models
                SET enabled = ?, is_primary = ?, updated_at = ?
                WHERE id = ?
                """,
                (1 if payload.enabled else 0, 1 if payload.is_primary else 0, now, model_id),
            )
        updated = conn.execute(
            """
            SELECT id, provider, model_code, enabled, is_primary, updated_at
            FROM llm_models
            WHERE id = ?
            """,
            (model_id,),
        ).fetchone()
    if updated is None:
        raise HTTPException(status_code=500, detail="Failed to save model")
    return LlmModelOut(
        id=updated["id"],
        provider=updated["provider"],
        model_code=updated["model_code"],
        enabled=bool(updated["enabled"]),
        is_primary=bool(updated["is_primary"]),
        updated_at=updated["updated_at"],
    )


@app.delete("/admin/llm/models/{provider}/{model_code}")
def admin_delete_llm_model(
    provider: str,
    model_code: str,
    authorization: str | None = Header(default=None),
) -> dict[str, bool]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM llm_models WHERE provider = ? AND model_code = ?",
            (provider.strip().lower(), model_code.strip()),
        )
    return {"ok": True}


@app.get("/admin/llm/feature-routes", response_model=list[LlmFeatureRouteOut])
def admin_list_llm_feature_routes(
    authorization: str | None = Header(default=None),
) -> list[LlmFeatureRouteOut]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM llm_feature_routes
            ORDER BY feature_code ASC
            """
        ).fetchall()
    return [_to_feature_route_out(r) for r in rows]


@app.post("/admin/llm/feature-routes", response_model=LlmFeatureRouteOut)
def admin_upsert_llm_feature_route(
    payload: LlmFeatureRouteUpsertRequest,
    authorization: str | None = Header(default=None),
) -> LlmFeatureRouteOut:
    _token, _admin = get_admin_auth(authorization)
    now = utc_now_iso()
    feature_code = payload.feature_code.strip().lower()
    provider = payload.provider.strip().lower()
    model_code = payload.model_code.strip()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM llm_feature_routes WHERE feature_code = ?",
            (feature_code,),
        ).fetchone()
        if existing is None:
            row_id = str(uuid4())
            conn.execute(
                """
                INSERT INTO llm_feature_routes (
                    id, feature_code, display_name, provider, model_code, key_alias,
                    fallback_provider, fallback_model_code, temperature, max_output_tokens,
                    cost_budget_daily_usd, enabled, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row_id,
                    feature_code,
                    payload.display_name,
                    provider,
                    model_code,
                    payload.key_alias,
                    payload.fallback_provider.strip().lower() if payload.fallback_provider else None,
                    payload.fallback_model_code,
                    payload.temperature,
                    payload.max_output_tokens,
                    payload.cost_budget_daily_usd,
                    1 if payload.enabled else 0,
                    payload.notes,
                    now,
                    now,
                ),
            )
        else:
            row_id = existing["id"]
            conn.execute(
                """
                UPDATE llm_feature_routes
                SET display_name = ?, provider = ?, model_code = ?, key_alias = ?,
                    fallback_provider = ?, fallback_model_code = ?, temperature = ?, max_output_tokens = ?,
                    cost_budget_daily_usd = ?, enabled = ?, notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    payload.display_name,
                    provider,
                    model_code,
                    payload.key_alias,
                    payload.fallback_provider.strip().lower() if payload.fallback_provider else None,
                    payload.fallback_model_code,
                    payload.temperature,
                    payload.max_output_tokens,
                    payload.cost_budget_daily_usd,
                    1 if payload.enabled else 0,
                    payload.notes,
                    now,
                    row_id,
                ),
            )
        row = conn.execute("SELECT * FROM llm_feature_routes WHERE id = ?", (row_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=500, detail="Failed to save feature route")
    return _to_feature_route_out(row)


@app.delete("/admin/llm/feature-routes/{feature_code}")
def admin_delete_llm_feature_route(
    feature_code: str,
    authorization: str | None = Header(default=None),
) -> dict[str, bool]:
    _token, _admin = get_admin_auth(authorization)
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM llm_feature_routes WHERE feature_code = ?",
            (feature_code.strip().lower(),),
        )
    return {"ok": True}


@app.post("/admin/llm/feature-routes/reset-defaults")
def admin_reset_llm_feature_routes(
    authorization: str | None = Header(default=None),
) -> dict[str, int]:
    _token, _admin = get_admin_auth(authorization)
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute("DELETE FROM llm_feature_routes")
        for item in DEFAULT_FEATURE_ROUTES:
            conn.execute(
                """
                INSERT INTO llm_feature_routes (
                    id, feature_code, display_name, provider, model_code, key_alias,
                    fallback_provider, fallback_model_code, temperature, max_output_tokens,
                    cost_budget_daily_usd, enabled, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    item["feature_code"],
                    item.get("display_name"),
                    item["provider"],
                    item["model_code"],
                    item.get("key_alias"),
                    item.get("fallback_provider"),
                    item.get("fallback_model_code"),
                    item.get("temperature"),
                    item.get("max_output_tokens"),
                    item.get("cost_budget_daily_usd"),
                    int(item.get("enabled", 1)),
                    item.get("notes"),
                    now,
                    now,
                ),
            )
    return {"reset_count": len(DEFAULT_FEATURE_ROUTES)}

#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from argon2 import PasswordHasher

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.main import get_conn  # noqa: E402


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap first admin user")
    parser.add_argument("--email", required=True, help="Admin email")
    parser.add_argument("--password", required=True, help="Admin password")
    parser.add_argument("--display-name", default="Admin", help="Display name")
    args = parser.parse_args()

    email = args.email.strip().lower()
    hasher = PasswordHasher()
    now = utc_now_iso()

    with get_conn() as conn:
        user = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if user is None:
            user_id = str(uuid4())
            conn.execute(
                """
                INSERT INTO users (id, email, display_name, role, status, is_email_whitelisted, created_at, updated_at)
                VALUES (?, ?, ?, 'admin', 'active', 1, ?, ?)
                """,
                (user_id, email, args.display_name, now, now),
            )
        else:
            user_id = user["id"]
            conn.execute(
                """
                UPDATE users
                SET display_name = ?, role = 'admin', status = 'active', is_email_whitelisted = 1, updated_at = ?
                WHERE id = ?
                """,
                (args.display_name, now, user_id),
            )

        conn.execute(
            """
            INSERT INTO whitelist_emails (email, enabled, role_hint, created_at, updated_at)
            VALUES (?, 1, 'admin', ?, ?)
            ON CONFLICT(email) DO UPDATE SET enabled = 1, role_hint = 'admin', updated_at = excluded.updated_at
            """,
            (email, now, now),
        )

        identity = conn.execute(
            """
            SELECT id FROM auth_identities
            WHERE user_id = ? AND provider = 'local_password'
            """,
            (user_id,),
        ).fetchone()
        password_hash = hasher.hash(args.password)
        if identity is None:
            conn.execute(
                """
                INSERT INTO auth_identities (
                    id, user_id, provider, provider_subject, email_at_provider, password_hash,
                    password_updated_at, is_primary, is_verified, created_at, updated_at
                ) VALUES (?, ?, 'local_password', ?, ?, ?, ?, 1, 1, ?, ?)
                """,
                (str(uuid4()), user_id, email, email, password_hash, now, now, now),
            )
        else:
            conn.execute(
                """
                UPDATE auth_identities
                SET password_hash = ?, password_updated_at = ?, updated_at = ?, is_verified = 1
                WHERE id = ?
                """,
                (password_hash, now, now, identity["id"]),
            )

    print(f"Admin bootstrap complete for: {email}")
    print("Login via POST /auth/login")
    print("Then setup TOTP via POST /auth/admin/totp/setup and enable via /auth/admin/totp/enable")


if __name__ == "__main__":
    main()

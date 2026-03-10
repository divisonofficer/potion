from __future__ import annotations

import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator, Literal
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "notes.sqlite3"
ASSET_DIR = BASE_DIR / "assets"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_conn() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    with get_conn() as conn:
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

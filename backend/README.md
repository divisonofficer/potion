# Backend (FastAPI + SQLite)

## Run

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8100
```

## Endpoints

- `GET /health`
- `GET /notes`
- `POST /notes`
- `GET /notes/{id}`
- `PATCH /notes/{id}` (`base_revision` required, returns `409` on conflict)
- `GET /notes/{id}/history`
- `GET /notes/{id}/assets`
- `POST /assets/upload` (multipart form: `file`, optional `note_id`)
- `POST /notes/{id}/attach-asset`
- `GET /assets/{id}`
- `POST /agent/tasks`
- `GET /agent/tasks/{id}`
- `POST /agent/tasks/{id}/cancel`

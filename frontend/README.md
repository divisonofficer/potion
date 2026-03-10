# Frontend (Svelte + Vite)

## Run

```bash
cd frontend
npm install
# cp .env.example .env   # optional for local dev
npm run dev -- --host 0.0.0.0 --port 5183
```

API base is configured by `VITE_API_BASE`.
- If unset, frontend uses same-origin relative paths (good when served from backend `/`).
- For split local dev, set `VITE_API_BASE=http://localhost:8100`.

## MVP features

- Note list and note editor
- Save with revision-based backend conflict handling
- View revision history
- Upload attached assets and open files
- Run mock agent task per note

# AI 학습 필기 노트 (Android 태블릿 + Pen) — LLM/Notion 개발 Plan (for Claude)

> 목적: “필기 + 카메라 스캔 + 녹음(STT) + 마크다운 노트 + Notion 동기화”를 한 워크스페이스에서 다루고,  
> LLM(Gemini)을 **코딩 에이전트처럼 non-blocking(작업 큐 기반)** 으로 붙여서 노트를 자동 편집/보강/연결하는 앱을 만든다.

---

## 0. 범위/전제

### 범위 (MVP → Public)
- **MVP(개발/테스트)**: BYOK(개인 키) 허용 + 로컬 로깅 + Notion 연동(마크다운)
- **Public 릴리즈**: 서버(또는 Firebase) 기반 키/과금/크레딧 관리 + 안전한 로깅/관측

### 전제
- 노트 본문은 **Markdown**이 “소스 오브 트루스”
- Notion은 “DB + 백업 + PC 뷰어”로 사용
- LLM은 **노트 편집을 ‘패치’(diff)로 수행** (전체 갈아엎기 금지)

---

## 1. 아키텍처 개요 (권장)

### 1) 앱(태블릿)
- Note Editor: Markdown + Ink(펜 스트로크 레이어)
- Capture: Document/Whiteboard 스캔 → 이미지/PDF 첨부 → 텍스트화(OCR) → 노트 삽입
- Audio: 녹음 → STT → 노트 삽입
- Agent Panel: 작업 큐(여러 task 동시) + 취소/우선순위 + diff 적용/되돌리기

### 2) (Public) LLM Gateway 서버
- 역할: LLM 호출 프록시 + 크레딧 차감 + 사용량/비용 로깅 + 레이트리밋
- 저장: **메타데이터(영구) / 페이로드(임시) 분리**

### 3) Notion
- Note 1개 = Notion Page 1개
- Workspace(노트 목록) = Notion Data Source(테이블)

---

## 2. 에이전트 UX 규칙 (non-blocking)

- 유저 입력은 언제나 가능
- 모든 요청은 `AgentTask`로 큐에 들어감 (status: queued/running/waiting/cancelled/done)
- 같은 노트에 대한 write는 **단일 writer lock**
- 결과는:
  - 스트리밍 텍스트(설명/계획)
  - 구조화된 Patch(JSON)
  - diff preview
  - Apply / Undo

---

## 3. 비용/과금 로깅: “투트랙” 원칙

> 텍스트(Query/Response)를 DB에 그대로 저장하지 않는다.  
> **(1) 과금/통계용 메타데이터는 영구 저장**  
> **(2) 디버깅용 페이로드는 ‘필요할 때만’ + TTL로 임시 저장**

### A. Token_Usage_Log (영구)
- request_id (UUID, PK)
- user_id
- model_name
- prompt_token_count
- candidates_token_count
- thoughts_token_count (있으면 별도 저장)
- cached_content_token_count (있으면 별도 저장)
- total_token_count
- latency_ms
- status_code
- error_type / error_message (요약)
- **unit_price_snapshot** (입력/출력 단가) + **cost_usd** (호출 시점 원가)  
  - ※ 요금 변경이 있어도 과거 기록이 안 꼬이게 “원가”를 당시 계산해서 저장

### B. Request_Payload_Log (임시/TTL)
- request_id (FK)
- input_snippet (앞/뒤 100~200자 또는 요약)
- output_snippet (동일)
- input_sha256 / output_sha256 (원문 추적용)
- expires_at (예: 7~14일)
- status_code
- error_message (실패 시에는 원문에 가깝게 남겨도 됨)

### 저장 정책
- **성공(200)**: payload는 샘플링(예: 1~5%) 또는 저장 안 함
- **실패(4xx/5xx)**: payload 100% 저장(단, TTL)

---

## 4. 크레딧 차감 기준 (모델 교체에 강한 설계)

- 원칙: 토큰 그대로가 아니라 “가중 토큰(Weighted Tokens)”으로 크레딧 차감
- 기본 예시(출력이 입력보다 비싸면):
  - `W = prompt_tokens + w_out * output_tokens (+ w_thought * thoughts_tokens)`
- `credits = ceil(W / 1,000)` 같은 식으로 단위화

> 실제 가중치와 환율은 서버 설정값으로 관리 (A/B 가능)

---

## 5. Python 로깅 유틸리티/데코레이터 설계 (개발/운영 공통)

### 목표
- Gemini 응답 객체에서 `usage_metadata` 추출
- SQLite에 메타데이터 저장
- 디버깅 페이로드는 JSONL(로컬) 또는 TTL 테이블(서버)로 별도 저장
- Non-streaming / Streaming 모두 지원

### 제공할 것
- `extract_usage_metadata(response)`:
  - prompt_token_count / candidates_token_count / total_token_count
  - thoughts_token_count / cached_content_token_count
- `SqliteUsageStore`:
  - create table + insert
- `JsonlPayloadWriter`:
  - debug_log_YYYYMMDD.jsonl로 기록
- `generate_content_logged()`:
  - `client.models.generate_content(...)` 호출 + 로깅
- `generate_content_stream_logged()`:
  - `client.models.generate_content_stream(...)` 스트림을 그대로 yield
  - 마지막 chunk의 usage_metadata로 메타데이터 로깅

---

## 6. 운영/관측 체크리스트

- (필수) request_id 기반 트레이싱
- (필수) rate limit / retry / backoff 기록
- (필수) payload TTL purge (daily cron)
- (권장) 오류 분류:
  - 429 (rate limit)
  - 400 (invalid)
  - 401/403 (auth)
  - 5xx (provider)
- (권장) 비용 알람: 일/주/월 cost_usd threshold

---

## 7. 구현 단계 (MVP → Public)

### Phase 0: 로컬 개발
- [ ] BYOK(개인 키)로 Gemini 호출 성공
- [ ] usage_metadata 추출 및 SQLite 저장
- [ ] 스트리밍 호출에서도 마지막에 usage_metadata 로깅
- [ ] JSONL debug 로그(샘플링/TTL) 출력

### Phase 1: 서버 게이트웨이(크레딧)
- [ ] `/v1/agent/run` 같은 엔드포인트 설계 (stream 지원)
- [ ] credit ledger(충전/차감) 구현
- [ ] abuse 방지(쿼리/초, 일 크레딧 상한)
- [ ] payload 로그 TTL + 샘플링 정책 적용

### Phase 2: 앱과 결합
- [ ] 태블릿 앱이 task 큐로 호출
- [ ] diff/patch 적용/undo
- [ ] Notion 동기화(페이지 markdown GET/PATCH)

---

## 8. 테스트 플랜 (LLM 로깅)

- 단위 테스트
  - [ ] usage_metadata 파싱(딕셔너리/객체/None)
  - [ ] 예외 발생 시 status_code 매핑
  - [ ] TTL purge 동작
- 통합 테스트
  - [ ] non-streaming 1회 호출 → 메타데이터 저장 확인
  - [ ] streaming 호출 → 마지막에 메타데이터 저장 확인
  - [ ] 429 유도(레이드) → error 로깅 확인

---

## 부록: 용어
- **payload**: prompt/response 원문 텍스트(대용량)
- **metadata**: token usage, model, 시간, 상태 등(소용량)
- **TTL**: 일정 시간이 지나면 자동 삭제되는 정책


---

## 9. Multi-platform MVP sync strategy (cheap, practical, 5-user scale)

### Recommendation summary
For the MVP, do **not** overbuild:
- **Tablet handwriting app**: native Android app
- **Laptop / phone access**: web app
- **Backend**: small web server + SQLite + local file storage
- **Offsite backup**: Google Cloud Storage bucket (nightly / periodic backup)
- **Auth**: Google sign-in + server-side whitelist
- **Admin**: one admin account manages whitelist + LLM API keys

This split is intentionally asymmetric:
- **Android app** is the only full-featured stylus/ink editor
- **Web app** focuses on markdown editing, viewing images/ink previews, photo/audio capture, task monitoring
- Web can treat ink as **viewable / movable / attachable** first, and only later become a full ink editor if needed

### Why this split
- Android has the best native stylus APIs (pressure, tilt, hover, palm rejection, low-latency rendering)
- Web is the cheapest way to support laptop + phone immediately
- For 5 test users, SQLite + filesystem is simpler and cheaper than standing up MySQL/Postgres/Firestore
- A tiny server can handle this if binary assets are stored as files instead of DB blobs

### 9.1 Client split

#### A. Android tablet app (native)
Responsibilities:
- Stylus-first ink input
- Ink chunk grouping / overlay / drag-to-insert
- Camera scan / photo capture
- Audio recording + commit buttons
- Local offline queue
- Background sync

Recommended stack:
- Kotlin + Android Studio
- Jetpack Compose for app UI
- Native touch/stylus handling for the ink surface (Compose or View-based drawing layer as needed)

#### B. Web app
Responsibilities:
- Read/write markdown notes
- View images / attached scans / audio clips
- View ink chunk previews and recognized text
- Trigger agent tasks
- Admin page (whitelist, API key config, logs)

Recommended stack:
- React / Next.js or a small SPA
- Canvas/SVG renderer for ink preview
- Read-only or limited ink manipulation for MVP

### 9.2 Backend and storage

#### Core principle
Store **metadata in SQLite** and **binary-ish assets as files**.

#### SQLite stores
- users
- whitelist
- sessions
- notes
- note_revisions
- assets metadata
- agent_tasks
- credit_ledger (later)
- llm_usage_log
- request_payload_log (TTL/purge)

#### Filesystem stores
- markdown snapshots (optional)
- ink JSON payloads
- ink preview images (png/webp)
- captured photos / scans
- audio clips

#### Storage layout example
```text
/data/app/
  main.sqlite3
  assets/
    note_{note_id}/
      ink/
        chunk_{chunk_id}.json
        chunk_{chunk_id}.webp
      images/
        img_{asset_id}.jpg
      audio/
        clip_{clip_id}.m4a
  backups/
```

### 9.3 What is canonical for each content type

- **Markdown note body**: canonical in SQLite (`notes.current_markdown`)
- **Ink**: canonical as stroke JSON file
- **Ink preview**: derived artifact (`.webp` or `.png`)
- **Photo / scan**: original file + optional processed file
- **Audio**: original clip file
- **Recognized text / OCR / summaries**: metadata or note patch result, not canonical source

This keeps the system cheap and portable.

### 9.4 Sync protocol (MVP-simple, not CRDT)

Do not build CRDT first.

Use a simple optimistic-revision model:

#### Note fields
- `note_id`
- `current_markdown`
- `revision`
- `updated_at`
- `updated_by`

#### Sync flow
1. Client fetches note with `revision`
2. Client edits locally
3. Client sends patch with `base_revision`
4. Server:
   - if `base_revision == current revision`: apply patch, increment revision
   - else: return `409 conflict`
5. Client refetches and retries / asks user to resolve

For the MVP, conflict frequency should be low because:
- same user, few devices
- note writes are mostly sequential
- agent writes are serialized server-side per note

### 9.5 Recommended API surface

#### Auth
- `POST /auth/google/web`
- `POST /auth/google/android`
- `POST /auth/logout`
- `GET /me`

#### Notes
- `GET /notes`
- `GET /notes/{id}`
- `PATCH /notes/{id}`  (markdown patch + base_revision)
- `POST /notes`
- `GET /notes/{id}/history`

#### Assets
- `POST /assets/upload`
- `GET /assets/{id}`
- `POST /notes/{id}/attach-asset`

#### Agent
- `POST /agent/tasks`
- `GET /agent/tasks/{id}`
- `POST /agent/tasks/{id}/cancel`

#### Admin
- `GET /admin/whitelist`
- `POST /admin/whitelist`
- `DELETE /admin/whitelist/{email}`
- `GET /admin/config`
- `PATCH /admin/config`

### 9.6 Auth + whitelist model

Use Google sign-in, but access is controlled by your own server-side whitelist.

#### Flow
1. User signs in with Google
2. Backend verifies identity
3. Backend checks:
   - `email` is in whitelist
   - account status is active
4. Backend creates app session / JWT
5. Admin can add/remove test users without redeploy

#### SQLite tables
- `users(id, google_sub, email, name, role, status, created_at, last_login_at)`
- `whitelist(email, role, enabled, note, created_at)`
- `app_config(key, value)`  # for admin-managed feature flags / config
- `llm_keys(provider, key_alias, encrypted_value, enabled, updated_at)`

### 9.7 Cheapest storage choice: local disk first, GCS for backup

For this MVP, the cheapest practical choice is:
- **Primary storage**: your small server's local disk
- **Primary DB**: SQLite
- **Offsite backup**: Google Cloud Storage

Do not put all note traffic directly on GCS first.
Do not stand up Cloud SQL or Firestore first unless the tiny server becomes a problem.

#### Backup plan
- SQLite backup every night (or every few hours)
- Asset directory rsync / tar backup to GCS
- Keep rolling snapshots (e.g. last 7 daily, last 4 weekly)

### 9.8 Ink data design for cross-platform

For cross-platform portability, ink should be stored as device-independent JSON.

#### InkChunk JSON example
```json
{
  "chunk_id": "ink_123",
  "note_id": "note_42",
  "created_at": "2026-03-10T10:30:00Z",
  "bbox": [120, 240, 880, 420],
  "strokes": [
    {
      "tool": "pen",
      "color": "#111111",
      "width": 2.4,
      "points": [
        {"x": 123.0, "y": 245.0, "p": 0.72, "t": 1710066600.123},
        {"x": 126.0, "y": 247.5, "p": 0.74, "t": 1710066600.132}
      ]
    }
  ],
  "recognized_text": "chain rule",
  "recognition_confidence": 0.82,
  "preview_asset_id": "asset_preview_123"
}
```

Web can render this using Canvas/SVG without needing Android-specific logic.

### 9.9 What to keep out of SQLite
Keep these OUT of SQLite as much as possible:
- raw images
- audio blobs
- large pen raster exports
- full LLM prompt/response payloads
- large OCR dumps unless needed

SQLite should hold:
- metadata
- note bodies
- revisions
- task state
- usage logs
- auth / admin state

### 9.10 Development recommendation: is Android Studio mandatory?

No, **multi-platform does not force the whole project into Android Studio**.

Recommended split:
- **Backend**: separate web server project
- **Web frontend**: separate web project
- **Tablet handwriting client**: Android Studio project

For the stylus experience, a native Android client is the lowest-risk path.
You can still share:
- API schema
- note patch schema
- task schema
- storage model
- auth/session rules

Optional future sharing:
- Kotlin Multiplatform for shared business logic
- shared markdown / patch / sync library

But for the MVP, keep it simple:
- web is web
- android is android
- backend is backend

### 9.11 Recommended MVP scope for multi-platform
- Android app:
  - full ink
  - audio commit
  - photo capture
  - queue + sync
- Web:
  - note list
  - markdown editor
  - asset viewer
  - task list
  - admin console
- Backend:
  - Google auth + whitelist
  - SQLite
  - file storage
  - agent task endpoints
  - nightly GCS backup

### 9.12 Upgrade path later
If the MVP works and load grows:
1. move assets from local disk to object storage
2. keep SQLite for metadata for a while
3. if concurrent writes become painful, move DB to Postgres
4. only then consider richer collaboration (section locks / CRDT)


---

## 10. Final MVP architecture decision (recommended)

### Final recommendation
For the MVP, use a **three-part architecture**:
1. **Web server / backend** on your small server
2. **Web frontend** for laptop + phone access
3. **Native Android app** for tablet handwriting and capture

### Why this is the best fit now
- It keeps the stylus experience native on Android, where the platform has the strongest stylus APIs.
- It keeps laptop and phone support cheap by using a normal web frontend.
- It avoids overbuilding cloud infra for a 5-user test.
- It lets you keep the backend very small: SQLite + local files + periodic cloud backup.

### Backend rules
- Use **SQLite** as the primary metadata DB.
- Use **local disk** as the primary asset store.
- Use **Google Cloud Storage only for backup/archive**, not as the hot path for every note read/write.
- Use **server-side Google-auth whitelist checks** to gate access.
- Use an **admin account** to manage:
  - test-user whitelist
  - LLM provider keys / key aliases
  - feature flags / quotas

### Sync rules
- Markdown note body syncs by revision-based patching.
- Ink syncs as JSON stroke files plus preview image.
- Images/audio sync as uploaded assets referenced by note metadata.
- Agent writes are serialized per note on the server.

### Client responsibilities
#### Android tablet app
- primary stylus client
- primary audio capture client
- primary camera capture client
- local queue + offline-first uploads

#### Web app
- fallback client when the tablet is not present
- markdown editing
- note browsing
- asset viewing
- task queue monitoring
- admin console

### Explicit non-goals for MVP
- no CRDT
- no full collaborative editing
- no web-first full stylus editor
- no Cloud SQL / Firestore unless the tiny server becomes a bottleneck

### Re-evaluate later if any of these happen
- more than ~20 active users
- frequent multi-device concurrent edits on the same note
- asset storage starts filling the server disk too quickly
- admin/backup tasks become too manual

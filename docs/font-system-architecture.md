# Korean Handwriting Font System MVP

## Curated starter pack

This MVP uses a developer-curated starter pack instead of exposing the full 109-font CLOVA handwriting set.

- Body: `강부장님체`, `고려글꼴`, `느릿느릿체`
- Title: `가람연꽃`, `갈맷글`, `강인한 위로`
- Handwriting: `나눔손글씨 펜`, `나눔손글씨 붓`, `세아체`, `다행체`, `규리의 일기`, `끄트머리체`
- Memo: `딸에게 엄마가`, `나무정원`

The catalog data lives in [fontCatalog.js](/home/jinnyeong/potion/frontend/src/lib/fontCatalog.js).

## Data model

`font_catalog` entry shape:

```json
{
  "id": "handwriting.sea",
  "display_name": "세아체",
  "category": "handwriting",
  "source_url": "https://ssl.pstatic.net/static/clova/service/clova_ai/event/handwriting/download/나눔손글씨 세아체.ttf",
  "license_name": "NAVER 나눔글꼴 라이선스",
  "license_url": "https://help.naver.com/support/contents/contents.help?serviceNo=1074&categoryNo=3497",
  "commercial_use_allowed": true,
  "app_bundle_allowed": true,
  "web_bundle_allowed": true,
  "font_files": [
    {
      "asset_path": "/fonts/naver/NanumSeACe.woff2",
      "android_asset_path": "fonts/NanumSeACe.ttf",
      "original_file_name": "나눔손글씨 세아체.ttf",
      "format": "woff2",
      "weight": 400,
      "style": "normal"
    }
  ],
  "css_font_family": "\"NanumSeACe\", \"Nanum Pen Script\", cursive"
}
```

`note_meta` shape:

```json
{
  "version": 1,
  "editorMode": "block",
  "themeId": "default-study",
  "noteFontToken": "body.nanum-gothic",
  "blockOrder": ["block_1", "block_2"],
  "blockStyles": [
    {
      "blockId": "block_1",
      "blockType": "heading",
      "fontToken": "title.nanum-square-neo"
    }
  ]
}
```

Rules:

- Markdown stays canonical.
- Only `fontToken` is stored for theme/block styling.
- Font files are curated and bundled by developers, not user-uploaded.
- Block text is not duplicated into `note_meta`.

## Markdown and block metadata design

MVP block types:

- `heading`
- `paragraph`
- `bullet`
- `callout`
- `memo`

Markdown mapping:

- `heading` -> `## Heading`
- `paragraph` -> plain paragraph
- `bullet` -> `- item`
- `callout` -> `> [!NOTE] ...`
- `memo` -> `%%memo ...` as an editor-owned extension marker

Block identity strategy:

- `blockOrder` stores stable block ids in rendered order.
- `blockStyles` stores `blockId -> fontToken`.
- If markdown is imported without metadata, the parser regenerates block ids and applies the active note theme.

## Web implementation plan

- Use the block editor as the default editing mode.
- Keep raw markdown hidden behind a preview/debug toggle.
- Load common body fonts at app start.
- Lazy-load title, memo, and rare handwriting fonts with on-demand `@font-face` registration.
- Use `fontToken -> css_font_family` through the curated catalog only.
- Show a note-level theme picker and a toolbar row of recommended fonts based on block type.

Recommended web runtime split:

- Eager: `강부장님체`, `고려글꼴`, `강인한 위로`
- Lazy: other curated CLOVA handwriting fonts

## Android implementation plan

- Store `noteMeta` alongside markdown in Room.
- Keep markdown as sync/export payload.
- Map `fontToken` to bundled `res/font` or cached files from app-managed storage.
- Prebundle body fonts and the smallest high-frequency title font set.
- Lazy-copy less common handwriting fonts from an app-owned download/cache directory.
- Render block fonts in Compose with a `FontResolver` keyed by `fontToken`.

Suggested Kotlin layers:

- `FontCatalogEntry`
- `FontResolver`
- `NoteMeta`
- `BlockStyleRef`
- `MarkdownBlockParser`

## Admin workflow

1. Product/admin proposes new fonts from official NAVER pages only.
2. Developer verifies license text, download origin, and bundleability.
3. Developer adds the font entry to `fontCatalog`.
4. Developer adds web and Android bundle paths.
5. QA validates rendering, fallback behavior, lazy loading, and note export.
6. Release notes record the exact font version or zip source used.

MVP intentionally excludes arbitrary user font uploads.

## Safe licensing checklist

- Confirm the font appears on an official NAVER font page.
- Confirm commercial use is explicitly allowed.
- Confirm bundling/redistribution is explicitly allowed with license text included.
- Store `source_url`, `license_name`, and `license_url` in the catalog entry.
- Keep the downloaded zip or asset manifest in internal release records.
- Do not ingest fonts from mirrors, blogs, GitHub reposts, or runtime scraping.
- Bundle the license text in app/web distribution artifacts.
- Treat `https://hangeul.naver.com/font` and the linked NAVER license page as the source of truth.

## Migration-safe sync architecture

- `markdown` remains the canonical cross-platform field.
- `note_meta` is additive JSON that can evolve without rewriting existing markdown.
- Future Firebase auth can attach user identity without changing note payload shape.
- Future sync can use revision-based patching on markdown plus last-write-wins or merge-on-conflict for `note_meta`.
- Because actual font assets are referenced by token, cross-platform sync never transmits binary font files.

Recommended future shared note payload:

```json
{
  "id": 42,
  "title": "Linear Algebra Week 3",
  "current_markdown": "## Eigenvalues\n\n...",
  "note_meta": {
    "version": 1,
    "themeId": "paper-serif",
    "blockStyles": []
  },
  "revision": 8,
  "updated_at": "2026-03-10T08:10:00Z"
}
```

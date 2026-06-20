---
name: backend-code-review
description: >-
  Conduct structured code reviews of app/backend/ in DeepGaze: layered architecture,
  security, async/logging, model cache, WebSocket, upload handling, and backlog
  updates. Use when the user asks for backend code review, re-review after fixes,
  or to update _local_docs/backlog.md with BE-* items.
disable-model-invocation: true
---

# Backend Code Review (DeepGaze)

Structured review workflow for `app/backend/`. Output goes to `_local_docs/backlog.md`.

Also read `.cursor/skills/deepgaze-conventions/SKILL.md` and `.cursor/rules/backend.mdc` — they are the authoritative coding standards; this skill adds **how to review** and **how to write backlog items**.

---

## When to Apply

- User asks to review `app/backend/`, backend code, or「再次進行 code review」
- User wants findings written to `_local_docs/backlog.md`
- Repeat review after user says they fixed a round — **re-read code**, do not assume prior backlog is still valid

Scope: **`app/backend/` only**. Do not mix frontend (`FE-*`) items unless the user explicitly asks for full-stack review.

---

## Review Workflow

1. **Read current backlog** — `_local_docs/backlog.md` (note existing `BE-*` IDs and priorities).
2. **Read all backend modules** — at minimum:
   - `main.py`, `core/` (`config.py`, `lifespan.py`, `logging_config.py`)
   - `api/routes/` (`health.py`, `images.py`, `inference.py`), `api/deps.py`
   - `schemas/` (`requests.py`, `responses.py`)
   - `services/` (`inference_utils.py`, `image_service.py`, `model_cache.py`, `upload_cleanup.py`)
   - `websocket/` (`manager.py`, `log_stream.py`)
   - `tests/` (understand what is already covered)
3. **Cross-check against standards** — upstream boundary, layered architecture, settings usage, logging, async, errors, upload safety (see checklist below).
4. **Compare with prior backlog** — mark fixed items ✅ in **Resolved** section; only list **new or still-open** items under Priority sections.
5. **Update backlog** — preserve unrelated items (e.g. existing `FE-*`); update `Last updated` date.
6. **Summarize for user** — brief Traditional Chinese summary: what was fixed, what remains, HIGH/MEDIUM/LOW counts.

Do **not** implement fixes unless the user asks. This skill is review + backlog only.

---

## Review Checklist

Use as a mental checklist; only write backlog items for **actionable** findings.

### Architecture & upstream

| Check | Look for |
|-------|----------|
| Upstream boundary | No edits under `deepgaze_pytorch/`; models only via `model_cache.get()` and `inference_utils.run_model()` |
| Layering | Routes = I/O only; business logic in `services/`; no FastAPI imports in services |
| Config | Paths, limits, devices from `settings`; no hardcoded ports/paths |
| `main.py` | Router mount + exception handler only; stays thin |

### Security & input validation

| Check | Look for |
|-------|----------|
| `file_id` | UUID constraint at schema (`FileId` pattern); path resolve stays inside `upload_dir` |
| Upload DoS | Stream-read with byte cap; early reject via `file.size` when available |
| Orphan files | Validate image **before** writing to disk |
| Info leak | Internal paths (`UploadResponse.path`), stack traces in 500 responses |
| Auth (deployment) | Unauthenticated admin endpoints (`/uploads/cleanup`, etc.) if exposed publicly |

### Inference & model cache

| Check | Look for |
|-------|----------|
| Model loading | Never `DeepGaze*(pretrained=True)` in routes; `cached_model` required in `run_model` |
| Blocking work | Inference / model load / cleanup in `asyncio.to_thread()` |
| Concurrency | Semaphore or equivalent cap on parallel inference; batch vs single fairness |
| CUDA | Early reject when `device=cuda` but no GPU; cache eviction calls `empty_cache` |
| Centerbias | Uses `settings.centerbias_path`; template cached, not reloaded every request |

### Async, logging & WebSocket

| Check | Look for |
|-------|----------|
| Event loop | `asyncio.get_running_loop()` in coroutines, not deprecated `get_event_loop()` |
| Logging | `logging.getLogger("dg.<area>")`; no `print()`; no `sys.stdout` hijack |
| WS broadcast | Slow clients must not block others; bounded queues; send timeout; lock/snapshot patterns |
| Lifespan | Background tasks tracked; cancelled + awaited on shutdown (`ensure_future` OK) |
| Log flood | `run_coroutine_threadsafe` without backpressure under heavy logging |

### API & errors

| Check | Look for |
|-------|----------|
| Schemas | Pydantic v2; explicit `response_model`; shared bases for duplicate request types |
| Errors | `HTTPException` + global handler → `{"error": "..."}`; route `responses=` documents error codes |
| 422 | FastAPI validation uses `{detail: [...]}` — document if intentional (see `docs/api.md`) |
| Dead code | Unused imports, bypass-cache branches, settings fields nothing reads |

### Performance & correctness

| Check | Look for |
|-------|----------|
| Upload | Duplicate `Image.open` on same bytes |
| Cleanup | O(n²) re-list/re-stat loops |
| Visualization | Overlay output dimensions match returned `width`/`height` |
| DeepGaze III | Fixation history handles short scanpaths (NaN padding, no index errors) |

### Tests

| Check | Look for |
|-------|----------|
| Coverage gaps | New guards (semaphore, WS manager, UUID validation) have tests |
| GPU-free | Service tests mock or skip torch weights |
| Fixtures | `conftest.py` `upload_dir` monkeypatch for isolated paths |

Quick grep helpers:

```bash
rg "print\(" app/backend/
rg "get_event_loop\(" app/backend/
rg "sys\.stdout" app/backend/
rg "DeepGaze.*pretrained=True" app/backend/
rg "JSONResponse.*error" app/backend/api/
```

---

## Priority Guidelines

| Priority | When to use | Examples |
|----------|-------------|----------|
| **HIGH** | Security hole, data loss, crash under normal use, concurrency corruption | stdout race, glob injection, upload memory DoS |
| **MEDIUM** | Reliability, operability, production deployment risk | batch monopolizes semaphore, no auth on cleanup, WS head-of-line |
| **LOW** | Style, minor perf, dead code, optional hardening | duplicate decode, unused response field, hardcoded WS limits |

Keep **HIGH empty** when nothing is blocking — do not inflate severity.

---

## Backlog Format

File: `_local_docs/backlog.md`

### Document header

```markdown
# Feature Backlog and Improvements

Last updated: YYYY-MM-DD

**Status markers**: ⬜ Todo · ✅ Done

---

## Priority HIGH

---

## Priority MEDIUM

---

## Priority LOW

---
```

### Item template (required fields)

Each finding **must** include all four fields. Use Traditional Chinese for Problem / Implement direction (user preference).

```markdown
### ⬜ BE-XX: 簡短標題（一句話）
- **Problem**: 現象、根因、影響（具體到行為或風險，避免只列檔名）
- **Target files**: `app/backend/...`（可列多個，含 tests/docs 若需同步）
- **Implement direction**: 建議修法（方向即可，不必寫完整 diff）
- **Priority**: HIGH | MEDIUM | LOW
```

### ID naming

- Backend items: `BE-1`, `BE-2`, … — **reuse existing IDs** for the same issue; assign next free number for new issues.
- Frontend items: `FE-*` — only when user requests frontend review.
- Technical debt: `TD-*` — cross-cutting infra (e.g. lifespan task scheduling).

### Repeat reviews

- **Fixed** → move to bottom **Resolved** section with ✅ and one-line note.
- **Still open** → keep under Priority section with ⬜.
- **Do not delete** unrelated open items (e.g. user's `FE-*` entries).
- Avoid duplicate entries for the same root cause (merge into one BE item).

Example Resolved entry:

```markdown
### ✅ BE-16: broadcast head-of-line blocking
改為 per-client bounded queue + writer task + send timeout。
```

---

## Response to User

After updating backlog, reply in **Traditional Chinese** with:

1. One paragraph: overall state (e.g.「HIGH 為空，後端品質良好」)
2. What was fixed since last round (if repeat review)
3. New open items by priority (title only, or brief list)
4. Optional: offer to implement top item — do not push aggressively

---

## Anti-Patterns (do not do)

- Modify `deepgaze_pytorch/` or upstream files during review
- Report issues already fixed in code without re-reading files
- List nitpicks with no actionable impact (prefer omitting over noise)
- Put frontend findings under `BE-*` when scope is backend-only
- Create git commits unless user explicitly asks

---

## Reference

| Resource | Purpose |
|----------|---------|
| `.cursor/rules/backend.mdc` | Coding standards (always applied) |
| `.cursor/rules/upstream.mdc` | Model package boundaries |
| `.cursor/skills/deepgaze-conventions/SKILL.md` | Quick convention index |
| `AGENTS.md` | Agent layer map |
| `docs/api.md` | API error format, endpoint contracts |
| `app/backend/tests/` | Existing test coverage |

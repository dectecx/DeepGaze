---
name: frontend-code-review
description: >-
  Conduct structured code reviews of app/frontend/ for the DeepGaze Vue 3 app:
  checklist against project conventions, finding prioritization, and writing
  FE-* items to _local_docs/backlog.md. Use when the user asks for a frontend
  code review, re-review after fixes, or to audit app/frontend before shipping.
disable-model-invocation: true
---

# DeepGaze Frontend Code Review

Read-only review unless the user explicitly asks to implement fixes.

**Authoritative rules**: `.cursor/rules/frontend.mdc`, `.cursor/skills/deepgaze-conventions/SKILL.md`

**Output destination**: `_local_docs/backlog.md` (frontend items only; do not remove unrelated BE-* entries unless asked)

---

## When to Run

- User asks to review `@app/frontend/` or "frontend code review"
- User says they finished a fix round and wants a **re-review**
- Before a frontend-heavy PR or release sanity check

---

## Review Workflow

1. **Read current backlog** — `_local_docs/backlog.md` (note open FE-* items)
2. **Scan all frontend source** — at minimum:
   - `app/frontend/src/App.vue`
   - `app/frontend/src/api/deepgaze.ts`
   - `app/frontend/src/composables/*.ts`
   - `app/frontend/src/components/*.vue`
   - `app/frontend/src/style.css`
   - `app/frontend/vite.config.ts`, `main.ts`
3. **Verify prior FE-* fixes** — grep/read changed areas; mark ✅ Done only when code actually matches
4. **Apply checklist below** — record new findings only if concrete and actionable
5. **Update backlog** — append/update FE-* entries; preserve existing BE-* sections
6. **Summarize for user** — in Traditional Chinese: what was fixed, what remains, honesty about "no critical issues" vs "polish only"

Do **not** mark backlog items Done if removed from backlog but code unchanged (common mistake on FE-13).

---

## Architecture & Layering

| Area | Expectation | Red flags |
|------|-------------|-----------|
| HTTP | All calls via `src/api/deepgaze.ts` | `axios` imported in `.vue` / composables |
| Errors | `catch (e: unknown)` + `getErrorMessage(e)` | `catch (e: any)`, ad-hoc `e.response?.data` parsing |
| Types | API types in `deepgaze.ts`; shared UI types exported or in `src/types/` | Duplicated request interfaces; `any` |
| State | Business logic in composables; `App.vue` orchestrates | Heavy logic duplicated across components |
| Components | `<script setup lang="ts">`, props down / emit up | Options API; direct DOM except refs |

---

## Domain-Specific Hotspots (DeepGaze)

These areas repeatedly surfaced bugs in past reviews:

### `App.vue` orchestration

- **Upload**: client-side limits mirror backend; `triggerFilePicker` + a11y on upload zone
- **Inference flow**: `loading`/`uploading` guards; batch vs single paths
- **`viewingModel` vs `config.model`**: canvas fixation overlay/edit must use the **result's model** when viewing history/saliency tabs; follow **live `config.model`** when composing on Original tab (FE-13/FE-14 class bugs)
- **History**: `InferHistoryItem` includes `fixations`; `HISTORY_MAX` cap; base64 memory tradeoff
- **Theme / fitView**: localStorage persistence; no hardcoded theme colors in scoped CSS

### `ImageCanvas.vue`

- Fixation coords in **native** space (`nativeWidth`/`nativeHeight`); clamp drag to native bounds
- `imgCache` LRU + `onUnmounted` clear
- `fitView`: CSS fit vs `computeScale()` — buffer should match displayed pixels (blur risk)
- Read-only fixations when `saliencySrc` set

### `useLogSocket.ts`

- `MAX_LOGS` cap with shift
- WS URL dynamic (`wss`/`ws` + `location.host`)
- Exponential backoff reconnect; cleanup on unmount

### `LogViewer.vue` / `useResizablePanel.ts`

- Panel resize/collapse cleanup (document listeners, `onUnmounted`)
- Keyboard a11y on toggle/resize if interactive
- Log colors via CSS vars (`--log-info` etc.), not hardcoded rgba only in component

### Theming (`style.css`)

- Semantic tokens for scrims: `--scrim`, `--scrim-strong`, `--scrim-soft`, `--scrim-error` (dark + light blocks)
- Avoid `rgba(7,7,13,...)` / `rgba(0,0,0,0.4)` in components when a scrim token exists

---

## Checklist (run mentally or as grep)

```
[ ] axios only in deepgaze.ts
[ ] no `any` in catch / DOM APIs (local interfaces OK)
[ ] getErrorMessage used for user-facing errors
[ ] WS URL not hardcoded to localhost
[ ] logs/images/history bounded; caches cleared on unmount
[ ] upload zone: role/tabindex/keyboard if div-as-button
[ ] light theme: scrims, log colors, overlays not dark-only
[ ] dead files (e.g. HelloWorld.vue) not imported
[ ] composables: onUnmounted cleanup for timers/listeners/WS
[ ] InferParams / shared types not duplicated unnecessarily
```

Optional grep helpers:

```bash
rg "axios|catch \(e: any\)|as any" app/frontend/src
rg "rgba\(7,7,13|rgba\(0,0,0" app/frontend/src
rg "localhost:8000|localhost:5173" app/frontend/src
rg "HelloWorld" app/frontend
```

---

## Finding Severity

| Priority | When to use | Examples |
|----------|-------------|----------|
| **HIGH** | Data loss, security, crash, unbounded memory in normal use | Infinite log/cache growth; broken inference for all users |
| **MEDIUM** | Functional bug in common path; spec violation; invalid CSS that breaks UI | `viewingModel` wrong on re-edit; model card active bg not applying |
| **LOW** | Polish, a11y gaps, dead code, minor blur, DRY | HelloWorld.vue; log panel keyboard; fit canvas blur |

Do **not** inflate priority. Skip nitpicks with no user impact unless user wants exhaustive list.

---

## Backlog Entry Format

Add under `_local_docs/backlog.md` in the correct priority section. Use next free **FE-** number (scan existing FE-* and ✅ entries).

**Status markers** (file header): `⬜ Todo · ✅ Done`

### Template — open item

```markdown
### ⬜ FE-NN: Short title (one line)
- **Problem**: What is wrong, who is affected, and how to reproduce if non-obvious.
- **Target files**: `app/frontend/src/...` (list all touched files)
- **Implement direction**: Concrete fix approach; mention preferred pattern from frontend.mdc if relevant.
- **Priority**: HIGH | MEDIUM | LOW
```

### Template — verified fixed

```markdown
### ✅ FE-NN: Short title（已修）
- **Problem**: ~~strikethrough or brief past tense~~
- **Target files**: `app/frontend/src/...`
- **Implement direction**: What was done (1–2 sentences).
- **Priority**: LOW · **Status**: ✅ Done
```

**Rules**

- One finding = one FE-* block (do not bundle unrelated issues)
- **Target files**: paths from repo root, backtick-quoted
- **Implement direction**: actionable, not vague ("improve code quality")
- Re-review: update existing FE-* to ✅ or remove only after code verification
- Do not delete BE-* items when adding FE-* items
- Update `Last updated:` date at top of backlog

---

## User-Facing Summary Format

Respond in **Traditional Chinese**. Structure:

1. **本輪已驗證修復** — table or bullets with item IDs
2. **仍待處理** — from backlog with one-line rationale
3. **新發現** — if any (with IDs written to backlog)
4. **整體評估** — honest: not "zero issues" unless true; distinguish functional bugs vs polish

Avoid claiming "完全沒有問題" unless HIGH/MEDIUM are empty and LOW are acceptable tradeoffs.

---

## Re-Review Discipline

When user says "改完一輪，請再次 review":

1. Diff mentally against **previous** FE-* list
2. Confirm each claimed fix in source (not just empty backlog)
3. Watch for **regressions** and **new features** (e.g. log dock, fitView) — new code gets same checklist
4. New subtle bugs often appear at boundaries (e.g. FE-13 fixed → FE-14 edge case on Original tab)

---

## Out of Scope (unless user asks)

- Modifying `deepgaze_pytorch/` or backend (note separately as BE-* if spotted)
- Writing implementation code (review + backlog only)
- Frontend unit/E2E test gaps (mention as LOW only if user cares about test coverage)

---

## Reference: Past FE Themes (for continuity)

| ID range | Theme |
|----------|--------|
| FE-1–2 | Memory bounds (imgCache, logs) |
| FE-3–5 | CSS/theme (model card, scrims, light mode) |
| FE-4 | Types (`unknown`, `getErrorMessage`, View Transition interface) |
| FE-6–8 | ImageCanvas coords, a11y upload, `genId()` fallback |
| FE-9–12 | WS backoff, InferParams DRY, locale, history fixations |
| FE-13–14 | `viewingModel` / history overlay vs re-edit |
| FE-15–17 | fit canvas resolution, log a11y, dead HelloWorld.vue |

Use this table to avoid re-reporting fixed items and to pick the next FE-NN id.

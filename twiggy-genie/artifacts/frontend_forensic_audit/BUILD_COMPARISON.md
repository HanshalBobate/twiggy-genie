# Build & Runtime Validation Comparison

Both directories were copied (source & config only, excluding `node_modules` and `.next`) into separate isolated scratch folders:
- `scratch/orig_build` (copy of `frontend/`)
- `scratch/pol_build` (copy of `frontend_polished/`)

**Neither `frontend/` nor `frontend_polished/` was modified in any way.**

| Step | Command | Original (`frontend/`) | Polished (`frontend_polished/`) |
| :--- | :--- | :--- | :--- |
| Dependency install | `npm ci --prefer-offline --no-audit --no-fund` | **PASS** (`exit 0`, `31.8s`, `367` pkgs) | **PASS** (`exit 0`, `29.1s`, `367` pkgs) |
| TypeScript check | `npm run typecheck` (`tsc --noEmit`) | **PASS** (`exit 0`, `3.8s`, `0` errors) | **PASS** (`exit 0`, `3.8s`, `0` errors) |
| Production build | `npm run build` (`next build` / Turbopack) | **PASS** (`exit 0`, `8.8s`, compile `2.3s`, TS `3.3s`, static gen `462ms`) | **PASS** (`exit 0`, `9.0s`, compile `2.2s`, TS `3.5s`, static gen `485ms`) |
| Lint | `npm run lint` (`next lint`) | **FAIL** (`exit 1`, `0.7s` — **pre-existing**) | **FAIL** (`exit 1`, `0.7s` — **same pre-existing**) |
| Browser smoke test | Playwright Chrome (`81` checks + interactions) | Phase 14 verified `29/29` (7 widths) | **PASS** (`81/81`, `0` overflows, `0` page errors, 1 minor Escape-key UX nit, 1 admin input-sizing visual bug) |

## Route Manifest Comparison (Exact Match — 14 entries incl. `/_not-found`)
Both builds emit the exact same routes:
- Static (`○`): `/`, `/_not-found`, `/admin/observability`, `/admin/operations`, `/chat`, `/login`, `/orders`, `/profile`, `/signup`
- Dynamic (`ƒ`): `/api/auth/login`, `/api/auth/logout`, `/api/auth/signup`, `/api/proxy/[...path]`, `/orders/[id]`

## Root Cause of `npm run lint` Failure (Both Directories)
- Next.js `16.5.3` removed the `next lint` CLI subcommand.
- Running `next lint` prints:
  `Invalid project directory provided, no such directory: ...\lint`
- Neither directory has an `eslint.config.*` file.
- **Attribution**: **Pre-existing** in `frontend/` — **not** caused by Claude's changes.
- **Warnings**: `npm warn deprecated eslint@9.39.5` appears in both.

## Live Backend Runtime Integration Status
- **API / SSE contract preservation**: Verified statically (byte-identical BFF routes, byte-identical `src/lib/types.ts`, identical `25` `fetch()` endpoints and `8` SSE event names).
- **Live end-to-end auth + Groq chat + order placement against FastAPI**: **UNVERIFIED** for `frontend_polished/` (mocked Playwright route interception was used to avoid touching the live SQLite database or exhausting Groq quota; recommend running one temp-DB E2E smoke pass after merge).

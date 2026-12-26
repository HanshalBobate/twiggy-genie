# Repository Release Checklist (`REPOSITORY_RELEASE_CHECKLIST.md`)

> **No push, no visibility change, no deletion performed automatically.** Execute these steps manually once ready.

## Audited Repository State (Verified Live)
- **Repository**: `HanshalBobate/twiggy-genie`
- **Creation timestamp**: `2026-12-26T18:45:01Z`
- **Current visibility**: **`PRIVATE`** *(competition requires `PUBLIC`!)*
- **Current branch**: `main` (HEAD at `3fa2da3` — Phases 1–11 only)
- **Uncommitted entries**: `73` (Phases 12–16, official 40-intent evaluator, live-LLM evaluator, submission package, architecture SVG, UI polish)
- **Verified exclusions (`.gitignore`)**: `.env`, `**/.env.local`, `twiggy_genie.db`, `*.db-wal`, `*.db-shm`, `backups/*.db`, `backend/.venv/`, `frontend/node_modules/`, `frontend/.next/`
- **Dataset included**: `twiggy-genie/dataset/raw/extracted/twiggy_genie_v1/` (`restaurants.json/csv`, `dishes.json/csv`, `intents.json`, `README.md`)
- **Secret scan**: `0` real secret patterns in git-tracked non-test files.

## 1. Exact Inspection Commands
```powershell
git status -s
git ls-files | Select-String -Pattern "\.env$|\.db$|backups/"
git grep -nE "gsk_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}" -- . ':!*.md' ':!*test*'
```
*(Expected: zero `.env`, zero `.db`, zero backups, zero secret hits.)*

## 2. Exact Staging & Commit Commands
```powershell
git add twiggy-genie/backend twiggy-genie/frontend twiggy-genie/docs twiggy-genie/examples twiggy-genie/submission
git add twiggy-genie/*.md twiggy-genie/*.json twiggy-genie/*.csv
git diff --cached --stat
git commit -m "feat: complete Phases 12-16 hardening, official evals, MCP client, and submission package"
```
*(Optionally review `twiggy-genie/artifacts/phase14/` before staging — screenshots under `artifacts/phase14/browser/` are safe and useful for README/review.)*

## 3. Exact Push & Visibility Commands (User-Executed)
```powershell
git push origin main
gh repo edit HanshalBobate/twiggy-genie --visibility public --accept-visibility-change-consequences
```

## 4. Post-Release Verification Commands
```powershell
gh repo view HanshalBobate/twiggy-genie --json visibility,isPrivate,createdAt,pushedAt,defaultBranchRef
```
Confirm:
- `visibility` is **`PUBLIC`** (`isPrivate: false`).
- `pushedAt` matches your latest commit timestamp.
- Open the public GitHub URL in an incognito browser window and verify `README.md`, `docs/architecture/system_architecture.svg`, `submission/`, and `dataset/` render cleanly with **no `.env` or `.db` files**.

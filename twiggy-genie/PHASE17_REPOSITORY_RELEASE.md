# Phase 17 — Public Repository Release (`PHASE17_REPOSITORY_RELEASE.md`)

> **No push, no visibility change, no deletion performed.** Execute manually after reviewing.

## Verified Current State
- **Repository**: `HanshalBobate/twiggy-genie`
- **Creation timestamp**: `2026-12-26T18:45:01Z`
- **Visibility**: **`PRIVATE`** *(competition requires `PUBLIC`)*
- **Branch**: `main` (HEAD `3fa2da3` — Phases 1–11)
- **Exclusions verified**: `.env`, `*.db`, `*.db-wal`, `*.db-shm`, `backups/*.db`, `backend/.venv/`, `frontend/node_modules/`, `frontend/.next/`
- **Dataset verified included**: `twiggy-genie/dataset/raw/extracted/twiggy_genie_v1/` (`restaurants.json/csv`, `dishes.json/csv`, `intents.json`, `README.md`)

## Exact Safe Release Commands (NO `git add .`)

### 1. Review status & verify zero secrets/DBs
```powershell
git status -s
git ls-files | Select-String -Pattern "\.env$|\.db$|backups/"
git grep -nE "gsk_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}" -- . ':!*.md' ':!*test*'
```

### 2. Stage intended source, tests, docs, submission, and evaluation reports
```powershell
git add twiggy-genie/backend twiggy-genie/frontend twiggy-genie/docs twiggy-genie/examples twiggy-genie/submission
git add twiggy-genie/artifacts/phase14/browser twiggy-genie/artifacts/phase14/browser_qa_report.json twiggy-genie/artifacts/phase14/perf_results.json twiggy-genie/artifacts/phase17/prod_clock_server.py
git add twiggy-genie/*.md twiggy-genie/*.json twiggy-genie/*.csv
```

### 3. Review staged files BEFORE committing
```powershell
git diff --cached --stat
git diff --cached --name-only | Select-String -Pattern "\.env$|\.db$|backups/"
```
*(Expected: empty output from the `.env/.db/backups` filter!)*

### 4. Commit
```powershell
git commit -m "feat: complete Phases 12-17 hardening, live-LLM & prod MCP evals, submission package"
```

### 5. Push & make PUBLIC (User-Executed)
```powershell
git push origin main
gh repo edit HanshalBobate/twiggy-genie --visibility public --accept-visibility-change-consequences
```

### 6. Verify Public Access
```powershell
gh repo view HanshalBobate/twiggy-genie --json visibility,isPrivate,createdAt,pushedAt,defaultBranchRef
```
Confirm `visibility: "PUBLIC"`, `isPrivate: false`, and inspect the GitHub page in an incognito browser to confirm `README.md`, architecture SVG, `submission/`, and `dataset/` appear cleanly with zero secrets.

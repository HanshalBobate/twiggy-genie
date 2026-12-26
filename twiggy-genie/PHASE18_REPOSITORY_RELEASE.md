# Operation Titanium — Phase 18 Repository Release (`PHASE18_REPOSITORY_RELEASE.md`)

- **Repository**: `HanshalBobate/twiggy-genie`
- **Branch**: `main`
- **Current GitHub visibility**: **`PRIVATE`** *(NOT changed — awaiting your explicit approval)*
- **Push status**: **`NOT PUSHED`** *(local release commit prepared only, awaiting your approval)*

## Included in Release Commit
- `twiggy-genie/backend/` (app, migrations `001`–`006`, scripts, tests, evaluations)
- `twiggy-genie/frontend/` (Next.js 16 app, BFF auth/proxy allowlist, editable profile, admin dashboards)
- `twiggy-genie/docs/` (MCP integration docs + architecture `.mmd` & `.svg`)
- `twiggy-genie/examples/external_mcp_client/` (standalone pure-HTTP client, demo, agent, 26-scenario eval)
- `twiggy-genie/scripts/validate_remote_mcp.py` (independent remote HTTPS validator)
- `twiggy-genie/submission/` (7 concise judge-facing documents)
- `twiggy-genie/artifacts/phase14/browser/` (real Chromium screenshots) + `browser_qa_report.json` + `perf_results.json` + `artifacts/phase17/prod_clock_server.py`
- Root competition reports, evaluation CSV/JSON/MD outputs, `README.md`, `DEMO_SCRIPT.md`, `VIDEO_STORYBOARD.md`

## Excluded (Verified via `.gitignore`)
- `.env`, `**/.env.local` (contains `GROQ_API_KEY`)
- `twiggy_genie.db`, `*.db-wal`, `*.db-shm`
- `backups/*.db`
- `backend/.venv/`, `frontend/node_modules/`, `frontend/.next/`
- Local temporary QA scratch scripts

## Manual Commands Requiring Your Approval
```powershell
# 1. Inspect the local release commit
git show --stat HEAD

# 2. Push to origin
git push origin main

# 3. Make repository PUBLIC (competition requirement)
gh repo edit HanshalBobate/twiggy-genie --visibility public --accept-visibility-change-consequences

# 4. Verify public visibility
gh repo view HanshalBobate/twiggy-genie --json visibility,isPrivate,createdAt,pushedAt,defaultBranchRef
```

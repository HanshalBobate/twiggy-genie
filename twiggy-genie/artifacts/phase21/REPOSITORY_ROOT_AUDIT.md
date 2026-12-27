# Phase 21 Repository Root Audit (`REPOSITORY_ROOT_AUDIT.md`)

## Exact Command Outputs (Before Changes)

### `git rev-parse --show-toplevel`
```text
C:/Users/bobat/OneDrive/Desktop/Hackathon/India AI Open
```

### `git status --short` (before Phase 21 edits)
- `13` modified files under `twiggy-genie/frontend/` (merged polished UI + 5 forensic fixes).
- Untracked local folders/archives (untouched, do NOT stage accidentally):
  - `twiggy-genie/artifacts/frontend_forensic_audit/`
  - `twiggy-genie/artifacts/phase14/run_browser_qa.py`
  - `twiggy-genie/artifacts/phase14/run_perf_benchmark.py`
  - `twiggy-genie/frontend.rar`
  - `twiggy-genie/frontend_polished.zip`
  - `twiggy-genie/frontend_polished/`
  - `twiggy-genie/test_ui/`

### `git ls-tree -r --name-only HEAD`
- **Total tracked files**: `227`
- **Root-level tracked files**: **ONLY `.gitignore`**
- **Tracked `README.md` / `ARCHITECTURE.md` locations**:
  - `twiggy-genie/ARCHITECTURE.md`
  - `twiggy-genie/README.md`
  - `twiggy-genie/backend/evaluation/README.md`
  - `twiggy-genie/dataset/raw/extracted/twiggy_genie_v1/README.md`
  - `twiggy-genie/examples/external_mcp_client/README.md`
- **`twiggy_genie.db` tracked?**: **No** (verified empty output from `git ls-files "*twiggy_genie.db*"`).

## Finding & Resolution
- **Finding**: `README.md` and `ARCHITECTURE.md` were **nested** under `twiggy-genie/`, not at the GitHub repository root — meaning a judge or automated check opening `https://github.com/HanshalBobate/twiggy-genie` would see no root README!
- **Resolution (non-destructive, zero history rewrite)**: Created concise, high-signal root-level `README.md` and `ARCHITECTURE.md` at `C:/Users/bobat/OneDrive/Desktop/Hackathon/India AI Open/` summarizing the platform, architecture, eval token endpoint, setup, latest eval table, and linking directly to the authoritative documents under `twiggy-genie/`.
- **Release hygiene note**: When staging the final commit, **exclude** `frontend.rar`, `frontend_polished.zip`, `frontend_polished/`, and `test_ui/` unless intentionally wanted.

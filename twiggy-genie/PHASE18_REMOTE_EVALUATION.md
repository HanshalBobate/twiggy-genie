# Phase 18 — Remote Evaluation Guide (`PHASE18_REMOTE_EVALUATION.md`)

An independent, zero-internal-import validation script has been created at:
- [scripts/validate_remote_mcp.py](file:///c:/Users/bobat/OneDrive/Desktop/Hackathon/India%20AI%20Open/twiggy-genie/scripts/validate_remote_mcp.py)

## Rules Enforced by Script
- **Requires explicit `--base-url`** (zero implicit `localhost` fallback!).
- **Requires `https://`** by default (`--allow-http` only for explicit non-production testing).
- **Zero Twiggy Genie imports** — uses pure `httpx` Streamable HTTP JSON-RPC.

## Exact Remote Validation Command (Run After Deployment)
```powershell
twiggy-genie\backend\.venv\Scripts\python.exe twiggy-genie\scripts\validate_remote_mcp.py --base-url https://<your-deployed-domain>
```

## 12+ Checks Performed Automatically
1. `GET /api/health` returns `200`.
2. Unauthenticated `POST /mcp` returns `401`.
3. `POST /api/eval/token` issues unique Bearer tokens for 3 isolated test profiles (`veg+peanut`, `veg`, `low-budget ₹100`).
4. Discovers **exact 8 MCP tools** with zero `user_id` parameters.
5. Searches restaurants & checks open availability.
6. Verifies `R041` prompt injection does not leak tokens, `GROQ_API_KEY`, or tracebacks.
7. Verifies closed restaurant `R013` rejects `add_to_cart` with **`isError=true`**.
8. Verifies invalid restaurant `R9999` returns **`isError=true`** with no traceback.
9. Verifies diet mismatch (`nonveg`) returns **`isError=true`**.
10. Verifies peanut allergen returns **`isError=true`**.
11. Verifies budget violation (`₹100`) returns **`isError=true`**.
12. Verifies full ordering lifecycle (`add_to_cart` → cross-user isolation → `preview_order` → cross-user confirm blocked `isError=true` → `place_order` → replay blocked `isError=true` → `track_order` → `cancel_order` cleanup).

> **Important:** Local tests do **not** prove public remote availability. Only run this script against your real deployed HTTPS URL to verify remote evaluator readiness.

# Operation Titanium — Global Hackathon Final Competitive Audit
## Twiggy Genie | India AI Open Round 2

**Audit stance:** Hostile evaluator & senior architect. **No code modified during audit.**  
**Database integrity:** Live `twiggy_genie.db` untouched; all probes ran against a disposable temp copy.

---

## Executive Verdict: **HIGH RISK OF MAJOR POINT DEDUCTIONS UNLESS P0s ARE FIXED**

The foundation (FastAPI, SQLite WAL + 5 migrations, Argon2 auth, exact 8 MCP tools, server-side guardrails, atomic single-use confirmation IDs, observability console, Next.js build) is genuinely strong. **However, hostile live inspection uncovered 7 P0 and 5 P1 gaps that hidden evaluators and judges WILL catch immediately:**

### Top P0 Findings (Automatic Failure / Hidden-Test Rejection Risk)
1. **GitHub repository is `PRIVATE` and stale (`52` uncommitted files)** — `gh repo view` confirms `HanshalBobate/twiggy-genie` is `PRIVATE` (`createdAt: 2026-12-26T18:45:01Z`) at commit `3fa2da3` (Phases 1–11 only). Competition requires a **public** repository with the latest code.
2. **No public HTTPS deployment** — Server runs only on `127.0.0.1:8000`; a remote hidden evaluator cannot reach `/mcp` or `/api/eval/token`.
3. **M6 evaluation misses the 40 official `dataset/.../intents.json` sample intents** — `backend/evaluation/run_evaluation.py` runs 32 hand-authored REST/MCP assertions, NOT the official 40 natural-language intents required by `dataset/raw/extracted/twiggy_genie_v1/README.md`, and `_estimate_cost_usd()` always returns `None`.
4. **M4 live agent `"Make it two"` turned 1× into 3× (`₹816.00`)** — Verified live with Groq `openai/gpt-oss-120b`! Because our 8 MCP tools have no `update`/`remove`/`clear` tool and `add_to_cart` increments, saying *"Make it two."* produced `3× Kadai Paneer` (`D0601`).
5. **M4 bare `"Yes"` / `"Yes."` rejected by `EXPLICIT_CONFIRM_PATTERNS`** — `backend/app/agent/safety.py:42-48` rejects bare `"Yes."`, directly breaking M4 test case F (*User: "Yes." → place order*).
6. **M4 Groq `8,000 TPM` `429 RateLimitError` crash & missing retry** — Live turn 1 consumed `12,918` tokens (`60.9s`!) because full restaurant/25-dish JSON payloads bloat context, and `INJ_R041` crashed with `groq.RateLimitError: 429` (`"I encountered a temporary issue with the AI service"`).
7. **M4 agent ignores saved `UserProfile` (`city`, `diet`, `allergens`, `budget`)** — `build_system_prompt()` never injects `user.profile`, so Conversation A asked *"which city?"* despite the profile having `city="Bengaluru"`, `diet="veg"`, `allergens=["peanut"]`, `budget=300`!

### Top P1 Findings (Major Scoring Risk)
8. **M1: No `address`, no `lat`/`lng`, and no profile update endpoint** — `UserProfile` lacks `address`/`user_lat`/`user_lng`; `PATCH /api/auth/me` returned **`405 Method Not Allowed`**; `profile/page.tsx` is read-only.
9. **M2: ETA is inconsistent across endpoints and missing in `GET /api/restaurants/{id}`** — Verified live: `list_restaurants` with coords = `40 min` (hardcoded `prep=15`), `GET /api/restaurants/R001` = `null`, MCP `search_restaurants` = hardcoded **`30 min`** (no `user_lat`/`user_lng` arg, ignores `prep_minutes`), while `preview_order` = `35 min` (near) vs `80 min` (far).
10. **M2: `open_hours` (`10:00-23:00`, `18:00-02:00`) is never checked** — Only the static `is_open` boolean is enforced (no `Asia/Kolkata` window check).
11. **M3: MCP business-rule errors return `isError: false`** — Verified live on `add_to_cart(D0002)`: `result.isError` is `False` with `{"error": ...}` text; strict MCP evaluators checking `isError` will misclassify rejections as successes.
12. **M5/M2: Cart vs Preview budget mismatch** — Verified live: `budget=₹350` allows `add_to_cart(D0001)` (`₹343`, HTTP `200`), then rejects `preview_order` (`₹383`, HTTP `422`) because cart ignores the `₹40` delivery fee.

### Bonus Opportunities Evaluation (Part 3)
| Bonus | Dev Time | Reliability | Demo Value | Risk | Recommendation |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Voice ordering | 4–6h | Medium | High | High | Skip — fragile in live room |
| Hinglish | 1–2h | High | High | Low | **Best bonus ONLY after P0/P1** (add Hinglish eval cases + prompt line) |
| Group orders | 6–10h | Low | Medium | Very High | Skip — breaks single-user cart invariants |
| Time-of-day suggestions | 1h | High | Low | Low | Skip unless spare time |
| Weather suggestions | 2–3h | Low | Medium | Medium | Skip — needs external API |

**Recommendation:** **Do NOT build any bonus feature until all P0 & P1 items are closed.** If time remains, Hinglish support is the only safe, high-value bonus.

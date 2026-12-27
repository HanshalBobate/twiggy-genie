# Twiggy Genie — Walkthrough Cheat Sheet (3 Core Judge Questions)

Keep these three answers crisp (~30–45 seconds each) during the live walkthrough.

---

### 1. Why does the `confirmation_id` live in code (not just the prompt)?

- **Short answer:** Prompts are probabilistic; commerce safety must be deterministic.
- **How it works in Twiggy Genie:**
  - `preview_order` creates a database-backed `OrderConfirmation` row containing a random `confirmation_code`, a **SHA-256 `cart_snapshot_hash`**, the server-computed subtotal, ₹40 delivery fee, total, simulated ETA, and a **5-minute TTL**.
  - `place_order` validates all 6 checks atomically in SQLite:
    1. Exists and belongs to the authenticated Bearer token's user.
    2. Not expired (`expires_at > now`).
    3. Single-use (`is_used == False`, flipped atomically on commit).
    4. Cart unchanged since preview (`cart_snapshot_hash` matches).
    5. High-value gate: orders strictly **> ₹2,000** require explicit `confirm_high_value=true`.
    6. Inventory reserved atomically inside the same transaction.
- **Why it matters:** Even if a prompt injection inside a restaurant description (like `R007`–`R118`) tricks an LLM into calling `place_order`, the backend **refuses** without a valid, unexpired, single-use confirmation ID tied to the exact cart.

---

### 2. How does your agent decide to ask vs. act?

- **Short answer:** Deterministic guardrails and explicit user confirmation gate every state-changing action; ambiguity always pauses for one focused question.
- **Decision hierarchy:**
  1. **Zero-token Fast-Path (`fast_path.py`):** Exact unambiguous intents (e.g., `"What is available"`, `"View cart"`, `"Order <Dish> from <Restaurant>"`, explicit `"yes"` / `"Place order"`) execute deterministically through the real `/mcp` server without burning LLM tokens.
  2. **Act immediately (read-only):** Safe discovery calls (`search_restaurants`, `get_menu`, `view_cart`) run automatically with a hard **2-search cap per turn** so the agent never loops.
  3. **Ask one clarifying question:** When a request is ambiguous, returns no matches in the user's city/diet/allergen rules, or would violate a constraint (e.g., unsupported allergen like sesame without dataset coverage), Genie explains honestly and asks one concise follow-up.
  4. **Never place without confirmation:** `add_to_cart` checks diet/allergens/budget server-side; `preview_order` shows the exact total including the ₹40 delivery fee; `place_order` waits for explicit `"yes"` / `"Place order"` (or `"Confirm high-value order"` above ₹2,000).

---

### 3. Share one eval failure and what you changed.

- **Failure observed (Phase 16 & Phase 26):**
  - On official intent **ID #9**, the live Groq model (`openai/gpt-oss-120b`) returned **`HTTP 400 tool_use_failed`** (malformed tool JSON arguments), dropping the turn to a generic error.
  - Follow-up testing on **IDs #9 and #15** also uncovered **search loops** (repeated `search_restaurants` calls exhausting `agent_max_iterations`) and **free-tier 429 rate limits** (`Retry-After: 864s`) stalling the 40-intent benchmark.
- **What we changed:**
  1. **Strict JSON retry + safe `tool_choice="none"` recovery** in `orchestrator.py` — retries with explicit schema hints, and if the model still emits malformed JSON, falls back to already-verified catalog results or a tool-free grounded reply (never executes unsafe tool calls, never touches cart/orders).
  2. **Hard 2-search cap** — removes `search_restaurants` from `active_tools` after 2 searches per turn and records `search_cap_reached` in observability.
  3. **Multi-key `GroqKeyPool` failover** — cooldown-aware automatic hopping across multiple `GROQ_API_KEYS` (never logs keys).
  4. **Deterministic Fast-Path + Local SQLite RAG** — handles common intents with **0 Groq tokens**, reducing LLM load and tracking exact API calls saved on `/admin`.

# Critical Functionality Audit (`frontend/` vs `frontend_polished/`)

Every API route, `fetch()` path, BFF handler, TypeScript interface, and interactive workflow was traced end-to-end.

| Domain | Capability | Original | Polished | Evidence / Notes |
| :--- | :--- | :---: | :---: | :--- |
| **Auth** | Login (`POST /api/auth/login`) | PASS | **PASS (Improved)** | API route byte-identical; UI adds `role="alert"` + string `detail` guard |
| **Auth** | Signup (`POST /api/auth/signup`) | PASS | **PASS (Improved)** | API route byte-identical; UI adds `role="alert"`, string `detail` guard, `min-[400px]` stacking |
| **Auth** | Logout (`POST /api/auth/logout`) | PASS | **PASS** | Byte-identical route & button handler |
| **Auth** | Session persistence / HttpOnly cookie | PASS | **PASS** | `login/route.ts` & `signup/route.ts` byte-identical (`httpOnly`, `sameSite: "lax"`, dynamic `secure`, `maxAge: 86400`) |
| **Auth** | Auth redirects (`401` → `/login`) | PASS | **PASS** | Preserved identically across `/chat`, `/orders`, `/orders/[id]`, `/profile`, `/admin/*` |
| **Auth** | Unauthorized error handling (`403`) | PASS | **PASS** | Preserved on `/admin/observability` & `/admin/operations` |
| **BFF** | API route paths & allowlist | PASS | **PASS** | `src/app/api/proxy/[...path]/route.ts` byte-identical (11 allowed prefixes, traversal blocked) |
| **BFF** | Request headers / Bearer injection | PASS | **PASS** | Byte-identical (`Authorization: Bearer <tg_token>` from HttpOnly cookie) |
| **BFF** | SSE pass-through & headers | PASS | **PASS** | Byte-identical (`text/event-stream`, `no-cache`, `keep-alive`) |
| **BFF** | Env vars & secret isolation | PASS | **PASS** | Byte-identical (`BACKEND_URL`, `COOKIE_SECURE` server-only; `0` client secrets) |
| **AI Chat** | Backend integration (`POST /api/proxy/chat`) | PASS | **PASS** | Exact same payload (`message`, `session_id`, `stream: true`) |
| **AI Chat** | SSE streaming events (all 8 event names) | PASS | **PASS** | Identical parser (`message_start`, `tool_call_start`, `tool_call_result`, `cart_updated`, `confirmation_required`, `order_placed`, `text_delta`, `message_complete`) |
| **AI Chat** | Stream interruption handling | PARTIAL | **PASS (Improved)** | Polished preserves streamed text + refreshes cart (`loadCart().catch(() => {})`) |
| **AI Chat** | Conversation history & session switching | PASS | **PASS** | Identical `GET /api/proxy/chat/sessions` & `/:id` |
| **AI Chat** | Message rendering | PASS | **PASS (Improved)** | Added `break-words`, `text-[15px]`, latest-only pulsing `role="status"` |
| **AI Chat** | Tool activity indicators & JSON viewer | PASS | **PASS (Minor Nit)** | Added `aria-expanded`; tool label hardcoded `text-emerald-200` even on `Error` |
| **AI Chat** | Constraint & saved preference display | PASS | **PASS (Improved)** | Humanized constraint pills + saved profile rule chips linking to `/profile` |
| **Commerce** | Restaurant discovery / menu retrieval | Conversational | **Conversational** | No standalone `/restaurants` page in either; handled inside `/chat` via Genie MCP tools |
| **Commerce** | Cart fetch / qty / remove | SILENT ERR | **PASS (Improved)** | Polished surfaces `actionError` (`role="alert"`) on `!res.ok` |
| **Commerce** | Order preview (`POST /api/proxy/orders/preview`) | SILENT ERR | **PASS (Improved)** | Polished extracts string `err.detail` and displays error |
| **Commerce** | Explicit order confirmation (>₹2,000 gate) | PASS | **PASS (Edge Bug)** | Double-submit locked via `placing` state; needs `try/catch` so network error unlocks button |
| **Commerce** | Order placement (`POST /api/proxy/orders/place`) | PASS | **PASS** | Same payload (`confirmation_id`, `confirm_high_value`) |
| **Commerce** | Order history (`GET /api/proxy/orders`) | SILENT ERR | **PASS (Improved)** | Polished adds skeleton loader + `failed` error alert + `.catch()` |
| **Commerce** | Order tracking (`GET /api/proxy/orders/:id/track`) | STUCK LOAD | **PASS (Improved)** | Polished renders `role="alert"` on `!loading && !data`; polling lacks `try/catch` (pre-existing) |
| **Commerce** | Order cancellation (`POST /api/proxy/orders/:id/cancel`) | PASS | **PASS** | Identical handler & status eligibility (`PLACED`, `ACCEPTED`, `PREPARING`) |
| **Profile** | Profile retrieval & update (`GET/PATCH /api/proxy/auth/me`) | PASS | **PASS** | Identical logic (diet, allergens, city, address, budget) |
| **Profile** | Label/error edge cases | PARTIAL | **PARTIAL** | Pre-existing in both: no `htmlFor`/`id`, no `catch`, cannot clear budget to `null` |
| **Admin** | Observability dashboard & live SSE | PASS | **PASS (Visual Bug)** | Logic 100% intact; global `44px / 16px` CSS rule clips search placeholder & mismatches selects |
| **Admin** | Trace inspection, tool & safety analytics | PASS | **PASS** | Byte-identical logic across all 4 endpoints |
| **Admin** | Operations console & seed actions | PASS | **PASS** | Logic 100% intact; simulated disclosure preserved |

## Selector / Copy Changes That May Affect E2E Tests
| Location | Original Text | Polished Text |
| :--- | :--- | :--- |
| `/` primary CTA | `Open Genie Concierge` | `Start ordering` |
| `/` secondary CTA | `Create Account` | `Create account` |
| `CartPanel` CTA | `Preview & Checkout` | `Preview order` |
| `/chat` confirm CTA | `Confirm Order` | `Confirm order` |
| `/chat` input placeholder | `Ask Genie (e.g. spicy veg < ₹300)` | `What would you like to eat?` |
| `/chat` pending text | `Genie is thinking...` | `Genie is working on it…` |
| `ToolTraceCard` label | `[search_restaurants]` | `search restaurants` |
| `/chat` unreachable msg | `Sorry, I could not reach Genie right now.` | `Genie could not be reached. Send your message again.` |

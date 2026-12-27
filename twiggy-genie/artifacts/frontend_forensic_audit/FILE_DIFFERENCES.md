# Detailed File-by-File Differences (`frontend/` vs `frontend_polished/`)

All `13` modified files were read in full and diffed line-by-line. Zero files were added, missing, or renamed.

---

### 1. `src/app/globals.css` (`+25 / -16`)
- **Theme token overhaul**: Replaced `:root` custom properties (`#0b0c10` charcoal, `#13151b` surface, `#f97316` orange) with Tailwind v4 `@theme` tokens shifting the palette to deep plum (`--color-night: #170f1f`, `--color-surface: #22172c`, `--color-raised: #2f213b`), amber/gold (`--color-orange-200..600`: `#ffe3a8` → `#f09e0a`), and plum-tinted neutrals (`--color-zinc-100..600`: `#f6f0f8` → `#6d5a79`).
- **Scroll & typography**: Changed `overflow-x: hidden` → `overflow-x: clip`; wired `--font-body` (`Figtree`) and `--font-display` (`Bricolage Grotesque`) with `-0.015em` heading tracking.
- **Accessibility / ergonomics**: Added `:focus-visible` amber ring (`2px solid var(--color-orange-400)`), `cursor: pointer` / `cursor: not-allowed` rules for buttons.
- **REGRESSION / SIDE EFFECT (MEDIUM)**: Added global unlayered rule:
  ```css
  input, select, textarea { font-size: 16px !important; min-height: 44px; }
  input[type="checkbox"], input[type="radio"] { min-height: 0; }
  ```
  - **Good**: Prevents iOS Safari auto-zoom on form input focus and improves mobile form touch targets.
  - **Issue**: Overrides Tailwind `text-xs`, `text-sm`, and `py-1.5` on **compact desktop admin inputs** in `/admin/observability` (`Search trace/session` at `w-40` clips to `"Search trace/se"` and `<select>` height jumps to `44px` next to a `28px` `Refresh` button).
- **Pre-existing/minor**: `--color-zinc-600: #6d5a79` has `2.76:1` contrast on `#22172c`, but is only used on two decorative empty-state icons (`Package`, `ShoppingBag`).
- **Removed/broken logic**: None.

### 2. `src/app/layout.tsx` (`+5 / -4`)
- Replaced `Inter` with `Bricolage_Grotesque` (`--font-display`) and `Figtree` (`--font-body`) via `next/font/google`.
- Attached font CSS variables to `<html>`; changed `min-h-screen bg-[#0b0c10]` → `min-h-dvh bg-night`.
- **Metadata**: Unchanged (`"Twiggy Genie — Your food. Your rules. Your Genie."`).
- **Risk**: Requires Google Fonts access at build time (same requirement as original `Inter`). Confirmed both fonts actually loaded in Chromium (`Figtree`, `"Bricolage Grotesque"`).

### 3. `src/app/page.tsx` (`+59 / -58`)
- **Visual redesign**: Editorial asymmetric two-column hero (`grid lg:grid-cols-[1.15fr_1fr]`) with example request/guardrail flow `<figure>`, clean border-top 3-column feature row, subtle `<footer>`.
- **Mobile header**: Replaced two inline header buttons with a pure-HTML `<details className="sm:hidden group">` hamburger menu (`Menu`/`X` icons).
  - **Minor UX gap**: Pressing `Escape` does **not** close `<details[open]>` (confirmed by Playwright: `landing_mobile_menu_closes_on_escape: false`). Second click closes it cleanly.
- **Copy changes**:
  - Brand mark: Removed orange `Sparkles` icon on `/` (text-only `"Twiggy Genie"`).
  - Removed `"Personal Food Concierge"` pill badge.
  - Primary CTA text: `"Open Genie Concierge"` → `"Start ordering"`; secondary `"Create Account"` → `"Create account"`.
  - Feature cards & **honest simulated demo disclosure**: Preserved verbatim.
- **Hygiene nit**: Three empty `className=""` attributes at lines `61`, `68`, `75`.
- **Removed/broken logic**: None; links (`/login`, `/signup`, `/chat`) unchanged.

### 4. `src/app/chat/page.tsx` (`+64 / -32`)
- **New state & safety improvements**:
  - Added `placing` state (`line 49`) to prevent double-clicking `"Confirm order"` while `POST /api/proxy/orders/place` is in flight; keeps `placing=true` on `res.ok` during `router.push`, resets `placing=false` on `!res.ok`.
  - **EDGE-CASE BUG (LOW/MEDIUM)**: `handleConfirmOrder()` (`lines 253–282`) does **not** wrap `fetch("/api/proxy/orders/place", ...)` in `try/catch`. If a network exception occurs, `placing` stays stuck `true` forever and the confirm button stays permanently disabled (`"Placing order…"`). *(Original also lacked `try/catch`, but had no disabled lock.)*
  - **Improved error handling**:
    - `handleUpdateQty` & `handleRemoveItem` now clear `actionError` on `res.ok` and show `"Could not update your cart. Try again."` on failure (previously failed silently!).
    - `handlePreviewOrder` now extracts string `err.detail` and displays error instead of silently failing.
    - When `actionError && !preview`, renders `<p role="alert">` so cart/preview errors are always visible (line `575`).
    - SSE `catch` block now calls `await loadCart().catch(() => {})` and preserves any already-streamed `m.content` instead of overwriting it!
- **UI & UX improvements**:
  - Empty state now renders **saved profile rules pills** (`user.profile.diet`, `no <allergen>`, `budget ₹<X>`) linking directly to `/profile`.
  - Wait: `user.profile.allergens.map(...)` assumes `allergens` is always an array (typed as `string[]` in `types.ts`; `(user.profile.allergens || []).map` would be defensively safer).
  - Suggested prompts converted from 2×2 boxes to sleek hairline-divided rows.
  - Active constraint pills humanized (`max_budget_paise: 30000` → `max budget: ₹300`).
  - Pending assistant bubble only pulses on the **latest** message during streaming (`m === messages[messages.length - 1]`), with `role="status"`; prior empty messages show `"No reply received."`.
  - Added `pb-[max(0.75rem,env(safe-area-inset-bottom))]` on sticky chat form and `aria-label="Message Genie"` on input.
  - Placeholder changed `"Ask Genie (e.g. spicy veg < ₹300)"` → `"What would you like to eat?"`.
  - Changed `h-screen` → `h-dvh`, `bg-[#0b0c10]` → `bg-night`, `bg-[#13151b]` → `bg-surface`, CTA `text-white` → `text-night`, user bubbles `rounded-br-sm bg-orange-500 text-night font-medium`, assistant bubbles `rounded-bl-sm bg-surface`.
  - Added `break-words` and `text-[15px]` on message bubbles.
- **API / SSE contract changes**: **None** — exact same SSE events, headers, endpoints, and high-value confirmation logic (`total_paise > 200000`).
- **Pre-existing gaps unchanged**: `mobileCartOpen` overlay still has no backdrop-click handler; `actionError` is not cleared when sending a new chat message.

### 5. `src/components/CartPanel.tsx` (`+9 / -9`)
- Token replacements (`bg-surface`, `bg-night`, `text-night` on CTA).
- Increased touch padding: Remove button `p-1` → `p-2.5` (`~36px`), `-/+` quantity buttons `p-0.5` → `p-2` (`30×30px` measured — improved, though still below `44px`).
- Button label changed `"Preview & Checkout"` → `"Preview order"` (more accurate; note for any exact-text E2E selector).
- **Removed/broken logic**: None.

### 6. `src/components/ToolTraceCard.tsx` (`+4 / -3`)
- Token replacement (`bg-night`).
- Added `aria-expanded={expanded}` on toggle button (great a11y improvement!).
- Replaced `[search_restaurants]` (`font-mono uppercase text-orange-300`) with `search restaurants` (`font-medium capitalize text-emerald-200`).
- **Minor semantic nit**: `text-emerald-200` is hardcoded even when `trace.status === "Error"` (green-tinted tool label next to red `XCircle`) or `"Running"`.
- **Removed/broken logic**: None.

### 7. `src/app/login/page.tsx` (`+7 / -7`)
- Token replacements (`min-h-dvh`, `bg-night`, `bg-surface`, `text-night`).
- Added `role="alert"` on error banner.
- Hardened error display: `typeof data.detail === "string" ? data.detail : "Invalid email or password"` (prevents React crash if FastAPI returns validation array!).
- **Removed/broken logic**: None.

### 8. `src/app/signup/page.tsx` (`+14 / -14`)
- Token replacements (`min-h-dvh`, `bg-night`, `bg-surface`, `text-night`).
- Added `role="alert"` on error banner; hardened `typeof data.detail === "string"` guard.
- Responsive improvement: `grid-cols-2` → `grid-cols-1 min-[400px]:grid-cols-2` on Diet/City and Allergens/Budget rows so `320px–399px` screens stack cleanly without cramped fields.
- **Removed/broken logic**: None.

### 9. `src/app/orders/page.tsx` (`+17 / -7`)
- Token replacements (`min-h-dvh`, `bg-night`, `bg-surface`, `hover:bg-raised`, `text-night`).
- Added `failed` state, `.catch()` on `load()`, and `<p role="alert">` error message (previously failed silently as empty state or stuck loading!).
- Replaced plain `"Loading orders..."` text with 3 animated pulse skeleton cards (`role="status"`).
- **Removed/broken logic**: None.

### 10. `src/app/orders/[id]/page.tsx` (`+8 / -6`)
- Token replacements (`min-h-dvh`, `bg-night`, `bg-surface`).
- Fixed stuck loading bug: previously `loading || !data` showed `"Loading order tracking..."` forever if API returned `404`/`500`; now `!loading && !data` renders `<p role="alert">This order could not be loaded. Refresh to try again.</p>`.
- Preserved simulated lifecycle disclosure verbatim.
- **Pre-existing gap unchanged**: `load()` still lacks `try/catch` for network exceptions during initial load or 10s polling.

### 11. `src/app/profile/page.tsx` (`+11 / -11`)
- Pure token replacements (`min-h-dvh`, `bg-night`, `bg-surface`, `text-night`).
- **Removed/broken logic**: None.
- **Pre-existing gaps unchanged**: No `htmlFor`/`id` label bindings; no `catch` on `handleSave`/`load`; clearing `budget` does not send `budget: null` to clear saved budget.

### 12. `src/app/admin/observability/page.tsx` (`+16 / -16`)
- Pure token replacements (`min-h-dvh`, `bg-night`, `bg-surface`, `text-night`).
- **Visual regression from `globals.css` global input rule**:
  - `Time range` `<select>` (`h=44px, fontSize=16px`) towers over adjacent `Refresh` button (`h=28px`).
  - `Search trace/session` `<input>` (`w-40 = 160px, h=44px, fontSize=16px`) **clips its placeholder to `"Search trace/se"`** at `1280px`.
  - `Filter by status` `<select>` (`h=44px, fontSize=16px`) also mismatched.
- **Removed/broken logic**: None; all 4 overview fetches, trace search/filter, expandable timeline, and live SSE stream are byte-for-byte identical.

### 13. `src/app/admin/operations/page.tsx` (`+7 / -7`)
- Pure token replacements (`min-h-dvh`, `bg-night`, `bg-surface`, `text-night`).
- **Removed/broken logic**: None; inventory/partner seed controls and simulated disclosures preserved verbatim.

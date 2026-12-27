# Actionable Merge Plan (`frontend_polished/` → `frontend/`)

**Do not execute until approved.** Because all `15` config, manifest, type, and BFF/auth files are byte-for-byte identical, this is a **low-risk atomic theme + UX polish merge** with **2 small fixes** recommended before/during merge.

## Atomic Merge Group (Must Merge Together!)
All `13` modified files share the Tailwind v4 `@theme` tokens (`bg-night`, `bg-surface`, `hover:bg-raised`, `text-night`) defined in `src/app/globals.css` and fonts defined in `src/app/layout.tsx`. **Never merge individual page files without `globals.css` and `layout.tsx`**, or classes like `bg-night` / `bg-surface` / `text-night` will fail to render!

---

## File-by-File Classification

| Original Path | Polished Path | Diff Summary | Functionality Impact | Risk | Classification | Required Modification |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| `src/app/globals.css` | Same | Plum/amber `@theme` tokens, `overflow-x: clip`, `:focus-visible`, cursor rules, global `16px / 44px` input rule | High visual upgrade + WCAG AAA CTAs; global input rule distorts admin toolbar | Medium | **MERGE WITH MODIFICATIONS** | Scope `input, select, textarea { font-size: 16px !important; min-height: 44px; }` to `@media (max-width: 639px)` (or exclude compact admin inputs) so desktop `/admin/observability` controls stay aligned |
| `src/app/layout.tsx` | Same | `Bricolage_Grotesque` + `Figtree`, `min-h-dvh`, `bg-night` | Pure typography/viewport upgrade | Low | **SAFE TO MERGE** | None |
| `src/app/page.tsx` | Same | Asymmetric hero + guardrail flow figure + `<details>` mobile menu + footer | Pure visual/UX upgrade; disclosure preserved | Low | **MERGE WITH MODIFICATIONS** | Remove 3 empty `className=""` attributes (`L61, L68, L75`); optionally add `Escape` key handler to close `<details[open]>` (or convert to tiny client nav toggle) and restore `Sparkles` icon if brand consistency desired |
| `src/app/chat/page.tsx` | Same | `placing` double-submit lock, visible cart/preview errors, saved rules chips, SSE partial-text preservation, `h-dvh`, safe-area inset | Meaningful reliability + UX upgrade | Low–Med | **MERGE WITH MODIFICATIONS** | Wrap `fetch("/api/proxy/orders/place", ...)` in `try/catch` inside `handleConfirmOrder()` so network errors reset `setPlacing(false)`; optionally clear `actionError` on new `sendMessage` and guard `(user.profile.allergens || []).map(...)` |
| `src/components/CartPanel.tsx` | Same | Token swap, larger touch targets (`p-2.5`/`p-2`), `"Preview order"` label | Improved usability | Low | **SAFE TO MERGE** | Update any E2E selector asserting `"Preview & Checkout"` |
| `src/components/ToolTraceCard.tsx` | Same | Token swap, `aria-expanded`, human-readable tool name | Better a11y & readability | Low | **MERGE WITH MODIFICATIONS** | Color tool label dynamically by `trace.status` (`Error` → `text-red-300`, `Running` → `text-orange-300`, `Success` → `text-emerald-200`) instead of always `text-emerald-200` |
| `src/app/login/page.tsx` | Same | Token swap, `role="alert"`, string `detail` guard | Safer error handling | Low | **SAFE TO MERGE** | None |
| `src/app/signup/page.tsx` | Same | Token swap, `role="alert"`, string `detail` guard, `min-[400px]:grid-cols-2` | Safer + cleaner `320px` layout | Low | **SAFE TO MERGE** | None |
| `src/app/orders/page.tsx` | Same | Token swap, pulse skeleton, `failed` state + `.catch()` + `role="alert"` | Better error/loading UX | Low | **SAFE TO MERGE** | None |
| `src/app/orders/[id]/page.tsx` | Same | Token swap, fixes stuck loading on `!loading && !data` | Fixes real bug | Low | **SAFE TO MERGE** | Optional follow-up: add `try/catch` around `load()` fetch |
| `src/app/profile/page.tsx` | Same | Pure token swap | Zero behavioral change | Low | **SAFE TO MERGE** | Optional follow-up: add `htmlFor`/`id` and clear-budget support |
| `src/app/admin/observability/page.tsx` | Same | Pure token swap | Logic intact; clips search placeholder under global `16px` rule | Low–Med | **MERGE WITH MODIFICATIONS** | Widen search `<input>` from `w-40` to `w-52 sm:w-56` and match `Refresh` button height to adjacent `<select>` (`min-h-[34px]`/`h-9`) |
| `src/app/admin/operations/page.tsx` | Same | Pure token swap | Zero behavioral change | Low | **SAFE TO MERGE** | None |
| All 15 other files (`package.json`, `package-lock.json`, `tsconfig.json`, `next.config.ts`, `postcss.config.mjs`, `Dockerfile`, `.env.local.example`, `AGENTS.md`, `next-env.d.ts`, `tsconfig.tsbuildinfo`, `src/lib/types.ts`, all 4 `src/app/api/**` routes) | Same | Byte-for-byte **IDENTICAL** | N/A | None | **MUST PRESERVE ORIGINAL** | No change needed (identical SHA-256) |

---

## Safest Integration Strategy (When Approved)
1. Copy the `13` modified files into `frontend/` **as one atomic batch**.
2. Apply the **4 tiny targeted fixes** (~15 lines total):
   - Scope `globals.css` `16px / 44px` rule to mobile (`@media (max-width: 639px)`) so desktop admin controls stay crisp.
   - Add `try/catch` in `chat/page.tsx` `handleConfirmOrder()` so `placing` cannot get stuck on network failure (plus optional `allergens || []` guard).
   - Widen `admin/observability/page.tsx` trace search input (`w-40` → `w-52`) and align `Refresh` button height.
   - Color `ToolTraceCard.tsx` label by `trace.status` and remove 3 empty `className=""` in `app/page.tsx` (plus optional `Escape` handler for landing `<details>` menu).
3. Update any E2E selectors for renamed CTAs (`"Start ordering"`, `"Preview order"`, `"Confirm order"`).
4. Run `npm run typecheck`, `npm run build`, and **one live temp-DB Playwright smoke test** (login → chat SSE → cart → preview → confirm → order tracking) before committing.
5. *(Separate optional ticket)* Fix pre-existing `"lint": "next lint"` script in `package.json` for Next.js 16 (add `eslint.config.*` + `"lint": "eslint ."`).

# Responsive & Visual Audit (`frontend_polished/`)

**Tooling**: Real **Google Chrome** via Playwright (`headless=True`, `channel="chrome"`) against an isolated production build of `frontend_polished/` (`next start -p 3192 -H 127.0.0.1`), using route interception for `/api/proxy/*` so the live SQLite database was never modified.

**Note**: Original `frontend/` was already verified across 7 viewports in Phase 14 (`29/29`, `0` overflows). This audit tests `frontend_polished/` across all **9 requested viewports**: `320`, `375`, `390`, `430`, `768`, `1024`, `1280`, `1440`, `1920`.

## 1. Overflow & Runtime Matrix

| Route | `320` | `375` | `390` | `430` | `768` | `1024` | `1280` | `1440` | `1920` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `/` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/login` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/signup` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/chat` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/orders` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/orders/42` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/profile` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/admin/observability` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |
| `/admin/operations` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` | `0px` |

- **Total checks**: **`81 / 81`** (`9 routes × 9 viewports`)
- **Horizontal overflows**: **`0`**
- **Uncaught page errors**: **`0`**
- **Loaded fonts verified**: `body = Figtree`, `h1 = "Bricolage Grotesque"`, `bodyBg = rgb(23, 15, 31)` (`#170f1f`)

## 2. Mobile Interaction Tests (`375×812`)

| Check | Result | Notes |
| :--- | :---: | :--- |
| Landing `<details>` menu trigger visible | **PASS** | Single-row header (`65px` at all 9 viewports) |
| Landing mobile menu opens on click | **PASS** | Clean slide-down nav panel |
| Landing mobile menu closes on `Escape` | **FAIL (Minor)** | Native HTML `<details>` lacks Escape key handler |
| Landing mobile menu closes on second click | **PASS** | Clean toggle |
| Chat mobile nav drawer opens & closes | **PASS** | Header `61px` (`320–768px`), hidden `1024px+` |
| Chat mobile cart drawer opens & shows `"Preview order"` | **PASS** | Slide-up `80vh` sheet |
| Chat mobile cart backdrop click to close | **Pre-existing gap** | No `onClick` on backdrop (same in original) |

## 3. WCAG 2.1 Contrast Verification (Exact Computed Ratios)

| Pair | Ratio | WCAG Grade |
| :--- | :---: | :---: |
| **ORIGINAL** CTA `#ffffff` on `#f97316` | **2.80:1** | **FAIL** |
| **ORIGINAL** CTA hover `#ffffff` on `#ea580c` | **3.56:1** | AA-Large only |
| **POLISHED** CTA `#170f1f` on `#ffb224` | **10.36:1** | **AAA** |
| **POLISHED** CTA hover `#170f1f` on `#f09e0a` | **8.54:1** | **AAA** |
| **ORIGINAL** `zinc-500` on `#0b0c10` / `#13151b` | `4.04:1` / `3.78:1` | AA-Large only |
| **POLISHED** `zinc-500` on `#170f1f` / `#22172c` | **`5.25:1` / `4.81:1`** | **AA PASS** |
| **POLISHED** `zinc-400` on `#22172c` | `6.78:1` | **AA PASS** |
| **POLISHED** `zinc-100` on `#170f1f` / `#22172c` | `16.66:1` / `15.27:1` | **AAA** |
| **POLISHED** `orange-300` / `orange-400` on `#22172c` | `12.02:1` / `10.28:1` | **AAA** |
| **POLISHED** `emerald-200` on `#22172c` | `13.35:1` | **AAA** |
| **POLISHED** `red-300` on `#22172c` | `9.02:1` | **AAA** |
| **POLISHED** `zinc-600` (`#6d5a79`) on `#22172c` | `2.76:1` | Decorative icons only (`Package`, `ShoppingBag`) |

## 4. Real Visual Issues Confirmed in Rendered Pixels

1. **`/admin/observability` compact controls broken by global `input, select` rule (`MEDIUM`)**:
   - Measured identically at `320px` and `1280px`:
     - `SELECT` (`Time range`): `108×44px`, `fontSize: 16px` — towers over adjacent `Refresh` button (`86×28px`).
     - `INPUT` (`Search trace/session`): `160×44px`, `fontSize: 16px` — **placeholder clips to `"Search trace/se"`**.
     - `SELECT` (`Filter by status`): `98×44px`, `fontSize: 16px`.
2. **`/admin/observability` at `320px` (`LOW`, pre-existing)**:
   - KPI value `"Avg / p95 Latency"` truncates to `"842 ms / 1..."`.
   - `MCP Tool Analytics` table scrolls horizontally inside its `overflow-x-auto` card (no page overflow).
3. **Sub-`44px` interactive controls (`LOW`)**:
   - `CartPanel`: `Decrease quantity` / `Increase quantity` = `30×30px` (improved over original, still under `44px`).
   - `/chat`: saved rule link chips = `30px` tall.
   - `/admin/*`: `Refresh` button = `28px` tall.
   - `/login` & `/signup`: inline `Sign up` / `Log in` text links = `17px` tall (standard inline links).

## 5. Overall Visual Consistency
All `9` routes were consistently migrated to the new plum + amber + `Bricolage Grotesque`/`Figtree` design system (`0` leftover original hexes, `0` un-redesigned pages). Noticeably more polished, readable, and higher-contrast than the original — **except** the admin observability toolbar sizing bug above.

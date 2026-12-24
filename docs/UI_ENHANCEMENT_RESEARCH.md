# UI/UX Enhancement Research — CrowdPulse Dashboard (2025–2026)

> **Scope & Purpose:** Evidence-backed 2025–2026 financial & quantitative SaaS dashboard UI/UX audit and implementation blueprint tailored specifically to `src/sentiment_agent/reporting/report_html.py` (self-contained Jinja2 + vanilla HTML/CSS/JS dashboard, zero heavy frontend frameworks). Includes ready-to-paste integration specs for the upcoming **Entropy/Herding**, **Knowledge Graph (`960×440` SVG)**, and **Bull vs. Bear Debate + Risk Arbiter** modules.

---

## Executive Audit of Current `report_html.py`

A line-by-line review of the current NextAdmin-inspired stylesheet and JS template revealed several high-leverage gaps where modest CSS/HTML/JS upgrades will deliver a dramatic jump in institutional polish, readability, and speed:

| Area | Current State in `report_html.py` | Gap / Opportunity |
| :--- | :--- | :--- |
| **Typography & Digits** | System sans stack (`"Inter"` fallback only); **zero** `font-variant-numeric: tabular-nums` anywhere | Prices, returns, timestamps, and KPI deltas jitter horizontally across rows and lack vertical decimal alignment. |
| **WCAG AA Contrast** | Light `--dim: #9ca3af`, `--bull-text: #059669`, `--bear-text: #dc2626`, `--neu-text: #d97706`; Dark `--dim: #64748b` | 5 token pairs **fail WCAG AA (4.5:1)** for normal/small badge text (exact ratios measured below). |
| **Color-Blind Safety (CVD)** | Semantic badges (`.BULLISH`, `.BEARISH`, `.NEUTRAL`, `.LONG`, `.SHORT`) encode direction by color + text only; no directional shape cues | ~8% of male analysts have red-green CVD; pure green/red pills & sparklines need dual-encoding (`▲`/`▼`/`—` + optional CVD teal/amber-orange mode). |
| **Table Alignment** | All `<th>`/`<td>` left-aligned in Market Overview (`lines 572–580`) and Validation Scorecard (`lines 724–735`) | Violates Stripe/Koyfin numeric alignment standard — makes magnitude scanning slow across 10+ rows. |
| **Command Palette (`⌘K`)** | Decorative `<span class="kbd">⌘ K</span>` (`line 445`) with **no keyboard listener or modal** | Wiring it to a WAI-ARIA combobox palette unlocks instant ticker/page jump + quick actions (`Toggle Dark Mode`, `Switch to HKEX`, `Export CSV`). |
| **Theme Persistence** | `#themeToggle` toggles `body.dark` in memory only (`line 1952`) | Resets to light mode on reload; analysts lose their preferred theme and suffer flash-of-light-theme. |
| **Motion & Reduced Motion** | `@keyframes fadeUp` (`line 335`) runs unconditionally; **no `@media (prefers-reduced-motion: reduce)`** | Fails accessibility guidelines for vestibular-sensitive users; view switches also miss micro-fade consistency (`150ms`). |
| **Empty & Skeleton States** | Plain text fallback strings only (e.g., `"No bars in selected UTC window."`) | No one-click **"Reset Filters"** recovery CTA and no calm CLS-safe skeleton helper for live translation / filter swaps. |

---

## 1. Visual Polish & Typography (Linear · Stripe · Vercel · Ramp · Koyfin)

### 1.1 Font Pairing & OpenType Precision
Leading 2025–2026 financial and developer SaaS interfaces pair a neo-grotesk variable sans with a tight geometric monospace:
- **Primary UI Sans:** Inter Variable (or `system-ui` fallback when offline — keep self-contained without blocking render!) with OpenType refinements:
  - `font-feature-settings: "cv02", "cv03", "cv04", "cv11";` (clean single-story `a`, disambiguated `1`/`l`/`I`).
  - Linear-style **medium-semibold restraint**: reserve `800` only for the hero price (`30px`) and brand mark; use `500–600` for table cells and nav labels so dense grids feel crisp instead of heavy.
  - Display tracking: `-0.025em` to `-0.03em` on headings and hero prices (`font-size >= 20px`); `+0.06em` uppercase on `10–11px` eyebrow section labels.
- **Monospace Companion:** `ui-monospace, "SF Mono", "Geist Mono", "JetBrains Mono", Menlo, monospace` for ticker codes, UTC timestamps, bps fees, `p`-values, and citation IDs.
- **Non-negotiable Rule — `tabular-nums`:** Apply `font-variant-numeric: tabular-nums lining-nums;` globally to numeric containers (`.hero-price`, `.kpi-val`, `.tk-px`, `.watch-right`, `td.num`, `.dd-m strong`, `.date-tag`, `svg text`). This keeps decimals and `%` signs strictly column-aligned.

### 1.2 Spacing & Border-Radius Rhythm (4px Grid)
Replace inconsistent ad-hoc radii (`5px`, `7px`, `8px`, `9px`, `10px`, `11px`, `14px`, `16px`) with a tight 4-tier token scale modeled on Linear & Vercel:

```css
:root {
  --radius-xs: 5px;     /* kbd badges, citation chips, code tags */
  --radius-sm: 8px;     /* buttons, inputs, seg tabs, menu rows */
  --radius-md: 12px;    /* cards, KPI tiles, filter bar, modal */
  --radius-pill: 9999px;/* status pills, source chips */
  --space-unit: 4px;    /* stick to 4/8/12/16/20/24px increments */
}
```

> **Card Radius Note:** Tightening cards from `16px` → `12px` and inner controls from `9px` → `8px` immediately shifts the aesthetic from consumer-admin template to institutional quant terminal (Koyfin / Ramp / Linear feel).

### 1.3 Micro-Elevation Shadows vs. Hairline Borders
Modern 2025–2026 UIs avoid heavy drop shadows in favor of **luminance stepping + crisp 1px hairlines**:
- **Light Mode:** Step from `#f5f6f8` canvas → `#ffffff` cards with a `1px solid rgba(15, 23, 42, 0.08)` hairline + whisper-soft elevation (`0 1px 2px rgba(15, 23, 42, 0.04)`).
- **Dark Mode:** Avoid pitch black `#000000` (causes optical halation). Keep the lifted slate canvas (`#090e1a` → `#131c31` card) and add an **inner top specular hairline** (`inset 0 1px 0 rgba(255, 255, 255, 0.05)`) paired with `1px solid rgba(148, 163, 184, 0.14)` so cards lift cleanly without muddy shadows.
- **Floating Surfaces (Tooltips, `⌘K` Command Palette):** Combine hairline border + diffused shadow (`0 20px 44px -12px rgba(15, 23, 42, 0.28)`) + `backdrop-filter: blur(10px)`.

### 1.4 Light & Dark Token Contrast Audit (Verified WCAG 2.1 Ratios)
Computed directly against the hex tokens currently inside `report_html.py`:

| Token Pair | Current Hex (fg / bg) | Current Ratio | Status | Proposed Token Fix | New Ratio | Status |
| :--- | :--- | :---: | :---: | :--- | :---: | :---: |
| Light `--dim` on card | `#9ca3af` / `#ffffff` | **2.54:1** | ❌ FAIL | `#64748b` | **4.76:1** | ✅ AA |
| Light `--dim` on sidebar | `#9ca3af` / `#f3f4f6` | **2.31:1** | ❌ FAIL | `#64748b` | **4.32:1** *(use `#556070` for AA)* | ✅ AA (lg) / fixable |
| Light `--bull-text` on `--bull-bg` | `#059669` / `#ecfdf5` | **3.58:1** | ❌ FAIL (<18px) | `#047857` | **5.21:1** | ✅ AA |
| Light `--bear-text` on `--bear-bg` | `#dc2626` / `#fef2f2` | **4.41:1** | ❌ FAIL (<18px) | `#b91c1c` | **5.91:1** | ✅ AA |
| Light `--neu-text` on `--neu-bg` | `#d97706` / `#fffbeb` | **3.07:1** | ❌ FAIL (<18px) | `#92400e` | **6.84:1** | ✅ AA |
| Dark `--dim` on card | `#64748b` / `#131c31` | **3.56:1** | ❌ FAIL (<18px) | `#8494ad` | **5.51:1** | ✅ AA |
| Light `--muted` on card | `#6b7280` / `#ffffff` | 4.83:1 | ✅ AA | `#4b5563` *(optional crisp)* | 7.56:1 | ✅ AAA |
| Dark `--muted` on card | `#94a3b8` / `#131c31` | 6.61:1 | ✅ AA | Keep `#94a3b8` | 6.61:1 | ✅ AA |
| Dark `--bull-text` on card | `#34d399` / `#131c31` | 8.82:1 | ✅ AA | Keep `#34d399` | 8.82:1 | ✅ AA |
| Dark `--bear-text` on card | `#f87171` / `#131c31` | 6.13:1 | ✅ AA | Keep `#f87171` | 6.13:1 | ✅ AA |
| Light `--primary` on card | `#5750f1` / `#ffffff` | 5.49:1 | ✅ AA | Keep `#5750f1` | 5.49:1 | ✅ AA |
| Dark `--primary` on card | `#7c75ff` / `#131c31` | 4.72:1 | ✅ AA | Keep `#7c75ff` | 4.72:1 | ✅ AA |

> **Critical Quick Fix:** Five small-text token pairs in `report_html.py` currently miss WCAG AA 4.5:1. Changing those 5 CSS hex lines takes <60 seconds and immediately sharpens legibility across every badge, table header, and sidebar eyebrow label.

---

## 2. Data-Dense Trading UX (Stripe · Koyfin · TradingView · Ramp)

### 2.1 Scannable Table Alignment & Sticky Headers
- **Rule of Alignment:** Left-align text & entity columns (`Symbol`, `Exchange`, `Asset`); center sparklines (`Trend (10D)`) and status pills (`Position`); **right-align every numeric column** (`Price → n+1`, `Mentions`, `Sentiment`, `S1 / R1`, `OOS Bars`, `RMSE`, `MAE`, `MAPE %`, `Naive Acc %`, `ML Acc %`, `Δ vs Naive`, `Spearman IC`). Match `th.num` alignment to `td.num`.
- **Sort Caret Feedback:** Currently `th[data-sort]` (`line 1918`) gives no visual hint of which column is active. Append an inline `↑`/`↓` indicator (`::after` via `aria-sort="descending"` or `.sort-active`).
- **Row Density & Hover Rhythm:** Keep `td` vertical padding compact (`9px–10px`) with a `1px solid var(--border-soft)` bottom rule; avoid vertical gridlines to eliminate chartjunk. Add `outline: 2px solid var(--primary); outline-offset: -2px;` on `:focus-visible` for keyboard navigation.
- **Explicit Negative Sign / Accounting Clarity:** Pair `−` (Unicode minus `\2212`, not hyphen `-`) with explicit `+` on signed metrics (`+0.42`, `−1.18%`, `+3.2% Δ`) so positive/negative polarity never relies on color alone.

### 2.2 Color-Blind-Safe (CVD) Semantic Palette + Dual Encoding
- **Dual-Encoding Mandate:** Always pair color with **symbol + typography** on semantic pills:
  - Bullish / Long / High Conviction: `▲` prefix + green/teal token
  - Bearish / Short / Avoid / Warning: `▼` prefix + red/orange token
  - Neutral / Caution / Hold: `—` prefix + amber/slate token
- **Optional One-Click CVD Mode (`body.cvd`):** Swap red-green to **Blue-Teal vs. Burnt Orange** (universally distinguishable under protanopia & deuteranopia), all verified **WCAG AA ≥ 4.8:1**:
  - Light CVD: Bull `#0f766e` on `#f0fdfa` (**5.25:1**), Bear `#c2410c` on `#fff7ed` (**4.88:1**)
  - Dark CVD: Bull `#2dd4bf` on `#131c31` (**9.11:1**), Bear `#fb923c` on `#131c31` (**7.49:1**)
  - Toggleable directly from the `⌘K` Command Palette (`Toggle Color-Blind Safe Palette`).

### 2.3 Status Pill Hierarchy
Avoid giving every tag the same bright solid pill fill (alarm fatigue). Use a 3-tier hierarchy:
1. **Tier 1 — Action / Conviction Verdict** (`HIGH_CONVICTION`, `AVOID`, `RISK-OFF`, `SHORT`): Tinted surface + `1px` semantic border + `▲`/`▼` icon + `700` weight.
2. **Tier 2 — Directional Metric / State** (`BULLISH`, `BEARISH`, `DISCOUNT`, `PREMIUM`, `EXTREME_BULL_HERD`): Soft tinted pill (`12–15%` alpha bg), no border, `600` weight.
3. **Tier 3 — Neutral Metadata** (`LIHKG`, `Exa News`, `HKEX`, citation chips, `ZH→EN`): Muted `--chip-bg` hairline pill, monochrome text (`var(--text-secondary)`), `500` weight monospace.

### 2.4 Progressive Disclosure (Ramp / TradingView Pattern)
- Keep top-of-page **KPI Row** capped at 4–5 scannable verdict metrics with `vs baseline` sub-labels.
- Push detailed evidence (full post excerpts, citation provenance, raw SMC zone specs, secondary macro notes) into **expandable `<details>` rows, tabbed cards, or hover/click drawers** rather than cluttering overview cards.
- Add concise hover tooltips with **1-line interpretation text** (e.g., Entropy `interpretation` field and Knowledge Graph `top_drivers`) directly on badges rather than crowding card subtitles.

---

## 3. Interactive Power Features (Zero Heavy Frameworks / Vanilla JS)

### 3.1 `⌘K` Command Palette (Wiring the Existing `.kbd` Hint Badge)
`report_html.py` already renders `<span class="kbd">⌘ K</span>` (`line 445`) inside `#searchInput`! Wire it into a crisp **Linear/TradingView-style WAI-ARIA combobox modal**:

- **Keyboard Choreography:**
  - `Cmd/Ctrl + K` opens/toggles the palette (also clicking the `.kbd` chip or focusing via `/` shortcut).
  - `ArrowDown` / `ArrowUp` cycles options while keeping DOM focus pinned on `<input>` using `aria-activedescendant`.
  - `Enter` executes the active command & closes; `Escape` or backdrop click closes and restores focus.
  - Platform-aware badge: detect `navigator.platform` / `userAgentData` to show `Ctrl K` on Windows/Linux and `⌘ K` on macOS.
- **Command Categories:**
  1. **Tickers** (all HKEX & KRX stocks): jumps straight to **Ticker Deep Dive** and sets `state.selectedTicker`.
  2. **Pages**: `Overview`, `Market Overview`, `Buzz vs Sentiment`, `Ticker Deep Dive`, `Model Validation`, `Macro & Events`.
  3. **Quick Actions**: `Toggle Dark Mode`, `Toggle Color-Blind Safe Palette`, `Switch to HKEX`, `Switch to KRX`, `Show All Exchanges`, `Reset All Filters`, `Export CSV`, `Export HTML Snapshot`, `Print / PDF`.
- **Fuzzy / Substring Highlight:** Bold matched tokens with `<mark>` tinted in `var(--primary)` and show category chip + optional shortcut hint on the right.
- **Background Isolation:** Set `document.querySelector('.app').inert = true` while open so `Tab` never escapes behind the modal.

### 3.2 Interactive Knowledge Graph Visualization (`960×440` SVG)
Tailored directly to `@graph-alpha`'s `KnowledgeGraphPayload` (`nodes` with fixed `[40, 920] × [30, 410]` coordinates, `edges` with `relation`, `weight`, `label`, and `TickerContagion`):
- **Why Inline SVG (not Canvas):** With ~17 nodes (10 stocks + 7 hubs) and ~25–35 edges, SVG gives razor-sharp HiDPI rendering, native CSS transitions, direct DOM hover/focus events, and zero library weight.
- **Focus + Context Hover Highlighting:**
  - On node `mouseenter` / `focus` (add `tabindex="0"` for keyboard a11y!): toggle `.kg-focused` on `<svg>`, fading all non-neighbor nodes and unrelated edges to `opacity: 0.14` (`transition: opacity 150ms ease`).
  - Keep hovered node + 1-hop neighbors + connecting edges at `opacity: 1`, increase active edge `stroke-width` by `+1.2px`, and reveal edge labels (`"HBM3E/4 buyer"`, `"30% overhang"`, `"Auto tariffs"`) clearly.
- **Sticky Lock on Click:** Clicking a node **locks** the 1-hop highlight and displays a compact contagion inspector strip (`Direct Shock`, `Propagated Shock`, `Net Contagion`, `Top Drivers` chips + button to `"Open Ticker Deep Dive →"`). Clicking background or pressing `Escape` unlocks.
- **Smooth Edge Geometry & Arrow Markers:**
  - Use subtle quadratic Bézier curves (`Q cx,cy x2,y2`) for parallel/peer edges so opposing links never overlap.
  - Define SVG `<marker id="kg-arrow">` sized cleanly (`6×6`) and tinted per relation (`supply_chain`, `policy`, `tariff_risk`, `board_stake`, `competitor`, `macro_rates`) using `stroke-dasharray` differentiation for CVD safety (solid = supply/board, dashed = tariff/policy, dotted = competitor).
  - Map `edge.weight` (`0.2..1.0`) → `stroke-width` (`1.2px..3.2px`).
  - Add an **invisible larger hit circle** (`r="26" fill="transparent"`) around each node to eliminate hover flicker.
  - Subtle **contagion pulse**: animate `stroke-dashoffset` flow strictly on active high-shock edges (`|score| >= 0.35`), automatically disabled under `prefers-reduced-motion: reduce`.

### 3.3 Bull vs. Bear Debate Split-Card + Conviction Gauge
Tailored directly to `@debate-agent`'s `TickerDebate` schema (`bull_case`, `bear_case`, `arbiter_verdict`, `conviction_score` `0..100`, `preferred_stance`, `rationale`):
- **Top Risk Arbiter Summary Bar:**
  - Left: **SVG Radial Conviction Ring** (`64×64`, `stroke-dasharray` circumference arc mapped to `conviction_score` 0–100, crisp center `tabular-nums` integer + verdict tier label).
  - Center: `arbiter_verdict` badge (`HIGH_CONVICTION` / `MODERATE` / `CAUTION` / `AVOID`) + `preferred_stance` pill (`▲ BULLISH` / `▼ BEARISH` / `— NEUTRAL`) + 1–2 sentence `rationale`.
  - Right: Subtle **horizontal Bull vs. Bear weight balance bar** (sum of `bull_case` vs `bear_case` weights) for instant 1-second tension scanning.
- **Side-by-Side Split Cards (`grid-template-columns: 1fr 1fr`, stacks on `<1160px`):**
  - Left card (**Bull Advocate**): `2px` top emerald/teal accent rule (`border-top: 2px solid var(--bull)`), quiet card surface (avoid heavy glowing shadows or saturated box fills!).
  - Right card (**Bear Advocate**): `2px` top crimson/orange accent rule (`border-top: 2px solid var(--bear)`).
  - Each `DebateArgument` row renders: concise claim text + inline **weight strength pips/mini-bar** (`0..1`) + **monospace citation chip** (`<code>source · UTC</code>` styled as Tier-3 metadata) that links/scrolls or reveals provenance on hover.
- **Empty Safety:** When `bull_case` or `bear_case` is empty, render a calm muted placeholder (`"No strong counter-signals detected in selected UTC window."`) rather than collapsing the grid unevenly.

### 3.4 Entropy & Herding Micro-Indicators
Complementing `@entropy-alpha`'s `EntropyProfile` on Ticker Deep Dive & Watchlist:
- Compact pill strip: `herding_label` badge (`EXTREME_BULL_HERD` triggers a calm `▲⚠ CONTRARIAN` amber/red warning badge), `normalized_entropy` mini-meter (`0.0` unanimous → `1.0` fragmented), `lead_lag_label` chip (`NEWS_LED` / `SOCIAL_LED` / `SYNC` / `QUIET`), `burst_detected` pulse dot, and `interpretation` displayed as hover tooltip or 1-line subtitle.

### 3.5 Motion Budget (`150ms`), Skeletons, Empty States & `prefers-reduced-motion`
- **Unified `150ms` Motion Token:** `--ease-out: cubic-bezier(0.2, 0, 0, 1); --dur-fast: 150ms;` across page views, tab pills, table hover, tooltip fades, and KG dimming (currently inconsistent `.12s`, `.15s`, `.18s`).
- **Reduced Motion Compliance:**
  ```css
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
      scroll-behavior: auto !important;
    }
    .page-view.active { animation: none; opacity: 1; }
    .skeleton { animation: none; }
    .kg-edge-flow { animation: none; stroke-dasharray: none; }
  }
  ```
- **Actionable Empty States:** Whenever filtered `rows.length === 0` (e.g., narrow search + exchange + date slider), display a clean centered empty-state card explaining *which filter matched 0 assets* with a single **`Reset All Filters`** primary button instead of leaving charts blank.
- **Calm Skeleton Helper:** For live translation hydration (`.tr-body` async Google Translate fetch at `line 893`), apply a subtle CSS `.skeleton-line` shimmer (`opacity` pulse only, halted under reduced motion) matching exact line height to avoid layout shift (CLS = 0).

---

## 4. Prioritized Quick High-Impact CSS/HTML/JS Wins for `report_html.py`

Ordered by **impact-per-line-of-code** so they can be dropped straight into `src/sentiment_agent/reporting/report_html.py`:

1. **WCAG AA Token Fix + Tightened Radii + Dark Hairline Specular Lift** *(~18 CSS lines)*
   - Fix the 5 failing contrast tokens (`Light --dim`, `--bull-text`, `--bear-text`, `--neu-text`, `Dark --dim`).
   - Tighten `--radius-card: 12px`, `--radius-ctrl: 8px`, `--radius-xs: 5px`.
   - Add `inset 0 1px 0 rgba(255,255,255,0.05)` micro-elevation highlight on dark-mode cards.
2. **Global `tabular-nums` + Right-Aligned Numeric Columns + Sort Carets** *(~25 CSS lines + small HTML class tweaks)*
   - Add `font-variant-numeric: tabular-nums lining-nums` on prices, KPIs, tables, tooltips, date tags, and SVG numeric `<text>`.
   - Add `.num { text-align: right; }` to numeric `<th>`/`<td>` in Market Overview and OOS Scorecard, plus `↑`/`↓` active sort indicator via `aria-sort`.
3. **Dual-Encoding CVD Glyphs (`▲`/`▼`/`—`) + Toggleable Color-Blind Palette (`body.cvd`)** *(~22 CSS lines)*
   - Add `::before` directional glyphs on `.BULLISH/.LONG`, `.BEARISH/.SHORT`, `.NEUTRAL/.HOLD/.FLAT` pills.
   - Add `body.cvd` teal/burnt-orange semantic overrides verified ≥ 4.8:1 in both Light and Dark mode.
4. **Wire `⌘K` Command Palette Modal (WAI-ARIA Combobox)** *(~110 lines HTML/CSS/JS)*
   - Turn the existing decorative `.kbd` badge (`line 445`) into a keyboard-first launcher (`Cmd/Ctrl + K`, click `.kbd`, `Escape`, `↑`/`↓`, `Enter`, `inert` background lock).
   - Index all tickers, 6+ pages, `Toggle Dark Mode`, `Toggle Color-Blind Palette`, `Switch to HKEX/KRX/All`, `Reset Filters`, `Export CSV/HTML`, `Print/PDF`.
5. **Persist Theme & CVD Preferences in `localStorage` (+ No-Flash Boot)** *(~12 JS lines)*
   - Tiny inline `<script>` inside `<head>` before `<body>` reads `crowdpulse_theme` and `crowdpulse_cvd` so dark mode never flashes white on reload.
6. **Interactive Knowledge Graph SVG Hover/Lock Engine (`960×440`)** *(~95 lines CSS/JS)*
   - Implement `.kg-focused` dimming (`opacity: 0.14`), 1-hop neighbor highlight, dashed relation markers, invisible `r="26"` hit circles, click-to-lock contagion panel, and keyboard `tabindex="0"` focus Parity.
7. **Bull vs. Bear Debate Split-Card + Radial Conviction Ring Component** *(~85 lines CSS/JS)*
   - Clean 2-column split cards with `2px` top semantic accent bar, monospace citation chips, inline weight micro-bars, Bull/Bear balance strip, and SVG circular conviction gauge (`0..100`).
8. **Unified `150ms` Transitions + `prefers-reduced-motion` + Actionable Empty State** *(~35 lines CSS/JS)*
   - Add `@media (prefers-reduced-motion: reduce)` safety override, standardize `--dur-fast: 150ms` easing, add calm zero-CLS translation shimmer, and show a **`Reset All Filters`** empty state whenever `rows.length === 0`.

---

## 5. Minimal Drop-In Reference Snippets

### A. Upgraded Tokens, `tabular-nums`, CVD Dual-Encoding & Reduced Motion
```css
:root {
  --radius-xs: 5px; --radius-sm: 8px; --radius-md: 12px; --radius-pill: 9999px;
  --dur-fast: 150ms; --ease-out: cubic-bezier(0.2, 0, 0, 1);
  --dim: #64748b;             /* was #9ca3af (2.54:1 FAIL) -> 4.76:1 AA */
  --bull-text: #047857;       /* was #059669 (3.58:1 FAIL) -> 5.21:1 AA */
  --bear-text: #b91c1c;       /* was #dc2626 (4.41:1 FAIL) -> 5.91:1 AA */
  --neu-text: #92400e;        /* was #d97706 (3.07:1 FAIL) -> 6.84:1 AA */
  --shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
body.dark {
  --dim: #8494ad;             /* was #64748b (3.56:1 FAIL) -> 5.51:1 AA */
  --border: rgba(148, 163, 184, 0.16);
  --shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05), 0 1px 3px rgba(0, 0, 0, 0.32);
}
body.cvd { --bull: #0d9488; --bull-text: #0f766e; --bull-bg: #f0fdfa; --bear: #ea580c; --bear-text: #c2410c; --bear-bg: #fff7ed; }
body.dark.cvd { --bull-text: #2dd4bf; --bull-bg: rgba(45, 212, 191, 0.14); --bear-text: #fb923c; --bear-bg: rgba(251, 146, 60, 0.14); }

.hero-price, .kpi-val, .tk-px, .watch-right, .dd-m strong, .date-tag, td.num, th.num, svg text {
  font-variant-numeric: tabular-nums lining-nums;
}
th.num, td.num { text-align: right; }
th[aria-sort="descending"]::after { content: " ↓"; color: var(--primary); }
th[aria-sort="ascending"]::after  { content: " ↑"; color: var(--primary); }

.badge.BULLISH::before, .badge.LONG::before { content: "▲ "; font-size: 0.78em; }
.badge.BEARISH::before, .badge.SHORT::before { content: "▼ "; font-size: 0.78em; }
.badge.NEUTRAL::before, .badge.HOLD::before, .badge.FLAT::before { content: "— "; font-size: 0.85em; }

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
```

### B. Knowledge Graph Focus + Context CSS
```css
.kg-svg .kg-node, .kg-svg .kg-edge, .kg-svg .kg-edge-lbl {
  transition: opacity var(--dur-fast) var(--ease-out), stroke-width var(--dur-fast) var(--ease-out);
}
.kg-svg.kg-focused .kg-node:not(.is-active):not(.is-neighbor),
.kg-svg.kg-focused .kg-edge:not(.is-active),
.kg-svg.kg-focused .kg-edge-lbl:not(.is-active) {
  opacity: 0.14;
}
.kg-svg .kg-node:focus-visible { outline: none; }
.kg-svg .kg-node:focus-visible .kg-ring { stroke: var(--primary); stroke-width: 2.5px; }
.kg-svg .kg-edge.is-active { stroke-width: 2.8px; opacity: 1; }
```

### C. Conviction Ring SVG Helper (Vanilla JS)
```js
function convictionRingSvg(score, color) {
  const s = Math.max(0, Math.min(100, Number(score) || 0));
  const r = 24, c = 2 * Math.PI * r, off = c * (1 - s / 100);
  return `<svg width="60" height="60" viewBox="0 0 60 60" aria-label="Conviction ${s.toFixed(0)} of 100">
    <circle cx="30" cy="30" r="${r}" fill="none" stroke="var(--grid-line)" stroke-width="5"/>
    <circle cx="30" cy="30" r="${r}" fill="none" stroke="${color}" stroke-width="5"
      stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}"
      transform="rotate(-90 30 30)"/>
    <text x="30" y="34" text-anchor="middle" font-size="14" font-weight="700" fill="var(--text)">${s.toFixed(0)}</text>
  </svg>`;
}
```

### D. Reference Design Patterns Cited
- **Linear:** Quiet chrome, Inter Variable OpenType features, hairline borders, keyboard-first `⌘K` palette, luminance layering.
- **Stripe:** Tables as primary interfaces, strict numeric right-alignment, crisp negative/positive delta clarity.
- **Vercel:** Geist-style geometric radius hierarchy, single restrained brand accent, reduced-motion discipline.
- **Koyfin & TradingView:** High-density terminal watchlists, CVD-safe directional encoding, inline SVG multi-layer overlays, interactive sticky node focus.
- **Ramp:** Verdict-first top KPI rows, progressive disclosure via expandable detail rows/panels, actionable zero-result states.

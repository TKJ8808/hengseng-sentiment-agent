"""Self-contained 7-section interactive HTML dashboard (zero external CDN required)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from jinja2 import Template

from sentiment_agent.models import ModelMetrics, PriceBar, TickerSummary

_HTML_TEMPLATE = Template(r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>HengSeng &amp; KRX Sentiment Price Prediction Dashboard</title>
<style>
  :root {
    --bg: #070d1a;
    --surface: #0f172a;
    --panel: #131f37;
    --card: #192846;
    --border: #253659;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --dim: #64748b;
    --bull: #10b981;
    --bull-bg: rgba(16,185,129,0.16);
    --bear: #f43f5e;
    --bear-bg: rgba(244,63,94,0.16);
    --neu: #f59e0b;
    --neu-bg: rgba(245,158,11,0.16);
    --accent: #38bdf8;
    --accent2: #818cf8;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.45; font-size: 13.5px;
  }
  .layout { display: grid; grid-template-columns: 270px 1fr; min-height: 100vh; }
  aside.sidebar {
    background: var(--surface); border-right: 1px solid var(--border);
    padding: 18px 16px; position: sticky; top: 0; height: 100vh; overflow-y: auto;
    display: flex; flex-direction: column; gap: 16px;
  }
  .brand h1 { margin: 0; font-size: 17px; letter-spacing: -0.02em; line-height: 1.25; }
  .brand .sub { color: var(--muted); font-size: 11.5px; margin-top: 4px; }
  .mode-pill {
    display: inline-block; margin-top: 8px; padding: 4px 10px; border-radius: 999px;
    font-size: 10.5px; font-weight: 700; letter-spacing: 0.03em;
    background: {{ 'rgba(245,158,11,0.18)' if is_demo else 'rgba(16,185,129,0.18)' }};
    color: {{ '#fbbf24' if is_demo else '#34d399' }};
    border: 1px solid {{ 'rgba(245,158,11,0.4)' if is_demo else 'rgba(16,185,129,0.4)' }};
  }
  .ctrl-group { border-top: 1px solid var(--border); padding-top: 13px; }
  .ctrl-label {
    font-size: 10.5px; font-weight: 700; color: var(--muted);
    text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 8px; display: block;
  }
  .seg { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; }
  button.btn, select {
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    border-radius: 7px; padding: 7px 9px; font-size: 12px; cursor: pointer; width: 100%;
    transition: all .15s ease;
  }
  button.btn:hover { border-color: var(--accent); }
  button.btn.active { background: var(--accent); color: #04101f; border-color: var(--accent); font-weight: 700; }
  .src-pills { display: flex; flex-wrap: wrap; gap: 6px; }
  .pill {
    background: var(--card); color: var(--muted); border: 1px solid var(--border);
    border-radius: 999px; padding: 4px 10px; font-size: 11px; cursor: pointer; user-select: none;
  }
  .pill.active { background: rgba(56,189,248,0.18); color: #bae6fd; border-color: var(--accent); font-weight: 600; }
  .range-box { display: flex; flex-direction: column; gap: 6px; }
  .range-box input[type=range] { width: 100%; accent-color: var(--accent); cursor: pointer; }
  .range-meta { display: flex; justify-content: space-between; font-size: 11px; color: #bae6fd; font-family: ui-monospace, monospace; }
  .sidebar-note {
    margin-top: auto; font-size: 11px; color: var(--dim); border-top: 1px solid var(--border); padding-top: 12px;
  }

  main { padding: 20px 24px 48px; max-width: 1440px; width: 100%; margin: 0 auto; overflow-x: hidden; }
  .top-banner {
    background: rgba(56,189,248,0.08); border: 1px solid rgba(56,189,248,0.28);
    border-radius: 10px; padding: 10px 14px; font-size: 12px; color: #bae6fd; margin-bottom: 16px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
  }
  .kpi-row {
    display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; margin-bottom: 20px;
  }
  .kpi {
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 13px 15px;
  }
  .kpi-lbl { font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
  .kpi-val { font-size: 21px; font-weight: 800; margin-top: 5px; letter-spacing: -0.02em; }
  .kpi-sub { font-size: 11.5px; color: var(--muted); margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

  .sec-head {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px;
    margin: 24px 0 11px;
  }
  .sec-title { font-size: 16px; font-weight: 700; display: flex; align-items: center; gap: 8px; }
  .sec-num {
    display: inline-flex; width: 22px; height: 22px; border-radius: 6px; font-size: 11px; font-weight: 800;
    align-items: center; justify-content: center; background: rgba(56,189,248,0.18); color: var(--accent);
  }
  .panel {
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px;
  }
  .table-wrap { overflow-x: auto; background: var(--panel); border: 1px solid var(--border); border-radius: 12px; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { padding: 10px 11px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }
  th { color: var(--muted); font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.04em; cursor: pointer; user-select: none; }
  th:hover { color: var(--text); }
  tr:last-child td { border-bottom: none; }
  tr.row-click { cursor: pointer; transition: background .12s; }
  tr.row-click:hover { background: rgba(56,189,248,0.08); }
  tr.row-selected { background: rgba(56,189,248,0.13) !important; outline: 1px solid rgba(56,189,248,0.45); }
  .sub-txt { color: var(--muted); font-size: 11px; }

  .badge {
    display: inline-block; padding: 2.5px 8px; border-radius: 6px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.02em;
  }
  .BULLISH, .LONG { background: var(--bull-bg); color: var(--bull); }
  .BEARISH, .SHORT { background: var(--bear-bg); color: var(--bear); }
  .NEUTRAL, .HOLD, .FLAT, .UNKNOWN { background: var(--neu-bg); color: var(--neu); }
  .div-alert { background: rgba(244,63,94,0.18); color: #fda4af; border: 1px solid rgba(244,63,94,0.35); }
  .div-ok { background: rgba(16,185,129,0.15); color: #6ee7b7; border: 1px solid rgba(16,185,129,0.3); }

  .sent-bar-bg { display: inline-block; width: 72px; height: 7px; background: #070d1a; border-radius: 99px; position: relative; vertical-align: middle; margin-right: 7px; overflow: hidden; }
  .sent-bar-mid { position: absolute; left: 50%; top: 0; bottom: 0; width: 1px; background: #475569; }
  .sent-bar-fill { position: absolute; top: 0; bottom: 0; border-radius: 99px; }

  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .grid-3-2 { display: grid; grid-template-columns: 1.45fr 1fr; gap: 14px; }
  .chart-title { font-size: 12px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 10px; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .mini-toggle { display: inline-flex; gap: 4px; }
  .mini-toggle button {
    background: var(--card); color: var(--muted); border: 1px solid var(--border);
    border-radius: 5px; padding: 3px 8px; font-size: 10.5px; cursor: pointer;
  }
  .mini-toggle button.active { background: var(--accent); color: #04101f; border-color: var(--accent); font-weight: 700; }

  .driver-list { display: flex; flex-direction: column; gap: 8px; max-height: 360px; overflow-y: auto; padding-right: 4px; }
  .driver-item {
    background: var(--card); border: 1px solid var(--border); border-left: 3px solid var(--accent);
    border-radius: 8px; padding: 9px 11px; font-size: 12px;
  }
  .driver-item.BULLISH { border-left-color: var(--bull); }
  .driver-item.BEARISH { border-left-color: var(--bear); }
  .driver-item.NEUTRAL { border-left-color: var(--neu); }
  .driver-meta { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px; font-size: 10.5px; color: var(--muted); margin-top: 5px; }
  .driver-item a { color: #e2e8f0; text-decoration: none; font-weight: 600; }
  .driver-item a:hover { color: var(--accent); text-decoration: underline; }

  .dd-header {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start; gap: 12px;
    padding-bottom: 12px; margin-bottom: 14px; border-bottom: 1px solid var(--border);
  }
  .dd-ticker { font-size: 20px; font-weight: 800; }
  .dd-stats { display: flex; flex-wrap: wrap; gap: 10px; }
  .dd-chip { background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 6px 11px; font-size: 12px; }

  #tooltip {
    position: fixed; pointer-events: none; z-index: 9999; display: none;
    background: rgba(11,17,32,0.96); border: 1px solid var(--accent); border-radius: 8px;
    padding: 8px 11px; font-size: 11.5px; color: var(--text); max-width: 280px;
    box-shadow: 0 10px 28px rgba(0,0,0,0.45);
  }
  footer {
    margin-top: 28px; background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 16px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 14px;
  }
  .sync-grid { display: flex; flex-wrap: wrap; gap: 16px; font-size: 11.5px; color: var(--muted); }
  .sync-grid strong { color: var(--text); font-family: ui-monospace, monospace; font-size: 11px; display: block; }
  .export-btns { display: flex; flex-wrap: wrap; gap: 8px; }
  .export-btns button {
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    padding: 8px 13px; border-radius: 8px; font-size: 12px; font-weight: 600; cursor: pointer;
  }
  .export-btns button.primary { background: var(--accent); color: #04101f; border-color: var(--accent); }
  .export-btns button:hover { filter: brightness(1.1); }
  code { background: var(--card); padding: 1px 5px; border-radius: 4px; font-size: 11px; color: #bae6fd; }

  @media (max-width: 1100px) {
    .layout { grid-template-columns: 1fr; }
    aside.sidebar { position: static; height: auto; border-right: none; border-bottom: 1px solid var(--border); }
    .kpi-row { grid-template-columns: repeat(2, 1fr); }
    .grid-2, .grid-3-2 { grid-template-columns: 1fr; }
  }
  @media print {
    aside.sidebar, .export-btns, .mini-toggle, #tooltip { display: none !important; }
    .layout { grid-template-columns: 1fr; }
    body { background: #fff; color: #0f172a; }
    .panel, .kpi, .table-wrap, footer { background: #fff; border-color: #cbd5e1; color: #0f172a; break-inside: avoid; }
    .sub-txt, .kpi-lbl, .chart-title { color: #475569; }
  }
</style>
</head>
<body>
<div id="tooltip"></div>
<div class="layout">
  <!-- 1. GLOBAL FILTERS & CONTROLS SIDEBAR -->
  <aside class="sidebar">
    <div class="brand">
      <h1>HengSeng &amp; KRX<br/>Sentiment Agent</h1>
      <div class="sub">CrowdWisdomTrading Assessment &middot; UTC Aligned</div>
      <span class="mode-pill">{{ 'OFFLINE DEMO (SYNTHETIC)' if is_demo else 'LIVE APIFY + EXA DATA' }}</span>
    </div>

    <div class="ctrl-group">
      <span class="ctrl-label">Exchange Selector</span>
      <div class="seg" id="exSelector">
        <button class="btn active" data-ex="ALL">ALL</button>
        <button class="btn" data-ex="HKEX">HKEX</button>
        <button class="btn" data-ex="KRX">KRX</button>
      </div>
    </div>

    <div class="ctrl-group">
      <label class="ctrl-label" for="tickerSelect">Ticker Selector (Deep Dive)</label>
      <select id="tickerSelect"></select>
    </div>

    <div class="ctrl-group">
      <label class="ctrl-label" for="sortSelect">Sort-By Control</label>
      <select id="sortSelect">
        <option value="social_mentions">Social Mention Volume</option>
        <option value="weighted_sentiment">Weighted Sentiment Score</option>
        <option value="predicted_direction">Predicted Direction (Bull → Bear)</option>
        <option value="predicted_return_pct">n+1 Predicted Return (%)</option>
        <option value="euphoria_panic_index">Euphoria / Panic Index</option>
      </select>
    </div>

    <div class="ctrl-group">
      <span class="ctrl-label">Source Filter</span>
      <div class="src-pills" id="sourcePills"></div>
    </div>

    <div class="ctrl-group">
      <span class="ctrl-label">10-Day UTC Window Slider</span>
      <div class="range-box">
        <input type="range" id="dateStart" min="0" max="0" value="0" />
        <input type="range" id="dateEnd" min="0" max="0" value="0" />
        <div class="range-meta"><span id="dateStartLbl">—</span><span>→</span><span id="dateEndLbl">—</span></div>
      </div>
    </div>

    <div class="sidebar-note">
      <div><strong>Reproducible Actors</strong></div>
      {% for src, actor in actors.items() %}
      <div style="margin-top:4px;">{{ src }}: <code>{{ actor.actor_id }}</code></div>
      {% endfor %}
    </div>
  </aside>

  <main>
    {% if is_demo %}
    <div class="top-banner">
      <span><strong>Demo Mode:</strong> Deterministic synthetic HKEX/KRX data (EN / Traditional Chinese / Korean). All interactive filters, UTC scrubbing, OOS charts, and exports work identically on live data after running <code>sentiment-agent run</code>.</span>
      <span class="sub-txt">Zero external CDN &middot; 100% self-contained</span>
    </div>
    {% endif %}

    <!-- 2. EXECUTIVE KPI ROW -->
    <section class="kpi-row" id="kpiRow"></section>

    <!-- 3. RANKED TICKER SUMMARY TABLE -->
    <div class="sec-head">
      <div class="sec-title"><span class="sec-num">3</span> Ranked Ticker Summary Table</div>
      <div class="sub-txt">Click any row to open Single-Ticker Deep Dive &middot; Click headers to sort</div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>#</th>
            <th data-sort="ticker">Ticker &amp; Asset</th>
            <th>Current → n+1 Price</th>
            <th data-sort="social_mentions">Mentions</th>
            <th data-sort="weighted_sentiment">Weighted Sentiment</th>
            <th data-sort="predicted_direction">Direction</th>
            <th>Support / Resistance</th>
            <th>Suggested Position</th>
          </tr>
        </thead>
        <tbody id="summaryTableBody"></tbody>
      </table>
    </div>

    <!-- 4. CROSS-TICKER VISUAL COMPARISONS -->
    <div class="sec-head">
      <div class="sec-title"><span class="sec-num">4</span> Cross-Ticker Visual Comparisons</div>
      <div class="sub-txt">Spot high-conviction crowd signals in 2 seconds &middot; Hover for details &middot; Click bubble to inspect</div>
    </div>
    <div class="grid-2" style="margin-bottom:14px;">
      <div class="panel">
        <div class="chart-title"><span>Ranked Social Mention Volume</span><span id="volChartScope" class="sub-txt"></span></div>
        <div id="mentionBarChart"></div>
      </div>
      <div class="panel">
        <div class="chart-title"><span>Ranked Weighted Sentiment Score (-1 to +1)</span><span id="sentChartScope" class="sub-txt"></span></div>
        <div id="sentimentBarChart"></div>
      </div>
    </div>
    <div class="panel">
      <div class="chart-title">
        <span>Buzz vs. Sentiment Bubble Chart (Size = Total Engagement &middot; Color = Predicted Direction)</span>
        <span style="display:flex;gap:10px;font-size:10.5px;">
          <span style="color:var(--bull);">&#9679; Bullish</span>
          <span style="color:var(--neu);">&#9679; Neutral</span>
          <span style="color:var(--bear);">&#9679; Bearish</span>
        </span>
      </div>
      <div id="bubbleChart"></div>
    </div>

    <!-- 5. SINGLE-TICKER DEEP DIVE -->
    <div class="sec-head">
      <div class="sec-title"><span class="sec-num">5</span> Single-Ticker Deep Dive</div>
      <div class="sub-txt" id="deepDiveHint">Select any ticker from the sidebar, table, or bubble chart</div>
    </div>
    <div class="panel" id="deepDivePanel">
      <div class="dd-header" id="ddHeader"></div>
      <div class="grid-3-2" style="margin-bottom:14px;">
        <div class="panel" style="background:var(--surface);">
          <div class="chart-title">
            <span>Price vs. Sentiment Overlay (UTC) + S/R + n+1 Forecast</span>
            <div class="mini-toggle" id="priceModeToggle">
              <button class="active" data-mode="line">Line</button>
              <button data-mode="candle">Candles</button>
            </div>
          </div>
          <div id="overlayChart"></div>
        </div>
        <div class="panel" style="background:var(--surface);">
          <div class="chart-title">
            <span>Source Divergence Breakdown</span>
            <span id="divBadge"></span>
          </div>
          <div id="sourceDivergenceChart"></div>
        </div>
      </div>
      <div class="grid-2">
        <div class="panel" style="background:var(--surface);">
          <div class="chart-title"><span>Top 5 Highest-Engagement Social Posts</span><span id="topPostCount" class="sub-txt"></span></div>
          <div class="driver-list" id="topPostsList"></div>
        </div>
        <div class="panel" style="background:var(--surface);">
          <div class="chart-title"><span>Top 5 Most Relevant Exa News Headlines</span><span id="topNewsCount" class="sub-txt"></span></div>
          <div class="driver-list" id="topNewsList"></div>
        </div>
      </div>
    </div>

    <!-- 6. MODEL PERFORMANCE & VALIDATION PANEL -->
    <div class="sec-head">
      <div class="sec-title"><span class="sec-num">6</span> Model Performance &amp; Out-of-Sample Validation</div>
      <div class="sub-txt">{{ horizon_note }}</div>
    </div>
    <div class="grid-2" style="margin-bottom:14px;">
      <div class="panel">
        <div class="chart-title"><span>Baseline Comparison — ML Model vs. Naive (P<sub>n+1</sub> = P<sub>n</sub>)</span></div>
        <div id="baselineChart"></div>
      </div>
      <div class="panel">
        <div class="chart-title">
          <span>Actual vs. Predicted Out-of-Sample Plot (No Look-Ahead)</span>
          <div class="mini-toggle" id="oosModeToggle">
            <button class="active" data-mode="series">Ticker Series</button>
            <button data-mode="scatter">Return Parity</button>
          </div>
        </div>
        <div id="actualVsPredChart"></div>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Ticker</th>
            <th>Exchange</th>
            <th>OOS Bars</th>
            <th>RMSE</th>
            <th>MAE</th>
            <th>MAPE %</th>
            <th>Naive Dir. Acc %</th>
            <th>ML Dir. Acc %</th>
            <th>&Delta; vs Naive</th>
            <th>Spearman IC</th>
          </tr>
        </thead>
        <tbody id="oosScorecardBody"></tbody>
      </table>
    </div>

    <!-- 7. METADATA & EXPORT FOOTER -->
    <footer>
      <div>
        <div style="font-size:11px;font-weight:700;text-transform:uppercase;color:var(--accent);margin-bottom:6px;">Last Sync Timestamps (UTC) &middot; {{ 'DEMO' if is_demo else 'LIVE' }}</div>
        <div class="sync-grid">
          <div>Apify Social<strong>{{ sync_meta.apify_last_post_utc[:19].replace('T', ' ') }}Z</strong></div>
          <div>Exa / Tavily News<strong>{{ sync_meta.news_last_item_utc[:19].replace('T', ' ') }}Z</strong></div>
          <div>Price Bars (OHLCV)<strong>{{ sync_meta.price_last_bar_utc[:19].replace('T', ' ') }}Z</strong></div>
          <div>Dashboard Generated<strong>{{ generated_at }}Z</strong></div>
        </div>
      </div>
      <div class="export-btns">
        <button id="exportCsvBtn" class="primary">&#8595; Download CSV</button>
        <button id="exportHtmlBtn">&#8595; Export HTML</button>
        <button id="printPdfBtn">&#128424; Print / PDF</button>
      </div>
    </footer>
  </main>
</div>

<script>
const SUMMARIES = {{ summaries_json }};
const DETAILS = {{ details_json }};
const GLOBAL_METRICS = {{ metrics_json }};
const SYNC_META = {{ sync_json }};
const ALL_DATES = {{ dates_json }};

const SRC_LABELS = {
  lihkg: "LIHKG",
  aastocks: "AAStocks",
  naver_finance: "Naver Finance",
  daum_finance: "Daum Finance",
  telegram: "Telegram",
  exa_news: "Exa News"
};

const state = {
  exchange: "ALL",
  selectedTicker: SUMMARIES.length ? SUMMARIES[0].ticker : "",
  filterSingleTicker: "ALL",
  sortBy: "social_mentions",
  activeSources: new Set(SYNC_META.available_sources || []),
  dateStartIdx: 0,
  dateEndIdx: Math.max(0, ALL_DATES.length - 1),
  priceMode: "line",
  oosMode: "series",
};

const tt = document.getElementById("tooltip");
function showTip(ev, html) {
  tt.innerHTML = html;
  tt.style.display = "block";
  const x = Math.min(window.innerWidth - 300, ev.clientX + 14);
  const y = Math.min(window.innerHeight - 160, ev.clientY + 14);
  tt.style.left = Math.max(8, x) + "px";
  tt.style.top = Math.max(8, y) + "px";
}
function hideTip() { tt.style.display = "none"; }

function fmtPx(v, cur) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  return cur === "KRW"
    ? "₩" + Math.round(Number(v)).toLocaleString("en-US")
    : "HK$" + Number(v).toFixed(2);
}
function esc(s) {
  return String(s || "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}
function dirColor(d) {
  return d === "BULLISH" ? "#10b981" : (d === "BEARISH" ? "#f43f5e" : "#f59e0b");
}
function dirFromScore(s) {
  return s >= 0.10 ? "BULLISH" : (s <= -0.10 ? "BEARISH" : "NEUTRAL");
}
function dirRank(d) {
  return d === "BULLISH" ? 2 : (d === "NEUTRAL" ? 1 : 0);
}

function getDateBounds() {
  const lo = ALL_DATES[state.dateStartIdx] || "0000-01-01";
  const hi = ALL_DATES[state.dateEndIdx] || "9999-12-31";
  return [lo, hi];
}

// Compute live filtered metrics per ticker honoring Exchange, Source, and Date Range Slider
function computeFilteredRows() {
  const [dLo, dHi] = getDateBounds();
  const socialOn = s => state.activeSources.has(s);
  const newsOn = state.activeSources.has("exa_news");

  return SUMMARIES
    .filter(s => state.exchange === "ALL" || s.exchange === state.exchange)
    .filter(s => state.filterSingleTicker === "ALL" || s.ticker === state.filterSingleTicker)
    .map(s => {
      const det = DETAILS[s.ticker] || { posts: [], news: [], oos_metrics: [] };
      const posts = det.posts.filter(p => p.d >= dLo && p.d <= dHi && socialOn(p.src));
      const news = newsOn ? det.news.filter(n => n.d >= dLo && n.d <= dHi) : [];

      let wSum = 0, sWSum = 0, engTotal = 0;
      const posCnt = { LONG: 0, SHORT: 0, HOLD: 0, FLAT: 0 };
      const bySrc = {};
      posts.forEach(p => {
        const w = Math.max(0.05, p.w || 1);
        wSum += w; sWSum += w * p.s; engTotal += (p.eng || 0);
        if (posCnt[p.pos] !== undefined) posCnt[p.pos]++;
        if (!bySrc[p.src]) bySrc[p.src] = { w: 0, sw: 0, cnt: 0 };
        bySrc[p.src].w += w; bySrc[p.src].sw += w * p.s; bySrc[p.src].cnt++;
      });
      const socialW = wSum > 0 ? sWSum / wSum : 0;
      const newsAvg = news.length ? news.reduce((a, b) => a + b.s, 0) / news.length : 0;
      let combined = socialW;
      if (posts.length && news.length) combined = 0.72 * socialW + 0.28 * newsAvg;
      else if (!posts.length && news.length) combined = newsAvg;

      const srcScores = {};
      Object.entries(bySrc).forEach(([k, v]) => { srcScores[k] = v.sw / Math.max(1e-9, v.w); });
      if (news.length) srcScores["exa_news"] = newsAvg;

      const mlM = (det.oos_metrics || []).find(m => m.model_name.includes("Ensemble")) || { directional_accuracy_pct: 50, n_oos_samples: 0 };
      const navM = (det.oos_metrics || []).find(m => m.model_name.includes("Naive")) || { directional_accuracy_pct: 50 };

      return {
        ...s,
        f_posts: posts,
        f_news: news,
        f_mentions: posts.length,
        f_news_cnt: news.length,
        f_eng: engTotal,
        f_social_w: socialW,
        f_news_s: newsAvg,
        f_combined: combined,
        f_dir: dirFromScore(combined),
        f_src_scores: srcScores,
        f_div: posts.length && news.length ? (socialW - newsAvg) : 0,
        f_ml_acc: mlM.directional_accuracy_pct,
        f_nav_acc: navM.directional_accuracy_pct,
        f_oos_n: mlM.n_oos_samples,
      };
    });
}

function sortRows(rows) {
  const k = state.sortBy;
  return rows.slice().sort((a, b) => {
    if (k === "ticker") return a.ticker.localeCompare(b.ticker);
    if (k === "social_mentions") return b.f_mentions - a.f_mentions || b.f_combined - a.f_combined;
    if (k === "weighted_sentiment") return b.f_combined - a.f_combined;
    if (k === "predicted_direction") return dirRank(b.prediction.predicted_direction) - dirRank(a.prediction.predicted_direction) || b.prediction.predicted_return_pct - a.prediction.predicted_return_pct;
    if (k === "predicted_return_pct") return b.prediction.predicted_return_pct - a.prediction.predicted_return_pct;
    if (k === "euphoria_panic_index") return b.euphoria_panic_index - a.euphoria_panic_index;
    return b.f_mentions - a.f_mentions;
  });
}

function renderSidebarControls() {
  const pillsEl = document.getElementById("sourcePills");
  const allBtn = `<span class="pill ${state.activeSources.size === SYNC_META.available_sources.length ? 'active' : ''}" data-src="__ALL__">All</span>`;
  pillsEl.innerHTML = allBtn + SYNC_META.available_sources.map(src =>
    `<span class="pill ${state.activeSources.has(src) ? 'active' : ''}" data-src="${src}">${SRC_LABELS[src] || src}</span>`
  ).join("");
  pillsEl.querySelectorAll(".pill").forEach(el => {
    el.addEventListener("click", () => {
      const s = el.dataset.src;
      if (s === "__ALL__") {
        state.activeSources = new Set(SYNC_META.available_sources);
      } else {
        if (state.activeSources.has(s) && state.activeSources.size > 1) state.activeSources.delete(s);
        else state.activeSources.add(s);
      }
      renderAll();
    });
  });

  const sel = document.getElementById("tickerSelect");
  const exList = SUMMARIES.filter(s => state.exchange === "ALL" || s.exchange === state.exchange);
  sel.innerHTML = `<option value="ALL">All ${exList.length} Tickers (Overview)</option>` +
    exList.map(s => `<option value="${s.ticker}">${s.ticker} — ${s.asset_name}</option>`).join("");
  if (state.filterSingleTicker !== "ALL" && !exList.some(s => s.ticker === state.filterSingleTicker)) {
    state.filterSingleTicker = "ALL";
  }
  sel.value = state.filterSingleTicker;

  const dStart = document.getElementById("dateStart");
  const dEnd = document.getElementById("dateEnd");
  dStart.max = Math.max(0, ALL_DATES.length - 1);
  dEnd.max = Math.max(0, ALL_DATES.length - 1);
  dStart.value = state.dateStartIdx;
  dEnd.value = state.dateEndIdx;
  document.getElementById("dateStartLbl").textContent = ALL_DATES[state.dateStartIdx] || "—";
  document.getElementById("dateEndLbl").textContent = ALL_DATES[state.dateEndIdx] || "—";
}

function renderKPIs(rows) {
  const totalSocial = rows.reduce((a, r) => a + r.f_mentions, 0);
  const totalNews = rows.reduce((a, r) => a + r.f_news_cnt, 0);
  const totalSpam = rows.reduce((a, r) => a + r.spam_filtered_count, 0);
  const topBuzz = rows.slice().sort((a, b) => b.f_mentions - a.f_mentions)[0];
  const mostBull = rows.slice().sort((a, b) => b.f_combined - a.f_combined)[0];
  const mostBear = rows.slice().sort((a, b) => a.f_combined - b.f_combined)[0];
  const totalOos = rows.reduce((a, r) => a + (r.f_oos_n || 0), 0);
  const avgAcc = totalOos > 0
    ? rows.reduce((a, r) => a + r.f_ml_acc * r.f_oos_n, 0) / totalOos
    : (GLOBAL_METRICS.find(m => m.model_name.includes("Ensemble"))?.directional_accuracy_pct || 50);

  document.getElementById("kpiRow").innerHTML = `
    <div class="kpi">
      <div class="kpi-lbl">Total Data Ingested</div>
      <div class="kpi-val">${(totalSocial + totalNews).toLocaleString()}</div>
      <div class="kpi-sub">${totalSocial.toLocaleString()} social + ${totalNews} news &middot; ${totalSpam} spam dropped</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Top Mentioned Asset</div>
      <div class="kpi-val" style="color:var(--accent);">${topBuzz ? topBuzz.ticker : '—'}</div>
      <div class="kpi-sub">${topBuzz ? `${topBuzz.asset_name} (${topBuzz.f_mentions} posts)` : 'No data'}</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Most Bullish Ticker</div>
      <div class="kpi-val" style="color:var(--bull);">${mostBull ? mostBull.ticker : '—'}</div>
      <div class="kpi-sub">${mostBull ? `${mostBull.f_combined >= 0 ? '+' : ''}${mostBull.f_combined.toFixed(2)} sentiment` : '—'}</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Most Bearish Ticker</div>
      <div class="kpi-val" style="color:var(--bear);">${mostBear ? mostBear.ticker : '—'}</div>
      <div class="kpi-sub">${mostBear ? `${mostBear.f_combined >= 0 ? '+' : ''}${mostBear.f_combined.toFixed(2)} sentiment` : '—'}</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Model Dir. Accuracy (OOS)</div>
      <div class="kpi-val" style="color:${avgAcc >= 50 ? 'var(--bull)' : 'var(--neu)'};">${avgAcc.toFixed(1)}%</div>
      <div class="kpi-sub">Walk-forward CV (${totalOos} OOS bars)</div>
    </div>
  `;
}

function renderSummaryTable(rows) {
  const tbody = document.getElementById("summaryTableBody");
  tbody.innerHTML = rows.map((r, i) => {
    const pctMag = Math.min(50, Math.abs(r.f_combined) * 50);
    const barStyle = r.f_combined >= 0
      ? `left:50%;width:${pctMag}%;background:var(--bull);`
      : `left:${50 - pctMag}%;width:${pctMag}%;background:var(--bear);`;
    const ret = r.prediction.predicted_return_pct;
    const retCol = ret >= 0 ? "var(--bull)" : "var(--bear)";
    const sup = r.sr_levels.support_levels?.[0];
    const res = r.sr_levels.resistance_levels?.[0];
    const selCls = r.ticker === state.selectedTicker ? "row-selected" : "";
    return `<tr class="row-click ${selCls}" data-ticker="${r.ticker}">
      <td>${i + 1}</td>
      <td><strong>${r.ticker}</strong> <span class="sub-txt">${r.exchange}</span><div class="sub-txt">${esc(r.asset_name)} · ${esc(r.local_name)}</div></td>
      <td><strong>${fmtPx(r.current_price, r.currency)}</strong> &rarr; <strong style="color:${retCol}">${fmtPx(r.prediction.predicted_close_n1, r.currency)}</strong>
          <div class="sub-txt" style="color:${retCol}">${ret >= 0 ? '+' : ''}${ret.toFixed(2)}% &middot; 90%: ${fmtPx(r.prediction.lower_90_pct_price, r.currency)}–${fmtPx(r.prediction.upper_90_pct_price, r.currency)}</div></td>
      <td><strong>${r.f_mentions}</strong><div class="sub-txt">${r.f_news_cnt} news &middot; eng ${r.f_eng.toLocaleString()}</div></td>
      <td><span class="sent-bar-bg"><span class="sent-bar-mid"></span><span class="sent-bar-fill" style="${barStyle}"></span></span>
          <strong>${r.f_combined >= 0 ? '+' : ''}${r.f_combined.toFixed(2)}</strong></td>
      <td><span class="badge ${r.f_dir}">${r.f_dir}</span><div class="sub-txt">Pred: ${r.prediction.predicted_direction}</div></td>
      <td><span style="color:var(--bull);">${fmtPx(sup, r.currency)}</span> / <span style="color:var(--bear);">${fmtPx(res, r.currency)}</span><div class="sub-txt">RSI ${r.sr_levels.rsi_14.toFixed(0)}</div></td>
      <td><span class="badge ${r.dominant_position}">${r.dominant_position}</span></td>
    </tr>`;
  }).join("");

  tbody.querySelectorAll("tr.row-click").forEach(tr => {
    tr.addEventListener("click", () => {
      state.selectedTicker = tr.dataset.ticker;
      renderAll();
      document.getElementById("deepDivePanel").scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });
}

function renderComparisonCharts(rows) {
  document.getElementById("volChartScope").textContent = `${rows.length} assets`;
  document.getElementById("sentChartScope").textContent = `${rows.length} assets`;

  // 1. Mention Volume Horizontal Bar Chart
  const byVol = rows.slice().sort((a, b) => b.f_mentions - a.f_mentions);
  const maxVol = Math.max(1, ...byVol.map(r => r.f_mentions));
  const rowH = 30, w = 460;
  const hVol = Math.max(90, byVol.length * rowH + 14);
  document.getElementById("mentionBarChart").innerHTML = `<svg viewBox="0 0 ${w} ${hVol}" width="100%" style="display:block;">
    ${byVol.map((r, i) => {
      const y = 8 + i * rowH;
      const bw = Math.max(2, (r.f_mentions / maxVol) * (w - 175));
      return `<g class="bar-g" data-t="${r.ticker}" style="cursor:pointer;">
        <text x="2" y="${y + 16}" fill="#e2e8f0" font-size="11.5" font-weight="600">${r.ticker}</text>
        <rect x="86" y="${y + 3}" width="${w - 165}" height="18" rx="4" fill="#070d1a"/>
        <rect x="86" y="${y + 3}" width="${bw.toFixed(1)}" height="18" rx="4" fill="${dirColor(r.f_dir)}" opacity="0.9"/>
        <text x="${w - 72}" y="${y + 16}" fill="#cbd5e1" font-size="11" font-weight="700">${r.f_mentions} posts</text>
      </g>`;
    }).join("")}
  </svg>`;

  // 2. Sentiment Diverging Bar Chart
  const bySent = rows.slice().sort((a, b) => b.f_combined - a.f_combined);
  const hSent = Math.max(90, bySent.length * rowH + 14);
  const xMid = 250, halfW = 140;
  document.getElementById("sentimentBarChart").innerHTML = `<svg viewBox="0 0 ${w} ${hSent}" width="100%" style="display:block;">
    <line x1="${xMid}" y1="4" x2="${xMid}" y2="${hSent - 6}" stroke="#64748b" stroke-dasharray="3 2"/>
    ${bySent.map((r, i) => {
      const y = 8 + i * rowH;
      const bw = Math.min(halfW, Math.abs(r.f_combined) * halfW);
      const bx = r.f_combined >= 0 ? xMid : xMid - bw;
      return `<g class="bar-g" data-t="${r.ticker}" style="cursor:pointer;">
        <text x="2" y="${y + 16}" fill="#e2e8f0" font-size="11.5" font-weight="600">${r.ticker}</text>
        <rect x="${xMid - halfW}" y="${y + 4}" width="${halfW * 2}" height="16" rx="4" fill="#070d1a"/>
        <rect x="${bx.toFixed(1)}" y="${y + 4}" width="${Math.max(2, bw).toFixed(1)}" height="16" rx="4" fill="${dirColor(r.f_dir)}"/>
        <text x="${w - 6}" y="${y + 16}" fill="#e2e8f0" font-size="11" font-weight="700" text-anchor="end">${r.f_combined >= 0 ? '+' : ''}${r.f_combined.toFixed(2)}</text>
      </g>`;
    }).join("")}
  </svg>`;

  document.querySelectorAll(".bar-g").forEach(g => {
    g.addEventListener("click", () => { state.selectedTicker = g.dataset.t; renderAll(); });
  });

  // 3. Buzz vs Sentiment Bubble Chart
  const bw = 960, bh = 310, pl = 56, pr = 30, pt = 24, pb = 42;
  const maxM = Math.max(10, ...rows.map(r => r.f_mentions)) * 1.15;
  const minM = Math.max(0, Math.min(...rows.map(r => r.f_mentions)) * 0.78);
  const maxE = Math.max(1, ...rows.map(r => r.f_eng));
  const sx = m => pl + ((m - minM) / Math.max(1, maxM - minM)) * (bw - pl - pr);
  const sy = s => pt + ((1 - Math.max(-0.95, Math.min(0.95, s))) / 1.9) * (bh - pt - pb);
  const sr = e => 10 + Math.sqrt(Math.max(0, e) / maxE) * 22;

  const yZero = sy(0);
  const xMed = sx((minM + maxM) / 2);

  document.getElementById("bubbleChart").innerHTML = `<svg id="bubbleSvg" viewBox="0 0 ${bw} ${bh}" width="100%" style="display:block;background:#070d1a;border-radius:10px;border:1px solid var(--border);">
    <line x1="${pl}" y1="${yZero}" x2="${bw - pr}" y2="${yZero}" stroke="#475569" stroke-dasharray="5 4"/>
    <line x1="${xMed}" y1="${pt}" x2="${xMed}" y2="${bh - pb}" stroke="#334155" stroke-dasharray="4 4"/>
    <text x="${bw - pr - 6}" y="${pt + 14}" fill="#10b981" font-size="10.5" text-anchor="end" opacity="0.75">HIGH-CONVICTION BULL</text>
    <text x="${bw - pr - 6}" y="${bh - pb - 8}" fill="#f43f5e" font-size="10.5" text-anchor="end" opacity="0.75">HIGH-CONVICTION BEAR</text>
    <text x="${pl + 6}" y="${pt + 14}" fill="#64748b" font-size="10.5" opacity="0.8">QUIET BULLISH</text>
    <text x="${pl + 6}" y="${bh - pb - 8}" fill="#64748b" font-size="10.5" opacity="0.8">QUIET BEARISH</text>
    ${[-0.75, -0.5, 0, 0.5, 0.75].map(v => `<text x="${pl - 8}" y="${sy(v) + 4}" fill="#94a3b8" font-size="10" text-anchor="end">${v > 0 ? '+' : ''}${v.toFixed(2)}</text>`).join("")}
    <text x="${(pl + bw - pr) / 2}" y="${bh - 10}" fill="#94a3b8" font-size="11" text-anchor="middle">Social Mention Volume (Filtered Window)</text>
    <text x="16" y="${(pt + bh - pb) / 2}" fill="#94a3b8" font-size="11" text-anchor="middle" transform="rotate(-90 16 ${(pt + bh - pb) / 2})">Weighted Sentiment</text>
    ${rows.map(r => {
      const cx = sx(r.f_mentions), cy = sy(r.f_combined), rad = sr(r.f_eng);
      const col = dirColor(r.prediction.predicted_direction);
      const selStroke = r.ticker === state.selectedTicker ? '#ffffff' : col;
      return `<g class="bub" data-t="${r.ticker}" style="cursor:pointer;">
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${rad.toFixed(1)}" fill="${col}" fill-opacity="0.32" stroke="${selStroke}" stroke-width="${r.ticker === state.selectedTicker ? 2.5 : 1.6}"/>
        <text x="${cx.toFixed(1)}" y="${(cy + 3.5).toFixed(1)}" fill="#f8fafc" font-size="10.5" font-weight="700" text-anchor="middle">${r.ticker.split('.')[0]}</text>
      </g>`;
    }).join("")}
  </svg>`;

  const byT = Object.fromEntries(rows.map(r => [r.ticker, r]));
  document.querySelectorAll(".bub").forEach(el => {
    const r = byT[el.dataset.t];
    el.addEventListener("mousemove", ev => showTip(ev,
      `<strong>${r.ticker}</strong> (${esc(r.asset_name)})<br/>Mentions: <b>${r.f_mentions}</b> &middot; Engagement: <b>${r.f_eng.toLocaleString()}</b><br/>Sentiment: <b>${r.f_combined >= 0 ? '+' : ''}${r.f_combined.toFixed(2)}</b><br/>Pred Dir: <b style="color:${dirColor(r.prediction.predicted_direction)}">${r.prediction.predicted_direction} (${r.prediction.predicted_return_pct >= 0 ? '+' : ''}${r.prediction.predicted_return_pct.toFixed(2)}%)</b>`
    ));
    el.addEventListener("mouseleave", hideTip);
    el.addEventListener("click", () => { state.selectedTicker = r.ticker; renderAll(); });
  });
}

function renderDeepDive(rows) {
  let row = rows.find(r => r.ticker === state.selectedTicker) || rows[0];
  if (!row) return;
  state.selectedTicker = row.ticker;
  const det = DETAILS[row.ticker] || { ohlc: [], posts: [], news: [], oos_series: [] };
  const [dLo, dHi] = getDateBounds();
  const ohlc = det.ohlc.filter(b => b.d >= dLo && b.d <= dHi);
  const sup = row.sr_levels.support_levels?.[0];
  const res = row.sr_levels.resistance_levels?.[0];
  const piv = row.sr_levels.pivot;

  document.getElementById("deepDiveHint").textContent = `Inspecting ${row.ticker} (${row.exchange})`;
  document.getElementById("ddHeader").innerHTML = `
    <div>
      <div class="dd-ticker">${row.ticker} <span style="font-weight:400;color:var(--muted);font-size:15px;">${esc(row.asset_name)} &middot; ${esc(row.local_name)}</span></div>
      <div class="sub-txt">${esc(row.sector)} &middot; Horizon: ${esc(row.prediction.prediction_horizon_label)} &middot; Crowd Targets: ${row.sr_levels.crowd_target_median ? `${fmtPx(row.sr_levels.crowd_target_low, row.currency)}–${fmtPx(row.sr_levels.crowd_target_high, row.currency)} (med ${fmtPx(row.sr_levels.crowd_target_median, row.currency)})` : '—'}</div>
    </div>
    <div class="dd-stats">
      <div class="dd-chip"><span class="sub-txt">Price</span><br/><strong>${fmtPx(row.current_price, row.currency)}</strong></div>
      <div class="dd-chip"><span class="sub-txt">n+1 Forecast</span><br/><strong style="color:${row.prediction.predicted_return_pct >= 0 ? 'var(--bull)' : 'var(--bear)'}">${fmtPx(row.prediction.predicted_close_n1, row.currency)} (${row.prediction.predicted_return_pct >= 0 ? '+' : ''}${row.prediction.predicted_return_pct.toFixed(2)}%)</strong></div>
      <div class="dd-chip"><span class="sub-txt">Direction</span><br/><span class="badge ${row.f_dir}">${row.f_dir}</span></div>
      <div class="dd-chip"><span class="sub-txt">Position</span><br/><span class="badge ${row.dominant_position}">${row.dominant_position}</span></div>
    </div>
  `;

  // Price vs Sentiment Overlay SVG
  const w = 660, h = 290, pl = 60, pr = 56, pt = 18, pb = 32;
  if (ohlc.length < 2) {
    document.getElementById("overlayChart").innerHTML = `<div class="sub-txt" style="padding:30px;text-align:center;">Not enough bars in selected UTC date range.</div>`;
  } else {
    const pxAll = ohlc.flatMap(b => [b.h, b.l]).concat([row.prediction.predicted_close_n1, row.prediction.lower_90_pct_price, row.prediction.upper_90_pct_price]);
    if (sup) pxAll.push(sup);
    if (res) pxAll.push(res);
    const minP = Math.min(...pxAll) * 0.996, maxP = Math.max(...pxAll) * 1.004;
    const nBars = ohlc.length;
    const plotW = w - pl - pr - 36;
    const xOf = i => pl + (i / Math.max(1, nBars - 1)) * plotW;
    const yOf = p => pt + ((maxP - p) / Math.max(1e-6, maxP - minP)) * (h - pt - pb - 54);
    const sentBase = h - pb - 22;

    let priceLayer = "";
    if (state.priceMode === "candle") {
      const cw = Math.max(2.5, Math.min(8, plotW / nBars * 0.62));
      priceLayer = ohlc.map((b, i) => {
        const x = xOf(i), col = b.c >= b.o ? "#10b981" : "#f43f5e";
        const yT = yOf(Math.max(b.o, b.c)), yB = yOf(Math.min(b.o, b.c));
        return `<line x1="${x}" y1="${yOf(b.h)}" x2="${x}" y2="${yOf(b.l)}" stroke="${col}" stroke-width="1.2"/>
                <rect x="${x - cw / 2}" y="${yT}" width="${cw}" height="${Math.max(1.5, yB - yT)}" fill="${col}"/>`;
      }).join("");
    } else {
      const pts = ohlc.map((b, i) => `${xOf(i).toFixed(1)},${yOf(b.c).toFixed(1)}`).join(" ");
      priceLayer = `<polyline fill="none" stroke="#38bdf8" stroke-width="2" points="${pts}"/>`;
    }

    const lastX = xOf(nBars - 1), lastY = yOf(ohlc[nBars - 1].c);
    const predX = w - pr - 6;
    const py = yOf(row.prediction.predicted_close_n1), loY = yOf(row.prediction.lower_90_pct_price), hiY = yOf(row.prediction.upper_90_pct_price);
    const sentW = Math.max(2, plotW / nBars * 0.6);

    document.getElementById("overlayChart").innerHTML = `<svg id="ovSvg" viewBox="0 0 ${w} ${h}" width="100%" style="display:block;background:#070d1a;border-radius:8px;border:1px solid var(--border);">
      ${[0, 0.33, 0.66, 1].map(f => {
        const val = minP + (maxP - minP) * (1 - f);
        const yy = yOf(val);
        return `<line x1="${pl}" y1="${yy}" x2="${w - pr}" y2="${yy}" stroke="#1e293b" stroke-width="1"/>
                <text x="${pl - 6}" y="${yy + 3.5}" fill="#94a3b8" font-size="9.5" text-anchor="end">${fmtPx(val, row.currency)}</text>`;
      }).join("")}
      ${res ? `<line x1="${pl}" y1="${yOf(res)}" x2="${w - pr}" y2="${yOf(res)}" stroke="#f43f5e" stroke-dasharray="4 3" stroke-width="1.2"/>
               <text x="${w - pr + 4}" y="${yOf(res) + 3}" fill="#f43f5e" font-size="9.5">R1</text>` : ''}
      ${piv ? `<line x1="${pl}" y1="${yOf(piv)}" x2="${w - pr}" y2="${yOf(piv)}" stroke="#64748b" stroke-dasharray="2 3" stroke-width="1"/>
               <text x="${w - pr + 4}" y="${yOf(piv) + 3}" fill="#94a3b8" font-size="9">P</text>` : ''}
      ${sup ? `<line x1="${pl}" y1="${yOf(sup)}" x2="${w - pr}" y2="${yOf(sup)}" stroke="#10b981" stroke-dasharray="4 3" stroke-width="1.2"/>
               <text x="${w - pr + 4}" y="${yOf(sup) + 3}" fill="#10b981" font-size="9.5">S1</text>` : ''}
      <line x1="${pl}" y1="${sentBase}" x2="${w - pr}" y2="${sentBase}" stroke="#334155" stroke-width="1"/>
      ${ohlc.map((b, i) => {
        const x = xOf(i), sh = Math.abs(b.s) * 20;
        const sy = b.s >= 0 ? sentBase - sh : sentBase;
        return `<rect x="${(x - sentW/2).toFixed(1)}" y="${sy.toFixed(1)}" width="${sentW.toFixed(1)}" height="${Math.max(1, sh).toFixed(1)}" fill="${b.s >= 0 ? '#10b981' : '#f43f5e'}" opacity="0.72"/>`;
      }).join("")}
      ${priceLayer}
      <polygon points="${lastX},${lastY} ${predX},${hiY} ${predX},${loY}" fill="rgba(245,158,11,0.22)"/>
      <line x1="${lastX}" y1="${lastY}" x2="${predX}" y2="${py}" stroke="#f59e0b" stroke-width="2" stroke-dasharray="4 2"/>
      <circle cx="${predX}" cy="${py}" r="4.5" fill="#f59e0b" stroke="#070d1a" stroke-width="1.2"/>
      <text x="${predX}" y="${py - 8}" fill="#fbbf24" font-size="9.5" font-weight="700" text-anchor="end">n+1</text>
      <text x="${pl}" y="${h - 10}" fill="#94a3b8" font-size="9.5">${ohlc[0].t.slice(0,10)} UTC</text>
      <text x="${w - pr}" y="${h - 10}" fill="#94a3b8" font-size="9.5" text-anchor="end">${ohlc[nBars-1].t.slice(0,10)} UTC → n+1</text>
      ${ohlc.map((b, i) => `<rect class="ov-hit" data-i="${i}" x="${(xOf(i) - plotW/nBars/2).toFixed(1)}" y="${pt}" width="${(plotW/nBars).toFixed(1)}" height="${h - pt - pb}" fill="transparent"/>`).join("")}
    </svg>`;

    document.querySelectorAll(".ov-hit").forEach(rect => {
      const b = ohlc[Number(rect.dataset.i)];
      rect.addEventListener("mousemove", ev => showTip(ev,
        `<strong>${b.t}</strong><br/>O: ${fmtPx(b.o, row.currency)} &middot; H: ${fmtPx(b.h, row.currency)}<br/>L: ${fmtPx(b.l, row.currency)} &middot; C: <b>${fmtPx(b.c, row.currency)}</b><br/>Bar Sentiment: <b style="color:${b.s>=0?'#10b981':'#f43f5e'}">${b.s >= 0 ? '+' : ''}${b.s.toFixed(2)}</b>`
      ));
      rect.addEventListener("mouseleave", hideTip);
    });
  }

  // Source Divergence Breakdown
  const divEntries = Object.entries(row.f_src_scores);
  const absDiv = Math.abs(row.f_div);
  document.getElementById("divBadge").innerHTML = row.f_news_cnt && row.f_mentions
    ? (absDiv >= 0.25
        ? `<span class="badge div-alert">DIVERGENCE &Delta; ${row.f_div >= 0 ? '+' : ''}${row.f_div.toFixed(2)}</span>`
        : `<span class="badge div-ok">ALIGNED &Delta; ${row.f_div >= 0 ? '+' : ''}${row.f_div.toFixed(2)}</span>`)
    : '';

  const dw = 420, dh = Math.max(120, divEntries.length * 46 + 40), dxMid = 220, dHalf = 115;
  document.getElementById("sourceDivergenceChart").innerHTML = divEntries.length
    ? `<svg viewBox="0 0 ${dw} ${dh}" width="100%" style="display:block;">
        <line x1="${dxMid}" y1="10" x2="${dxMid}" y2="${dh - 26}" stroke="#64748b" stroke-dasharray="4 3"/>
        ${divEntries.map(([src, sc], i) => {
          const y = 20 + i * 46;
          const bw = Math.min(dHalf, Math.abs(sc) * dHalf);
          const bx = sc >= 0 ? dxMid : dxMid - bw;
          const col = src === "exa_news" ? "#38bdf8" : dirColor(dirFromScore(sc));
          return `<text x="6" y="${y + 15}" fill="${src === 'exa_news' ? '#7dd3fc' : '#e2e8f0'}" font-size="11.5" font-weight="600">${SRC_LABELS[src] || src}</text>
                  <rect x="${dxMid - dHalf}" y="${y + 2}" width="${dHalf * 2}" height="18" rx="4" fill="#070d1a"/>
                  <rect x="${bx.toFixed(1)}" y="${y + 2}" width="${Math.max(2, bw).toFixed(1)}" height="18" rx="4" fill="${col}"/>
                  <text x="${dw - 6}" y="${y + 15}" fill="#e2e8f0" font-size="11.5" font-weight="700" text-anchor="end">${sc >= 0 ? '+' : ''}${sc.toFixed(2)}</text>`;
        }).join("")}
        <text x="${dxMid}" y="${dh - 6}" fill="#94a3b8" font-size="10" text-anchor="middle">Bearish (-1.0) &larr; 0 &rarr; Bullish (+1.0)</text>
      </svg>
      <div class="sub-txt" style="margin-top:8px;">Blue bar = Exa News institutional coverage. Colored bars = retail social boards. Large gaps often highlight contrarian sentiment extremes.</div>`
    : `<div class="sub-txt" style="padding:24px;text-align:center;">Enable social and news sources to compare divergence.</div>`;

  // Top 5 Highest-Engagement Social Posts
  const topPosts = row.f_posts.slice().sort((a, b) => b.eng - a.eng).slice(0, 5);
  document.getElementById("topPostCount").textContent = `${row.f_posts.length} matching`;
  document.getElementById("topPostsList").innerHTML = topPosts.length
    ? topPosts.map(p => `<div class="driver-item ${p.dir}">
        <div>${esc(p.txt)}</div>
        <div class="driver-meta">
          <span><span class="badge ${p.dir}">${p.dir} ${p.s >= 0 ? '+' : ''}${p.s.toFixed(2)}</span> <code>${SRC_LABELS[p.src] || p.src}</code> ${p.pos !== 'UNKNOWN' ? `<span class="badge ${p.pos}">${p.pos}</span>` : ''}</span>
          <span>&#9829; ${p.likes} &middot; &#8635; ${p.rep} &middot; &#128065; ${p.views.toLocaleString()} &middot; flw ${p.flw.toLocaleString()} &middot; ${p.t}</span>
        </div>
      </div>`).join("")
    : `<div class="sub-txt" style="padding:18px;text-align:center;">No social posts match the current filter.</div>`;

  // Top 5 Most Relevant Exa News Headlines
  const topNews = row.f_news.slice().sort((a, b) => b.rel - a.rel).slice(0, 5);
  document.getElementById("topNewsCount").textContent = `${row.f_news.length} matching`;
  document.getElementById("topNewsList").innerHTML = topNews.length
    ? topNews.map(n => `<div class="driver-item ${n.dir}">
        <div><a href="${esc(n.url)}" target="_blank" rel="noopener">${esc(n.title)}</a></div>
        <div class="driver-meta">
          <span><span class="badge ${n.dir}">${n.dir} ${n.s >= 0 ? '+' : ''}${n.s.toFixed(2)}</span> <code>${esc(n.dom || n.prov)}</code></span>
          <span>rel ${(n.rel * 100).toFixed(0)}% &middot; ${n.t}</span>
        </div>
      </div>`).join("")
    : `<div class="sub-txt" style="padding:18px;text-align:center;">No news articles match the current filter.</div>`;
}

function renderValidationPanel(rows) {
  // 1. Baseline Comparison Bar Chart
  const w = 520, h = 230, pl = 44, pr = 16, pt = 22, pb = 48;
  const maxAcc = Math.max(65, ...GLOBAL_METRICS.map(m => m.directional_accuracy_pct)) + 6;
  const barW = 72;
  const step = (w - pl - pr) / Math.max(1, GLOBAL_METRICS.length);
  const yOf = v => pt + ((maxAcc - v) / maxAcc) * (h - pt - pb);
  const cols = ["#64748b", "#38bdf8", "#818cf8", "#10b981"];

  document.getElementById("baselineChart").innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" style="display:block;background:#070d1a;border-radius:8px;border:1px solid var(--border);">
    <line x1="${pl}" y1="${yOf(50)}" x2="${w - pr}" y2="${yOf(50)}" stroke="#f59e0b" stroke-dasharray="4 3" stroke-width="1.2"/>
    <text x="${w - pr - 2}" y="${yOf(50) - 4}" fill="#fbbf24" font-size="9.5" text-anchor="end">50% coin-flip</text>
    ${GLOBAL_METRICS.map((m, i) => {
      const cx = pl + step * i + step / 2;
      const top = yOf(m.directional_accuracy_pct);
      const bh = (h - pb) - top;
      const shortName = m.model_name.replace(" (Random Walk)", "").replace("Tech + Sentiment", "Tech+Sent").replace("Technical Only", "Tech Only");
      return `<rect x="${cx - barW/2}" y="${top}" width="${barW}" height="${bh}" rx="5" fill="${cols[i % cols.length]}" opacity="0.9"/>
              <text x="${cx}" y="${top - 6}" fill="#f8fafc" font-size="11" font-weight="700" text-anchor="middle">${m.directional_accuracy_pct.toFixed(1)}%</text>
              <text x="${cx}" y="${h - pb + 14}" fill="#cbd5e1" font-size="10" text-anchor="middle">${shortName}</text>
              <text x="${cx}" y="${h - pb + 28}" fill="#94a3b8" font-size="9.5" text-anchor="middle">IC ${m.spearman_ic >= 0 ? '+' : ''}${m.spearman_ic.toFixed(3)}</text>`;
    }).join("")}
  </svg>`;

  // 2. Actual vs Predicted Plot (Ticker OOS Time Series OR All-Ticker Return Parity Scatter)
  const ow = 520, oh = 230, opl = 56, opr = 18, opt = 18, opb = 34;
  if (state.oosMode === "series") {
    const det = DETAILS[state.selectedTicker] || { oos_series: [] };
    const tInfo = SUMMARIES.find(s => s.ticker === state.selectedTicker) || { currency: "HKD" };
    const ser = det.oos_series || [];
    if (ser.length < 2) {
      document.getElementById("actualVsPredChart").innerHTML = `<div class="sub-txt" style="padding:40px;text-align:center;">Insufficient OOS series data.</div>`;
    } else {
      const allV = ser.flatMap(d => [d.act, d.pred]);
      const mn = Math.min(...allV) * 0.996, mx = Math.max(...allV) * 1.004;
      const sx = i => opl + (i / (ser.length - 1)) * (ow - opl - opr);
      const sy = v => opt + ((mx - v) / Math.max(1e-6, mx - mn)) * (oh - opt - opb);
      const actPts = ser.map((d, i) => `${sx(i).toFixed(1)},${sy(d.act).toFixed(1)}`).join(" ");
      const predPts = ser.map((d, i) => `${sx(i).toFixed(1)},${sy(d.pred).toFixed(1)}`).join(" ");
      document.getElementById("actualVsPredChart").innerHTML = `<svg viewBox="0 0 ${ow} ${oh}" width="100%" style="display:block;background:#070d1a;border-radius:8px;border:1px solid var(--border);">
        <polyline fill="none" stroke="#38bdf8" stroke-width="1.8" points="${actPts}"/>
        <polyline fill="none" stroke="#f59e0b" stroke-width="1.6" stroke-dasharray="4 2" points="${predPts}"/>
        <text x="${opl}" y="${opt - 4}" fill="#94a3b8" font-size="10">${state.selectedTicker} OOS &middot; <tspan fill="#38bdf8">&#8212; Actual Close</tspan> &middot; <tspan fill="#f59e0b">-- Predicted Close</tspan></text>
        <text x="${opl - 6}" y="${sy(mx) + 4}" fill="#94a3b8" font-size="9.5" text-anchor="end">${fmtPx(mx, tInfo.currency)}</text>
        <text x="${opl - 6}" y="${sy(mn) + 4}" fill="#94a3b8" font-size="9.5" text-anchor="end">${fmtPx(mn, tInfo.currency)}</text>
        <text x="${opl}" y="${oh - 10}" fill="#94a3b8" font-size="9.5">${ser[0].t.slice(0,10)} UTC</text>
        <text x="${ow - opr}" y="${oh - 10}" fill="#94a3b8" font-size="9.5" text-anchor="end">${ser[ser.length-1].t.slice(0,10)} UTC</text>
      </svg>`;
    }
  } else {
    const pts = rows.flatMap(r => (DETAILS[r.ticker]?.oos_series || []).slice(0, 45).map(d => ({ a: d.act_ret, p: d.pred_ret, t: r.ticker })));
    const xLim = 4.0, yLim = Math.max(0.6, ...pts.map(d => Math.abs(d.p))) * 1.15;
    const sx = v => opl + ((Math.max(-xLim, Math.min(xLim, v)) + xLim) / (2 * xLim)) * (ow - opl - opr);
    const sy = v => opt + ((yLim - Math.max(-yLim, Math.min(yLim, v))) / (2 * yLim)) * (oh - opt - opb);
    document.getElementById("actualVsPredChart").innerHTML = `<svg viewBox="0 0 ${ow} ${oh}" width="100%" style="display:block;background:#070d1a;border-radius:8px;border:1px solid var(--border);">
      <line x1="${opl}" y1="${sy(0)}" x2="${ow - opr}" y2="${sy(0)}" stroke="#334155" stroke-dasharray="3 3"/>
      <line x1="${sx(0)}" y1="${opt}" x2="${sx(0)}" y2="${oh - opb}" stroke="#334155" stroke-dasharray="3 3"/>
      <line x1="${sx(-yLim)}" y1="${sy(-yLim)}" x2="${sx(yLim)}" y2="${sy(yLim)}" stroke="#f59e0b" stroke-dasharray="4 3" opacity="0.6"/>
      ${pts.map(d => `<circle cx="${sx(d.a).toFixed(1)}" cy="${sy(d.p).toFixed(1)}" r="2.2" fill="${Math.sign(d.a) === Math.sign(d.p) ? '#10b981' : '#f43f5e'}" opacity="0.55"/>`).join("")}
      <text x="${(opl + ow - opr)/2}" y="${oh - 9}" fill="#94a3b8" font-size="10" text-anchor="middle">Actual OOS Return (%)</text>
      <text x="14" y="${(opt + oh - opb)/2}" fill="#94a3b8" font-size="10" text-anchor="middle" transform="rotate(-90 14 ${(opt + oh - opb)/2})">Pred Ret (%)</text>
    </svg>`;
  }

  // 3. Per-Ticker Metrics Scorecard Table
  document.getElementById("oosScorecardBody").innerHTML = rows.map(r => {
    const ms = (DETAILS[r.ticker]?.oos_metrics || []);
    const ml = ms.find(m => m.model_name.includes("Ensemble")) || { n_oos_samples: 0, rmse: 0, mae: 0, mape_pct: 0, directional_accuracy_pct: 50, spearman_ic: 0 };
    const nv = ms.find(m => m.model_name.includes("Naive")) || { directional_accuracy_pct: 50 };
    const delta = ml.directional_accuracy_pct - nv.directional_accuracy_pct;
    return `<tr>
      <td><strong>${r.ticker}</strong> <span class="sub-txt">${esc(r.asset_name)}</span></td>
      <td><code>${r.exchange}</code></td>
      <td>${ml.n_oos_samples}</td>
      <td>${fmtPx(ml.rmse, r.currency)}</td>
      <td>${fmtPx(ml.mae, r.currency)}</td>
      <td>${ml.mape_pct.toFixed(3)}%</td>
      <td>${nv.directional_accuracy_pct.toFixed(1)}%</td>
      <td><strong>${ml.directional_accuracy_pct.toFixed(1)}%</strong></td>
      <td style="color:${delta >= 0 ? 'var(--bull)' : 'var(--bear)'}"><strong>${delta >= 0 ? '+' : ''}${delta.toFixed(1)}%</strong></td>
      <td>${ml.spearman_ic >= 0 ? '+' : ''}${ml.spearman_ic.toFixed(3)}</td>
    </tr>`;
  }).join("");
}

function renderAll() {
  renderSidebarControls();
  const rows = sortRows(computeFilteredRows());
  window.__CURRENT_ROWS__ = rows;
  if (rows.length && !rows.some(r => r.ticker === state.selectedTicker)) {
    state.selectedTicker = rows[0].ticker;
  }
  renderKPIs(rows);
  renderSummaryTable(rows);
  renderComparisonCharts(rows);
  renderDeepDive(rows);
  renderValidationPanel(rows);
}

// Wire controls
document.querySelectorAll("#exSelector .btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#exSelector .btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.exchange = btn.dataset.ex;
    state.filterSingleTicker = "ALL";
    renderAll();
  });
});
document.getElementById("tickerSelect").addEventListener("change", e => {
  state.filterSingleTicker = e.target.value;
  if (e.target.value !== "ALL") state.selectedTicker = e.target.value;
  renderAll();
});
document.getElementById("sortSelect").addEventListener("change", e => {
  state.sortBy = e.target.value;
  renderAll();
});
document.querySelectorAll("th[data-sort]").forEach(th => {
  th.addEventListener("click", () => {
    state.sortBy = th.dataset.sort;
    document.getElementById("sortSelect").value = th.dataset.sort;
    renderAll();
  });
});
document.getElementById("dateStart").addEventListener("input", e => {
  state.dateStartIdx = Math.min(Number(e.target.value), state.dateEndIdx);
  renderAll();
});
document.getElementById("dateEnd").addEventListener("input", e => {
  state.dateEndIdx = Math.max(Number(e.target.value), state.dateStartIdx);
  renderAll();
});
document.querySelectorAll("#priceModeToggle button").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#priceModeToggle button").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.priceMode = btn.dataset.mode;
    renderDeepDive(window.__CURRENT_ROWS__ || []);
  });
});
document.querySelectorAll("#oosModeToggle button").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#oosModeToggle button").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    state.oosMode = btn.dataset.mode;
    renderValidationPanel(window.__CURRENT_ROWS__ || []);
  });
});

// Export buttons
document.getElementById("exportCsvBtn").addEventListener("click", () => {
  const rows = window.__CURRENT_ROWS__ || [];
  const cols = ["exchange","ticker","asset_name","currency","current_price","predicted_close_n1","predicted_return_pct","social_mentions","news_count","weighted_sentiment","direction","support_1","resistance_1","suggested_position","ml_dir_acc_pct"];
  const lines = [cols.join(",")];
  rows.forEach(r => {
    lines.push([
      r.exchange, r.ticker, `"${r.asset_name.replace(/"/g, '""')}"`, r.currency,
      r.current_price, r.prediction.predicted_close_n1, r.prediction.predicted_return_pct,
      r.f_mentions, r.f_news_cnt, r.f_combined.toFixed(3), r.f_dir,
      r.sr_levels.support_levels?.[0] ?? "", r.sr_levels.resistance_levels?.[0] ?? "",
      r.dominant_position, r.f_ml_acc.toFixed(2)
    ].join(","));
  });
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `sentiment_summary_${state.exchange.toLowerCase()}.csv`;
  a.click();
});
document.getElementById("exportHtmlBtn").addEventListener("click", () => {
  const blob = new Blob([document.documentElement.outerHTML], { type: "text/html;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "hengseng_sentiment_report_snapshot.html";
  a.click();
});
document.getElementById("printPdfBtn").addEventListener("click", () => window.print());

renderAll();
</script>
</body>
</html>
""")


def write_html_report(
    output_path: Path,
    summaries: List[TickerSummary],
    metrics: List[ModelMetrics],
    feature_importance: List[tuple[str, float]],
    prices_by_ticker: Dict[str, List[PriceBar]],
    actors: Dict[str, Any],
    horizon_note: str,
    lookback_days: int,
    is_demo: bool,
    ticker_details: Optional[Dict[str, Dict[str, Any]]] = None,
    sync_meta: Optional[Dict[str, Any]] = None,
    per_ticker_metrics: Optional[Dict[str, List[ModelMetrics]]] = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    details = ticker_details or {}
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    meta = sync_meta or {
        "pipeline_run_utc": now_iso,
        "apify_last_post_utc": now_iso,
        "news_last_item_utc": now_iso,
        "price_last_bar_utc": now_iso,
        "available_sources": sorted({src for s in summaries for src in s.source_breakdown.keys()} | {"exa_news"}),
    }

    # Collect sorted UTC dates present across all ticker OHLC windows for the 10-day slider
    all_dates = sorted({b["d"] for d in details.values() for b in d.get("ohlc", [])})
    if not all_dates:
        all_dates = [datetime.now(timezone.utc).strftime("%Y-%m-%d")]

    html = _HTML_TEMPLATE.render(
        generated_at=now_iso,
        lookback_days=lookback_days,
        is_demo=is_demo,
        actors=actors,
        horizon_note=horizon_note,
        sync_meta=meta,
        summaries_json=json.dumps([s.model_dump(mode="json") for s in summaries], ensure_ascii=False),
        details_json=json.dumps(details, ensure_ascii=False),
        metrics_json=json.dumps([m.model_dump(mode="json") for m in metrics], ensure_ascii=False),
        sync_json=json.dumps(meta, ensure_ascii=False),
        dates_json=json.dumps(all_dates, ensure_ascii=False),
    )
    output_path.write_text(html, encoding="utf-8")
    return output_path

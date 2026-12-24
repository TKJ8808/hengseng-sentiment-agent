"""Self-contained interactive HTML visual report generator (zero external CDN required)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from jinja2 import Template

from sentiment_agent.models import ModelMetrics, PriceBar, TickerSummary

_HTML_TEMPLATE = Template(r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>HengSeng &amp; KRX Sentiment Price Prediction Report</title>
<style>
  :root {
    --bg: #0b1120;
    --panel: #131c31;
    --card: #19243d;
    --border: #263554;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --bull: #10b981;
    --bull-bg: rgba(16,185,129,0.14);
    --bear: #f43f5e;
    --bear-bg: rgba(244,63,94,0.14);
    --neu: #f59e0b;
    --neu-bg: rgba(245,158,11,0.14);
    --accent: #38bdf8;
    --accent2: #818cf8;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.45;
  }
  .wrap { max-width: 1380px; margin: 0 auto; padding: 24px 20px 60px; }
  header {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-start;
    gap: 16px; border-bottom: 1px solid var(--border); padding-bottom: 18px; margin-bottom: 22px;
  }
  h1 { margin: 0; font-size: 24px; letter-spacing: -0.02em; }
  .subtitle { color: var(--muted); font-size: 13px; margin-top: 6px; }
  .mode-pill {
    display: inline-block; padding: 5px 11px; border-radius: 999px; font-size: 12px; font-weight: 600;
    background: {{ 'rgba(245,158,11,0.18)' if is_demo else 'rgba(16,185,129,0.18)' }};
    color: {{ '#fbbf24' if is_demo else '#34d399' }};
    border: 1px solid {{ 'rgba(245,158,11,0.4)' if is_demo else 'rgba(16,185,129,0.4)' }};
  }
  .kpi-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 14px; margin-bottom: 22px;
  }
  .kpi {
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 15px 16px;
  }
  .kpi-label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: 0.04em; }
  .kpi-val { font-size: 24px; font-weight: 700; margin-top: 6px; }
  .kpi-sub { font-size: 12px; color: var(--muted); margin-top: 4px; }
  .controls {
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between;
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; margin-bottom: 18px;
  }
  .tabs { display: flex; gap: 8px; flex-wrap: wrap; }
  button.tab, select {
    background: var(--card); color: var(--text); border: 1px solid var(--border);
    padding: 8px 13px; border-radius: 8px; font-size: 13px; cursor: pointer;
  }
  button.tab.active { background: var(--accent); color: #06101e; border-color: var(--accent); font-weight: 700; }
  .section-title { font-size: 17px; font-weight: 700; margin: 26px 0 12px; display: flex; align-items: center; gap: 10px; }
  .table-wrap {
    overflow-x: auto; background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
  }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { padding: 11px 12px; border-bottom: 1px solid var(--border); text-align: left; white-space: nowrap; }
  th { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; cursor: pointer; user-select: none; }
  th:hover { color: var(--text); }
  tr:last-child td { border-bottom: none; }
  tr.ticker-row:hover { background: rgba(56,189,248,0.06); cursor: pointer; }
  .badge {
    display: inline-block; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;
  }
  .BULLISH, .LONG { background: var(--bull-bg); color: var(--bull); }
  .BEARISH, .SHORT { background: var(--bear-bg); color: var(--bear); }
  .NEUTRAL, .HOLD, .FLAT, .UNKNOWN { background: var(--neu-bg); color: var(--neu); }
  .bar-bg { width: 88px; height: 8px; background: #0f172a; border-radius: 99px; overflow: hidden; display: inline-block; vertical-align: middle; margin-right: 6px; position: relative; }
  .bar-fill { height: 100%; border-radius: 99px; }
  .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(410px, 1fr)); gap: 16px; margin-top: 14px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px;
    display: flex; flex-direction: column; gap: 12px;
  }
  .card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
  .ticker-big { font-size: 18px; font-weight: 700; }
  .mini-meta { color: var(--muted); font-size: 12px; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .stat-box { background: var(--card); border: 1px solid var(--border); border-radius: 9px; padding: 9px 11px; }
  .stat-label { font-size: 11px; color: var(--muted); text-transform: uppercase; }
  .stat-val { font-size: 15px; font-weight: 700; margin-top: 2px; }
  .ladder { font-size: 12px; background: var(--card); border: 1px solid var(--border); border-radius: 9px; padding: 10px; }
  .ladder-row { display: flex; justify-content: space-between; padding: 2px 0; }
  .quote {
    font-size: 12px; color: #cbd5e1; background: rgba(15,23,42,0.7); border-left: 3px solid var(--accent);
    padding: 7px 10px; border-radius: 4px; white-space: normal;
  }
  .quote.bear { border-left-color: var(--bear); }
  .quote.bull { border-left-color: var(--bull); }
  .chip {
    display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 99px;
    background: rgba(129,140,248,0.16); color: #c7d2fe; margin-right: 5px; margin-top: 4px;
  }
  .ablation-grid { display: grid; grid-template-columns: 1.2fr 1fr; gap: 16px; }
  @media (max-width: 920px) { .ablation-grid { grid-template-columns: 1fr; } .cards { grid-template-columns: 1fr; } }
  footer { margin-top: 34px; padding-top: 16px; border-top: 1px solid var(--border); color: var(--muted); font-size: 12px; }
  code { background: var(--card); padding: 2px 5px; border-radius: 4px; font-size: 11.5px; color: #bae6fd; }
  .note-box {
    background: rgba(56,189,248,0.08); border: 1px solid rgba(56,189,248,0.28);
    border-radius: 10px; padding: 12px 14px; font-size: 12.5px; color: #bae6fd; margin-bottom: 18px;
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>HengSeng &amp; KRX Sentiment Price Prediction Agent</h1>
      <div class="subtitle">
        Generated {{ generated_at }} UTC &middot; Lookback: {{ lookback_days }} trading days &middot;
        Sources: LIHKG + AAStocks (HKEX) &middot; Naver Finance + Daum Finance (KRX) &middot; Exa News
      </div>
    </div>
    <span class="mode-pill">{{ 'OFFLINE DEMO DATA (SYNTHETIC)' if is_demo else 'LIVE APIFY + EXA DATA' }}</span>
  </header>

  {% if is_demo %}
  <div class="note-box">
    <strong>Verification / Demo Mode:</strong> This report was generated using deterministic synthetic HKEX/KRX data
    (Cantonese/Traditional Chinese, Korean, and English posts + news + OHLCV) so the full pipeline, spam filter,
    UTC causal alignment, walk-forward ablation, and interactive UI can be inspected immediately before inserting API keys.
    Run <code>sentiment-agent run</code> with <code>APIFY_TOKEN</code> and <code>EXA_API_KEY</code> in <code>.env</code> for live data.
  </div>
  {% endif %}

  <div class="kpi-grid">
    <div class="kpi">
      <div class="kpi-label">Assets Tracked</div>
      <div class="kpi-val">{{ summaries|length }}</div>
      <div class="kpi-sub">5 HKEX (Hang Seng) + 5 KRX (KOSPI)</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Social Posts Analyzed</div>
      <div class="kpi-val">{{ total_posts }}</div>
      <div class="kpi-sub">{{ total_spam }} spam/shill posts filtered</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">News Items (Exa/Tavily)</div>
      <div class="kpi-val">{{ total_news }}</div>
      <div class="kpi-sub">Exponentially decayed into causal bars</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Best OOS Dir. Accuracy</div>
      <div class="kpi-val" style="color: var(--bull);">{{ "%.1f"|format(best_metrics.directional_accuracy_pct) }}%</div>
      <div class="kpi-sub">{{ best_metrics.model_name }} (IC {{ "%+.3f"|format(best_metrics.spearman_ic) }}, n={{ best_metrics.n_oos_samples }})</div>
    </div>
  </div>

  <div class="controls">
    <div class="tabs">
      <button class="tab active" data-ex="ALL">All Exchanges (10)</button>
      <button class="tab" data-ex="HKEX">HKEX — Hang Seng (5)</button>
      <button class="tab" data-ex="KRX">KRX — KOSPI (5)</button>
    </div>
    <div style="display:flex;align-items:center;gap:8px;">
      <label for="sortBy" style="color:var(--muted);font-size:12px;">Sort by:</label>
      <select id="sortBy">
        <option value="combined_sentiment">Sentiment Score (High → Low)</option>
        <option value="social_mentions">Social Mentions (Most Buzzed)</option>
        <option value="predicted_return_pct">n+1 Predicted Return (%)</option>
        <option value="euphoria_panic_index">Euphoria / Panic Index</option>
        <option value="sentiment_velocity">Sentiment Velocity</option>
      </select>
    </div>
  </div>

  <div class="section-title">Exchange Leaderboard (Sorted by Mentions / Sentiment &amp; Direction)</div>
  <div class="table-wrap">
    <table id="leaderboardTable">
      <thead>
        <tr>
          <th>#</th>
          <th>Ticker</th>
          <th>Exchange</th>
          <th>Price</th>
          <th>10D %</th>
          <th>Mentions</th>
          <th>Sentiment</th>
          <th>News</th>
          <th>Direction</th>
          <th>Crowd Pos.</th>
          <th>Euphoria</th>
          <th>n+1 Forecast</th>
          <th>90% Band</th>
        </tr>
      </thead>
      <tbody id="leaderboardBody"></tbody>
    </table>
  </div>

  <div class="section-title">Per-Ticker Intelligence Cards (S/R Levels, Crowd Targets, Sparklines &amp; Drivers)</div>
  <div class="cards" id="cardsContainer"></div>

  <div class="section-title">Rigorous Walk-Forward Out-of-Sample Validation &amp; Ablation</div>
  <div class="note-box">{{ horizon_note }}</div>
  <div class="ablation-grid">
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Model</th>
            <th>OOS Bars</th>
            <th>MAPE %</th>
            <th>MAE</th>
            <th>RMSE</th>
            <th>Dir. Acc %</th>
            <th>Spearman IC</th>
            <th>Hit Ret %</th>
          </tr>
        </thead>
        <tbody>
          {% for m in metrics %}
          <tr>
            <td><strong>{{ m.model_name }}</strong></td>
            <td>{{ m.n_oos_samples }}</td>
            <td>{{ "%.3f"|format(m.mape_pct) }}%</td>
            <td>{{ "%.2f"|format(m.mae) }}</td>
            <td>{{ "%.2f"|format(m.rmse) }}</td>
            <td style="color:{{ 'var(--bull)' if m.directional_accuracy_pct > 51 else 'var(--text)' }}"><strong>{{ "%.2f"|format(m.directional_accuracy_pct) }}%</strong></td>
            <td>{{ "%+.4f"|format(m.spearman_ic) }}</td>
            <td>{{ "%+.4f"|format(m.strategy_hit_return_pct) }}%</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    <div class="table-wrap" style="padding:14px;">
      <div style="font-size:12px;color:var(--muted);text-transform:uppercase;margin-bottom:8px;">Global Standardized Feature Importance (Ridge)</div>
      {% for fname, fval in feature_importance[:10] %}
      <div style="display:flex;align-items:center;justify-content:space-between;margin:6px 0;font-size:12px;">
        <code>{{ fname }}</code>
        <div style="display:flex;align-items:center;gap:8px;">
          <div style="width:140px;height:7px;background:#0f172a;border-radius:99px;overflow:hidden;">
            <div style="height:100%;width:{{ (fval / max_feat * 100)|round(1) }}%;background:linear-gradient(90deg,var(--accent),var(--accent2));"></div>
          </div>
          <span style="width:52px;text-align:right;color:var(--muted);">{{ "%.4f"|format(fval) }}</span>
        </div>
      </div>
      {% endfor %}
    </div>
  </div>

  <div class="section-title">Apify Actors &amp; Pipeline Reproducibility Manifest</div>
  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th>Source Key</th>
          <th>Apify Actor ID</th>
          <th>Purpose</th>
        </tr>
      </thead>
      <tbody>
        {% for src, actor in actors.items() %}
        <tr>
          <td><strong>{{ src }}</strong></td>
          <td><code>{{ actor.actor_id }}</code></td>
          <td style="white-space:normal;">{{ actor.description }}</td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>

  <footer>
    <strong>Disclaimer:</strong> Research/assessment prototype for quantitative sentiment engineering. Out-of-sample
    walk-forward performance over a short 10-day window carries material variance and does not constitute investment advice.
    API credentials are never embedded in this report or repository.
  </footer>
</div>

<script>
const DATA = {{ data_json }};
let activeEx = "ALL";
let sortKey = "combined_sentiment";

function fmtPx(val, cur) {
  if (val === null || val === undefined) return "—";
  return cur === "KRW"
    ? "₩" + Math.round(val).toLocaleString("en-US")
    : "HK$" + Number(val).toFixed(2);
}

function makeSparkline(closes, pred, lo, hi, color) {
  if (!closes || closes.length < 2) return "";
  const w = 360, h = 72, pad = 6;
  const all = closes.concat([pred, lo, hi]);
  const minV = Math.min(...all), maxV = Math.max(...all);
  const span = Math.max(1e-6, maxV - minV);
  const xStep = (w - 48) / (closes.length - 1);
  const toY = v => h - pad - ((v - minV) / span) * (h - 2 * pad);
  const pts = closes.map((v, i) => `${(i * xStep).toFixed(1)},${toY(v).toFixed(1)}`).join(" ");
  const lastX = (closes.length - 1) * xStep;
  const lastY = toY(closes[closes.length - 1]);
  const nx = w - 8;
  const py = toY(pred), ly = toY(lo), hy = toY(hi);
  return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="72" style="display:block;background:#0f172a;border-radius:8px;border:1px solid #263554;">
    <polyline fill="none" stroke="${color}" stroke-width="2" points="${pts}" />
    <polygon points="${lastX},${lastY} ${nx},${hy} ${nx},${ly}" fill="rgba(245,158,11,0.22)" />
    <line x1="${lastX}" y1="${lastY}" x2="${nx}" y2="${py}" stroke="#f59e0b" stroke-width="2" stroke-dasharray="4 2" />
    <circle cx="${nx}" cy="${py}" r="3.5" fill="#f59e0b" />
  </svg>`;
}

function sortRows(rows) {
  return rows.slice().sort((a, b) => {
    const va = sortKey === "predicted_return_pct" ? a.prediction.predicted_return_pct : a[sortKey];
    const vb = sortKey === "predicted_return_pct" ? b.prediction.predicted_return_pct : b[sortKey];
    return vb - va;
  });
}

function render() {
  const filtered = DATA.filter(d => activeEx === "ALL" || d.exchange === activeEx);
  const rows = sortRows(filtered);
  const tbody = document.getElementById("leaderboardBody");
  tbody.innerHTML = rows.map((r, i) => {
    const sPct = Math.round((r.combined_sentiment + 1) * 50);
    const sColor = r.combined_sentiment >= 0.12 ? "#10b981" : (r.combined_sentiment <= -0.12 ? "#f43f5e" : "#f59e0b");
    const retSign = r.prediction.predicted_return_pct >= 0 ? "+" : "";
    const chgColor = r.change_10d_pct >= 0 ? "var(--bull)" : "var(--bear)";
    const prColor = r.prediction.predicted_return_pct >= 0 ? "var(--bull)" : "var(--bear)";
    return `<tr class="ticker-row" onclick="document.getElementById('card-${r.ticker}').scrollIntoView({behavior:'smooth',block:'center'})">
      <td>${i + 1}</td>
      <td><strong>${r.ticker}</strong><div class="mini-meta">${r.asset_name} (${r.local_name})</div></td>
      <td><code>${r.exchange}</code></td>
      <td>${fmtPx(r.current_price, r.currency)}</td>
      <td style="color:${chgColor}">${r.change_10d_pct >= 0 ? "+" : ""}${r.change_10d_pct.toFixed(2)}%</td>
      <td><strong>${r.social_mentions}</strong><div class="mini-meta">${Object.entries(r.source_breakdown).map(([k,v]) => k+":"+v).join(" · ")}</div></td>
      <td><span class="bar-bg"><span class="bar-fill" style="width:${sPct}%;background:${sColor};display:block;"></span></span><strong>${r.combined_sentiment >= 0 ? "+" : ""}${r.combined_sentiment.toFixed(2)}</strong></td>
      <td>${r.news_sentiment >= 0 ? "+" : ""}${r.news_sentiment.toFixed(2)}</td>
      <td><span class="badge ${r.direction}">${r.direction}</span></td>
      <td><span class="badge ${r.dominant_position}">${r.dominant_position}</span></td>
      <td>${r.euphoria_panic_index.toFixed(0)}/100</td>
      <td style="color:${prColor}"><strong>${fmtPx(r.prediction.predicted_close_n1, r.currency)}</strong> (${retSign}${r.prediction.predicted_return_pct.toFixed(2)}%)</td>
      <td class="mini-meta">${fmtPx(r.prediction.lower_90_pct_price, r.currency)} – ${fmtPx(r.prediction.upper_90_pct_price, r.currency)}</td>
    </tr>`;
  }).join("");

  const cardsEl = document.getElementById("cardsContainer");
  cardsEl.innerHTML = rows.map(r => {
    const color = r.direction === "BULLISH" ? "#10b981" : (r.direction === "BEARISH" ? "#f43f5e" : "#38bdf8");
    const retSign = r.prediction.predicted_return_pct >= 0 ? "+" : "";
    const supStr = (r.sr_levels.support_levels || []).map(x => fmtPx(x, r.currency)).join(" / ");
    const resStr = (r.sr_levels.resistance_levels || []).map(x => fmtPx(x, r.currency)).join(" / ");
    const crowdStr = r.sr_levels.crowd_target_median
      ? `${fmtPx(r.sr_levels.crowd_target_low, r.currency)} – ${fmtPx(r.sr_levels.crowd_target_high, r.currency)} (med ${fmtPx(r.sr_levels.crowd_target_median, r.currency)})`
      : "—";
    const cats = (r.top_catalysts || []).map(c => `<span class="chip">${c}</span>`).join("");
    const drivers = (r.prediction.top_feature_drivers || []).map(d => `<li><code>${d}</code></li>`).join("");
    return `<div class="card" id="card-${r.ticker}">
      <div class="card-head">
        <div>
          <div class="ticker-big">${r.ticker} <span style="font-weight:400;color:var(--muted);font-size:14px;">${r.asset_name} · ${r.local_name}</span></div>
          <div class="mini-meta">${r.exchange} · ${r.sector} · ${r.social_mentions} posts (${r.spam_filtered_count} spam dropped) · ${r.news_count} news</div>
        </div>
        <span class="badge ${r.direction}">${r.direction}</span>
      </div>
      ${makeSparkline(r.sparkline_closes, r.prediction.predicted_close_n1, r.prediction.lower_90_pct_price, r.prediction.upper_90_pct_price, color)}
      <div class="grid-2">
        <div class="stat-box">
          <div class="stat-label">Current → n+1 Forecast</div>
          <div class="stat-val">${fmtPx(r.current_price, r.currency)} → <span style="color:${r.prediction.predicted_return_pct >= 0 ? 'var(--bull)' : 'var(--bear)'}">${fmtPx(r.prediction.predicted_close_n1, r.currency)}</span></div>
          <div class="mini-meta">${retSign}${r.prediction.predicted_return_pct.toFixed(2)}% · ${r.prediction.prediction_horizon_label}</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Retail vs News &amp; Velocity</div>
          <div class="stat-val">Δ ${r.retail_news_divergence >= 0 ? "+" : ""}${r.retail_news_divergence.toFixed(2)}</div>
          <div class="mini-meta">Vel: ${r.sentiment_velocity >= 0 ? "+" : ""}${r.sentiment_velocity.toFixed(2)} · Buzz Z: ${r.buzz_zscore >= 0 ? "+" : ""}${r.buzz_zscore.toFixed(2)}</div>
        </div>
      </div>
      <div class="ladder">
        <div class="ladder-row"><span style="color:var(--bear);">Resistance (R)</span><strong>${resStr}</strong></div>
        <div class="ladder-row"><span style="color:var(--muted);">Pivot / RSI-14</span><span>${fmtPx(r.sr_levels.pivot, r.currency)} · RSI ${r.sr_levels.rsi_14.toFixed(1)}</span></div>
        <div class="ladder-row"><span style="color:var(--bull);">Support (S)</span><strong>${supStr}</strong></div>
        <div class="ladder-row"><span style="color:var(--accent);">Crowd Targets</span><span>${crowdStr}</span></div>
      </div>
      <div class="mini-meta">Top model drivers:<ul style="margin:4px 0 0 16px;padding:0;">${drivers}</ul></div>
      ${r.sample_bullish_post ? `<div class="quote bull"><strong>Bull:</strong> ${r.sample_bullish_post}</div>` : ""}
      ${r.sample_bearish_post ? `<div class="quote bear"><strong>Bear:</strong> ${r.sample_bearish_post}</div>` : ""}
      ${r.sample_news_headline ? `<div class="quote"><strong>News:</strong> ${r.sample_news_headline}</div>` : ""}
      <div>${cats}</div>
    </div>`;
  }).join("");
}

document.querySelectorAll("button.tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("button.tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeEx = btn.dataset.ex;
    render();
  });
});
document.getElementById("sortBy").addEventListener("change", e => {
  sortKey = e.target.value;
  render();
});
render();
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
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload: List[Dict[str, Any]] = []
    for s in summaries:
        d = s.model_dump(mode="json")
        closes = [round(b.close, 2) for b in prices_by_ticker.get(s.ticker, [])[-45:]]
        d["sparkline_closes"] = closes
        payload.append(d)

    best_m = max(metrics[1:], key=lambda m: (m.directional_accuracy_pct, -m.mape_pct)) if len(metrics) > 1 else metrics[0]
    max_feat = max((v for _, v in feature_importance[:10]), default=1.0) or 1.0

    html = _HTML_TEMPLATE.render(
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        lookback_days=lookback_days,
        is_demo=is_demo,
        summaries=summaries,
        total_posts=sum(s.social_mentions for s in summaries),
        total_spam=sum(s.spam_filtered_count for s in summaries),
        total_news=sum(s.news_count for s in summaries),
        best_metrics=best_m,
        metrics=metrics,
        feature_importance=feature_importance,
        max_feat=max_feat,
        actors=actors,
        horizon_note=horizon_note,
        data_json=json.dumps(payload, ensure_ascii=False),
    )
    output_path.write_text(html, encoding="utf-8")
    return output_path

"""Self-contained NextAdmin-inspired crisp light-mode interactive HTML dashboard."""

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
<title>Stocks — HengSeng &amp; KRX Sentiment Agent</title>
<style>
  :root {
    --sidebar-bg: #f3f4f6;
    --canvas-bg: #f8f9fb;
    --card-bg: #ffffff;
    --hover-bg: #f9fafb;
    --active-nav: #e9eaee;
    --chip-bg: #f3f4f6;
    --border: #e5e7eb;
    --border-soft: #f0f1f4;
    --text: #111827;
    --text-secondary: #4b5563;
    --muted: #6b7280;
    --dim: #9ca3af;
    --primary: #5750f1;
    --primary-hover: #4840dc;
    --primary-soft: rgba(87, 80, 241, 0.10);
    --bull: #10b981;
    --bull-text: #059669;
    --bull-bg: #ecfdf5;
    --bear: #ef4444;
    --bear-text: #dc2626;
    --bear-bg: #fef2f2;
    --neu: #f59e0b;
    --neu-text: #d97706;
    --neu-bg: #fffbeb;
    --shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
    --grid-line: #f1f5f9;
  }
  body.dark {
    --sidebar-bg: #0f172a;
    --canvas-bg: #090e1a;
    --card-bg: #131c31;
    --hover-bg: #19243d;
    --active-nav: #1e293b;
    --chip-bg: #1e293b;
    --border: #25344f;
    --border-soft: #1d2940;
    --text: #f1f5f9;
    --text-secondary: #cbd5e1;
    --muted: #94a3b8;
    --dim: #64748b;
    --primary: #7c75ff;
    --primary-hover: #6c63ff;
    --primary-soft: rgba(124, 117, 255, 0.16);
    --bull-bg: rgba(16, 185, 129, 0.15);
    --bull-text: #34d399;
    --bear-bg: rgba(239, 68, 68, 0.15);
    --bear-text: #f87171;
    --neu-bg: rgba(245, 158, 11, 0.15);
    --neu-text: #fbbf24;
    --shadow: 0 1px 3px rgba(0, 0, 0, 0.35);
    --grid-line: #1e293b;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; overflow-x: hidden; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    background: var(--canvas-bg); color: var(--text); font-size: 13.5px; line-height: 1.45;
    -webkit-font-smoothing: antialiased;
  }
  .app { display: grid; grid-template-columns: 242px minmax(0, 1fr); min-height: 100vh; }

  /* SIDEBAR */
  aside.sidebar {
    background: var(--sidebar-bg); border-right: 1px solid var(--border);
    padding: 20px 14px 18px; position: sticky; top: 0; height: 100vh; overflow-y: auto;
    display: flex; flex-direction: column; gap: 18px;
  }
  .brand { display: flex; align-items: center; justify-content: space-between; padding: 0 6px; }
  .brand-left { display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 17px; letter-spacing: -0.02em; }
  .brand-logo {
    width: 30px; height: 30px; border-radius: 8px; background: var(--primary);
    display: inline-flex; align-items: center; justify-content: center; color: #fff; flex-shrink: 0;
  }
  .nav-group-title {
    font-size: 10.5px; font-weight: 600; color: var(--dim); text-transform: uppercase;
    letter-spacing: 0.06em; padding: 0 10px; margin-bottom: 6px;
  }
  .nav-list { display: flex; flex-direction: column; gap: 2px; }
  .nav-item {
    display: flex; align-items: center; gap: 10px; padding: 9px 12px; border-radius: 9px;
    color: var(--text-secondary); font-size: 13px; font-weight: 500; text-decoration: none;
    cursor: pointer; transition: background .12s, color .12s; border: none; background: transparent; width: 100%; text-align: left;
  }
  .nav-item:hover { background: rgba(17,24,39,0.04); color: var(--text); }
  body.dark .nav-item:hover { background: rgba(255,255,255,0.05); }
  .nav-item.active { background: var(--active-nav); color: var(--text); font-weight: 600; }
  .nav-item svg { width: 16px; height: 16px; opacity: 0.78; flex-shrink: 0; }
  .nav-item.active svg { opacity: 1; color: var(--text); }
  .nav-sub { padding-left: 36px; font-size: 12.5px; }

  .sidebar-card {
    margin-top: auto; background: var(--card-bg); border: 1px solid var(--border);
    border-radius: 14px; padding: 14px; box-shadow: var(--shadow);
  }
  .sidebar-card h4 { margin: 0 0 4px; font-size: 13px; font-weight: 700; }
  .sidebar-card p { margin: 0 0 11px; font-size: 11.5px; color: var(--muted); line-height: 1.4; }
  .btn-primary {
    background: var(--primary); color: #fff; border: none; border-radius: 9px;
    padding: 9px 12px; font-size: 12.5px; font-weight: 600; cursor: pointer; width: 100%;
    transition: background .15s;
  }
  .btn-primary:hover { background: var(--primary-hover); }
  .btn-outline {
    background: var(--card-bg); color: var(--text); border: 1px solid var(--border);
    border-radius: 9px; padding: 7px 12px; font-size: 12px; font-weight: 600; cursor: pointer;
    transition: border-color .15s, background .15s; white-space: nowrap;
  }
  .btn-outline:hover { background: var(--hover-bg); border-color: #cbd5e1; }

  /* RIGHT SHELL */
  .main-shell { display: flex; flex-direction: column; min-width: 0; }
  header.topbar {
    height: 66px; background: var(--card-bg); border-bottom: 1px solid var(--border);
    padding: 0 28px; display: flex; align-items: center; justify-content: space-between; gap: 16px;
    position: sticky; top: 0; z-index: 40;
  }
  .search-wrap {
    position: relative; width: 320px; max-width: 100%; display: flex; align-items: center;
  }
  .search-wrap svg { position: absolute; left: 12px; width: 15px; height: 15px; color: var(--muted); pointer-events: none; }
  .search-wrap input {
    width: 100%; background: var(--card-bg); border: 1px solid var(--border); border-radius: 10px;
    padding: 8px 46px 8px 36px; font-size: 12.5px; color: var(--text); outline: none;
  }
  .search-wrap input:focus { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-soft); }
  .kbd {
    position: absolute; right: 10px; font-size: 10px; color: var(--muted); background: var(--chip-bg);
    border: 1px solid var(--border); border-radius: 5px; padding: 1px 5px; font-family: ui-monospace, monospace;
  }
  .topbar-right { display: flex; align-items: center; gap: 10px; }
  .seg-inline {
    display: inline-flex; background: var(--chip-bg); padding: 3px; border-radius: 9px; border: 1px solid var(--border);
  }
  .seg-inline button {
    border: none; background: transparent; color: var(--muted); font-size: 11.5px; font-weight: 600;
    padding: 5px 11px; border-radius: 7px; cursor: pointer; white-space: nowrap;
  }
  .seg-inline button.active { background: var(--card-bg); color: var(--text); box-shadow: var(--shadow); }
  .icon-btn {
    width: 34px; height: 34px; border-radius: 50%; border: 1px solid var(--border);
    background: var(--card-bg); color: var(--text-secondary); cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center;
  }
  .icon-btn:hover { background: var(--hover-bg); }
  .user-pill { display: flex; align-items: center; gap: 8px; padding-left: 6px; font-size: 12.5px; font-weight: 600; }
  .avatar {
    width: 32px; height: 32px; border-radius: 50%; background: linear-gradient(135deg, #5750f1, #818cf8);
    color: #fff; font-weight: 700; font-size: 11.5px; display: inline-flex; align-items: center; justify-content: center;
  }

  /* CONTENT */
  main.content { padding: 24px 28px 48px; max-width: 1400px; width: 100%; margin: 0 auto; display: flex; flex-direction: column; gap: 18px; }
  .page-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 12px; }
  .page-head h1 { margin: 0; font-size: 24px; font-weight: 800; letter-spacing: -0.025em; }
  .page-head .subtitle { color: var(--muted); font-size: 13px; margin-top: 3px; }
  .mode-badge {
    display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px; border-radius: 999px; font-size: 11px; font-weight: 700;
    background: {{ '#fffbeb' if is_demo else '#ecfdf5' }}; color: {{ '#b45309' if is_demo else '#047857' }};
    border: 1px solid {{ '#fde68a' if is_demo else '#a7f3d0' }};
  }
  body.dark .mode-badge {
    background: {{ 'rgba(245,158,11,0.16)' if is_demo else 'rgba(16,185,129,0.16)' }};
    color: {{ '#fbbf24' if is_demo else '#34d399' }};
    border-color: {{ 'rgba(245,158,11,0.35)' if is_demo else 'rgba(16,185,129,0.35)' }};
  }

  /* FILTER STRIP */
  .filter-bar {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px; padding: 10px 16px;
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    box-shadow: var(--shadow);
  }
  .pill-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .src-pill {
    padding: 5px 11px; border-radius: 999px; font-size: 11.5px; font-weight: 500;
    background: var(--chip-bg); color: var(--muted); border: 1px solid transparent; cursor: pointer;
    transition: all .12s; white-space: nowrap;
  }
  .src-pill.active { background: var(--primary-soft); color: var(--primary); border-color: rgba(87,80,241,0.28); font-weight: 600; }
  .filter-right { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
  select.clean-sel {
    background: var(--card-bg); border: 1px solid var(--border); color: var(--text);
    border-radius: 8px; padding: 6px 10px; font-size: 12px; font-weight: 500; cursor: pointer;
  }
  .date-slider-wrap { display: inline-flex; align-items: center; gap: 8px; font-size: 11.5px; color: var(--muted); }
  .date-slider-wrap input[type=range] { width: 82px; accent-color: var(--primary); cursor: pointer; }
  .date-tag { font-family: ui-monospace, monospace; font-size: 11px; color: var(--text); font-weight: 600; }

  /* TICKER STRIP */
  .ticker-strip {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px; padding: 12px 16px;
    display: flex; gap: 22px; overflow-x: auto; align-items: center; box-shadow: var(--shadow);
  }
  .ticker-strip::-webkit-scrollbar { height: 4px; }
  .ticker-strip::-webkit-scrollbar-thumb { background: var(--border); border-radius: 99px; }
  .tk-chip {
    display: inline-flex; align-items: center; gap: 9px; cursor: pointer; flex-shrink: 0;
    padding: 4px 8px; border-radius: 10px; transition: background .12s; border: 1px solid transparent;
  }
  .tk-chip:hover { background: var(--hover-bg); }
  .tk-chip.active { background: var(--primary-soft); border-color: rgba(87,80,241,0.25); }
  .mono-icon {
    width: 28px; height: 28px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center;
    color: #fff; font-weight: 800; font-size: 11px; flex-shrink: 0; letter-spacing: -0.02em;
  }
  .mono-icon.lg { width: 34px; height: 34px; font-size: 12px; }
  .tk-sym { font-weight: 700; font-size: 12.5px; }
  .tk-px { font-size: 12.5px; color: var(--text-secondary); font-weight: 500; }
  .pos-txt { color: var(--bull-text); font-weight: 600; font-size: 12px; }
  .neg-txt { color: var(--bear-text); font-weight: 600; font-size: 12px; }
  .neu-txt { color: var(--neu-text); font-weight: 600; font-size: 12px; }

  /* CARDS & GRIDS */
  .card {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 16px; padding: 18px 20px;
    box-shadow: var(--shadow); min-width: 0;
  }
  .card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 14px; }
  .card-title { font-size: 14.5px; font-weight: 700; color: var(--text); margin: 0; }
  .card-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .hero-grid { display: grid; grid-template-columns: minmax(0, 2.05fr) minmax(0, 1fr); gap: 18px; }
  .mid-grid { display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: 18px; align-items: start; }
  .grid-2 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 18px; }
  #secMarket th, #secMarket td { padding: 10px 8px; }
  #secMarket table { font-size: 12px; }
  .kpi-row { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; }
  .kpi-card {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px; padding: 15px 16px;
    box-shadow: var(--shadow);
  }
  .kpi-lbl { font-size: 11.5px; color: var(--muted); font-weight: 500; }
  .kpi-val { font-size: 21px; font-weight: 800; letter-spacing: -0.025em; margin-top: 4px; }
  .kpi-sub { font-size: 11.5px; color: var(--muted); margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

  .hero-price { font-size: 30px; font-weight: 800; letter-spacing: -0.03em; margin: 4px 0 3px; }
  .hero-delta { font-size: 12.5px; font-weight: 600; display: flex; align-items: center; gap: 6px; }
  .tab-pills {
    display: inline-flex; background: var(--chip-bg); padding: 3px; border-radius: 9px; gap: 2px; flex-shrink: 0;
  }
  .tab-pills button {
    border: none; background: transparent; color: var(--muted); padding: 5px 10px; border-radius: 7px;
    font-size: 11.5px; font-weight: 600; cursor: pointer; white-space: nowrap;
  }
  .tab-pills button.active { background: var(--card-bg); color: var(--text); box-shadow: var(--shadow); }

  /* WATCHLIST */
  .watch-list { display: flex; flex-direction: column; gap: 4px; }
  .watch-item {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 10px 10px; border-radius: 11px; cursor: pointer; transition: background .12s;
  }
  .watch-item:hover { background: var(--hover-bg); }
  .watch-item.active { background: var(--primary-soft); }
  .watch-left { display: flex; align-items: center; gap: 11px; min-width: 0; }
  .watch-name { font-size: 11.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 140px; }
  .watch-right { text-align: right; flex-shrink: 0; }

  /* SIGNAL PULSE (matches "Exchange stock" card) */
  .pulse-item { padding: 12px 0; border-bottom: 1px solid var(--border-soft); }
  .pulse-item:last-child { border-bottom: none; padding-bottom: 0; }
  .pulse-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 10px; }
  .pulse-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }

  /* TABLE */
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th {
    text-align: left; font-size: 11px; font-weight: 600; color: var(--muted);
    padding: 10px 12px; border-bottom: 1px solid var(--border); cursor: pointer; user-select: none; white-space: nowrap;
  }
  th:hover { color: var(--text); }
  td { padding: 12px 12px; border-bottom: 1px solid var(--border-soft); vertical-align: middle; white-space: nowrap; }
  tr:last-child td { border-bottom: none; }
  tr.row-click { cursor: pointer; transition: background .12s; }
  tr.row-click:hover { background: var(--hover-bg); }
  tr.row-selected { background: var(--primary-soft); }

  .badge {
    display: inline-flex; align-items: center; padding: 3px 9px; border-radius: 999px;
    font-size: 10.5px; font-weight: 700; letter-spacing: 0.02em;
  }
  .BULLISH, .LONG { background: var(--bull-bg); color: var(--bull-text); }
  .BEARISH, .SHORT { background: var(--bear-bg); color: var(--bear-text); }
  .NEUTRAL, .HOLD, .FLAT, .UNKNOWN { background: var(--neu-bg); color: var(--neu-text); }

  /* DRIVERS */
  .driver-list { display: flex; flex-direction: column; gap: 10px; max-height: 360px; overflow-y: auto; padding-right: 4px; }
  .driver-item {
    background: var(--hover-bg); border: 1px solid var(--border); border-left: 3px solid var(--primary);
    border-radius: 10px; padding: 10px 12px; font-size: 12.5px;
  }
  .driver-item.BULLISH { border-left-color: var(--bull); }
  .driver-item.BEARISH { border-left-color: var(--bear); }
  .driver-item.NEUTRAL { border-left-color: var(--neu); }
  .driver-meta { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px; font-size: 11px; color: var(--muted); margin-top: 6px; }
  .driver-item a { color: var(--text); text-decoration: none; font-weight: 600; }
  .driver-item a:hover { color: var(--primary); text-decoration: underline; }

  #tooltip {
    position: fixed; pointer-events: none; z-index: 9999; display: none;
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 12px;
    padding: 12px 14px; font-size: 11.5px; color: var(--text); width: 304px;
    box-shadow: 0 14px 36px rgba(15, 23, 42, 0.14), 0 2px 6px rgba(15, 23, 42, 0.06);
    backdrop-filter: blur(8px);
    transition: opacity .12s ease;
  }
  .tip-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 7px; }
  .tip-title { font-weight: 700; font-size: 12.5px; }
  .tip-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 12px; font-size: 11px; color: var(--muted); }
  .tip-grid b { display: block; color: var(--text); font-size: 11.5px; margin-top: 1px; white-space: nowrap; }
  .tip-foot { margin-top: 9px; padding-top: 7px; border-top: 1px solid var(--border-soft); font-size: 10.5px; color: var(--primary); font-weight: 600; display: flex; justify-content: space-between; gap: 10px; white-space: nowrap; }
  .page-view { display: none; flex-direction: column; gap: 18px; }
  .page-view.active { display: flex; animation: fadeUp .18s ease; }
  @keyframes fadeUp { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
  .dd-bar {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px; padding: 14px 18px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
    box-shadow: var(--shadow);
  }
  .dd-metrics { display: flex; flex-wrap: wrap; gap: 16px; }
  .dd-m { font-size: 11px; color: var(--muted); }
  .dd-m strong { display: block; color: var(--text); font-size: 14px; margin-top: 1px; }
  .info-dot {
    display: inline-flex; width: 15px; height: 15px; border-radius: 50%;
    border: 1px solid var(--border); color: var(--dim); font-size: 9.5px; font-weight: 700;
    align-items: center; justify-content: center; cursor: help; margin-left: 5px;
  }
  .info-dot:hover { border-color: var(--primary); color: var(--primary); }
  footer.footer {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: 16px; padding: 18px 20px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 14px;
    box-shadow: var(--shadow);
  }
  .sync-grid { display: flex; flex-wrap: wrap; gap: 20px; font-size: 11.5px; color: var(--muted); }
  .sync-grid strong { display: block; color: var(--text); font-family: ui-monospace, monospace; font-size: 11.5px; margin-top: 2px; }
  .export-btns { display: flex; gap: 8px; flex-wrap: wrap; }
  .export-btns button { width: auto; }
  code { background: var(--chip-bg); padding: 2px 6px; border-radius: 5px; font-size: 11px; color: var(--primary); }

  @media (max-width: 1160px) {
    .app { grid-template-columns: 1fr; }
    aside.sidebar { position: static; height: auto; border-right: none; border-bottom: 1px solid var(--border); }
    .hero-grid, .mid-grid, .grid-2 { grid-template-columns: 1fr; }
    .kpi-row { grid-template-columns: repeat(2, 1fr); }
  }
  @media print {
    aside.sidebar, header.topbar, .filter-bar, .export-btns, .tab-pills, #tooltip { display: none !important; }
    .app { grid-template-columns: 1fr; }
    .page-view { display: flex !important; }
    .card, .kpi-card, footer.footer { box-shadow: none; break-inside: avoid; }
  }
</style>
</head>
<body>
<div id="tooltip"></div>
<div class="app">
  <!-- LEFT SIDEBAR -->
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-left">
        <span class="brand-logo">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M12 2L2 12l10 10 10-10L12 2z"/></svg>
        </span>
        <span>CrowdPulse</span>
      </div>
      <span class="mode-badge" style="padding:2px 7px;font-size:9.5px;">{{ 'DEMO' if is_demo else 'LIVE' }}</span>
    </div>

    <div>
      <div class="nav-group-title">Main Menu</div>
      <nav class="nav-list">
        <button class="nav-item active" data-page="overview">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>
          Overview
        </button>
        <button class="nav-item" data-page="market">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3v18h18"/><path d="M7 14l4-4 4 3 5-6"/></svg>
          Market Overview
        </button>
        <button class="nav-item" data-page="compare">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="14" r="4"/><circle cx="16" cy="8" r="3"/><circle cx="17" cy="17" r="2.5"/></svg>
          Buzz vs Sentiment
        </button>
        <button class="nav-item" data-page="deepdive">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/></svg>
          Ticker Deep Dive
        </button>
        <button class="nav-item" data-page="validation">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>
          Model Validation
        </button>
        <button class="nav-item" data-page="macro">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>
          Macro &amp; Events
        </button>
      </nav>
    </div>

    <div>
      <div class="nav-group-title">Data Sources</div>
      <div style="padding:0 10px;display:flex;flex-direction:column;gap:6px;font-size:11.5px;color:var(--muted);">
        {% for src, actor in actors.items() %}
        <div style="display:flex;justify-content:space-between;gap:6px;">
          <span style="color:var(--text-secondary);font-weight:500;">{{ src }}</span>
          <span title="{{ actor.actor_id }}" style="font-family:ui-monospace,monospace;font-size:10px;">{{ actor.actor_id.split('/')[-1] }}</span>
        </div>
        {% endfor %}
      </div>
    </div>

    <div class="sidebar-card">
      <h4>Export Report</h4>
      <p>Download the filtered HKEX &amp; KRX summary table or a standalone HTML snapshot.</p>
      <button class="btn-primary" id="sidebarCsvBtn">Download CSV</button>
    </div>
  </aside>

  <!-- RIGHT SHELL -->
  <div class="main-shell">
    <header class="topbar">
      <div class="search-wrap">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/></svg>
        <input type="text" id="searchInput" placeholder="Search tickers or assets..." />
        <span class="kbd">⌘ K</span>
      </div>
      <div class="topbar-right">
        <select id="langSelect" class="clean-sel" title="Translate social posts & news" style="font-size:11.5px;padding:5px 9px;border-radius:9px;">
          <option value="en" selected>&#127760; English</option>
          <option value="orig">Original</option>
          <option value="hi">हिन्दी (Hindi)</option>
          <option value="zh-TW">中文 (繁體)</option>
          <option value="zh-CN">中文 (简体)</option>
          <option value="ko">한국어 (Korean)</option>
          <option value="ja">日本語 (Japanese)</option>
          <option value="es">Español</option>
          <option value="fr">Français</option>
          <option value="de">Deutsch</option>
          <option value="ar">العربية</option>
        </select>
        <div class="seg-inline" id="exSelector">
          <button class="active" data-ex="ALL">All</button>
          <button data-ex="HKEX">HKEX</button>
          <button data-ex="KRX">KRX</button>
        </div>
        <button class="icon-btn" id="themeToggle" title="Toggle light / dark mode">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        </button>
        <div class="user-pill">
          <span class="avatar">TJ</span>
          <span>Tarun Jain</span>
        </div>
      </div>
    </header>

    <main class="content" id="secOverview">
      <!-- PAGE HEAD -->
      <div class="page-head">
        <div>
          <h1 id="pageTitle">Stocks</h1>
          <div class="subtitle" id="pageSubtitle">Monitor HKEX &amp; KRX social sentiment, Exa news flow, and <code>n+1</code> forecasts effortlessly.</div>
        </div>
        <span class="mode-badge">{{ 'Offline Demo · Synthetic Data' if is_demo else 'Live Apify + Exa Data' }}</span>
      </div>

      <!-- COMPACT GLOBAL FILTERS -->
      <div class="filter-bar">
        <div class="pill-row" id="sourcePills"></div>
        <div class="filter-right">
          <select id="tickerSelect" class="clean-sel" title="Drill into ticker"></select>
          <select id="sortSelect" class="clean-sel" title="Sort tickers">
            <option value="social_mentions">Sort: Mentions</option>
            <option value="weighted_sentiment">Sort: Sentiment</option>
            <option value="predicted_direction">Sort: Direction</option>
            <option value="predicted_return_pct">Sort: n+1 Return %</option>
          </select>
          <div class="date-slider-wrap">
            <span class="date-tag" id="dateStartLbl">—</span>
            <input type="range" id="dateStart" min="0" max="0" value="0" />
            <span style="color:var(--dim);font-size:11px;">&rarr;</span>
            <input type="range" id="dateEnd" min="0" max="0" value="0" />
            <span class="date-tag" id="dateEndLbl">—</span>
          </div>
        </div>
      </div>

      <!-- HORIZONTAL TICKER STRIP (Always accessible at top of every page) -->
      <div class="ticker-strip" id="tickerStrip"></div>

      <!-- PAGE 1: OVERVIEW -->
      <div class="page-view active" id="page-overview">
        <section class="hero-grid">
          <div class="card">
            <div class="card-head">
              <div>
                <div class="card-sub" id="heroLabel">Asset Performance &amp; Sentiment</div>
                <div class="hero-price" id="heroPrice">—</div>
                <div class="hero-delta" id="heroDelta">—</div>
              </div>
              <div class="tab-pills" id="priceModeToggle">
                <button class="active" data-mode="line">Line</button>
                <button data-mode="candle">Candles</button>
                <button data-mode="sent">Sent Bars</button>
                <button data-mode="smc">SMC</button>
              </div>
            </div>
            <div id="overlayChart"></div>
          </div>

          <div class="card" style="display:flex;flex-direction:column;">
            <div class="card-head" style="margin-bottom:8px;">
              <div>
                <h3 class="card-title">Watchlist</h3>
                <div class="card-sub">Hover any stock for quick preview</div>
              </div>
              <span style="color:var(--muted);font-size:12px;" id="watchCount">5 assets</span>
            </div>
            <div class="watch-list" id="watchList"></div>
            <button class="btn-outline" style="margin-top:auto;width:100%;" id="jumpMarketBtn">Open Market Overview &rarr;</button>
          </div>
        </section>

        <section class="kpi-row" id="kpiRow"></section>
      </div>

      <!-- PAGE 2: MARKET OVERVIEW -->
      <div class="page-view" id="page-market">
        <section class="mid-grid" id="secMarket">
          <div class="card">
            <div class="card-head" style="margin-bottom:10px;">
              <h3 class="card-title">Signal Pulse</h3>
              <div class="tab-pills" id="pulseTabs">
                <button class="active" data-pulse="trending">Trending</button>
                <button data-pulse="gainer">Bullish</button>
                <button data-pulse="loser">Bearish</button>
              </div>
            </div>
            <div id="pulseList"></div>
          </div>

          <div class="card">
            <div class="card-head">
              <div>
                <h3 class="card-title">Market Overview</h3>
                <div class="card-sub">Hover any row for details &middot; Click to open Ticker Deep Dive</div>
              </div>
              <button class="btn-outline" id="tableCsvBtn">Export CSV &nearr;</button>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th data-sort="ticker">Symbol</th>
                    <th>Trend (10D)</th>
                    <th data-sort="predicted_return_pct">Price &rarr; n+1</th>
                    <th data-sort="social_mentions">Mentions</th>
                    <th data-sort="weighted_sentiment">Sentiment</th>
                    <th>S1 / R1</th>
                    <th data-sort="predicted_direction">Position</th>
                  </tr>
                </thead>
                <tbody id="summaryTableBody"></tbody>
              </table>
            </div>
          </div>
        </section>
      </div>

      <!-- PAGE 3: CROSS-TICKER COMPARISONS -->
      <div class="page-view" id="page-compare">
        <div class="grid-2">
          <div class="card">
            <div class="card-head" style="margin-bottom:8px;">
              <h3 class="card-title">Social Mention Volume <span class="info-dot" data-info="Total deduplicated, spam-filtered posts across Apify sources in the selected UTC date window.">?</span></h3>
              <span class="card-sub" id="volChartScope"></span>
            </div>
            <div id="mentionBarChart"></div>
          </div>
          <div class="card">
            <div class="card-head" style="margin-bottom:8px;">
              <h3 class="card-title">Weighted Sentiment Ranking <span class="info-dot" data-info="72% engagement-weighted social sentiment + 28% Exa news sentiment, scaled from -1 (bearish) to +1 (bullish).">?</span></h3>
              <span class="card-sub" id="sentChartScope"></span>
            </div>
            <div id="sentimentBarChart"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h3 class="card-title">Buzz vs. Sentiment Bubble Chart <span class="info-dot" data-info="Top-right = High-Conviction Bullish (lots of buzz + positive mood). Bottom-right = High-Conviction Bearish. Bubble size = total engagement.">?</span></h3>
              <div class="card-sub">Hover any bubble for quick summary &middot; Click to open Ticker Deep Dive</div>
            </div>
            <div style="display:flex;gap:12px;font-size:11.5px;font-weight:600;">
              <span style="color:var(--bull-text);">&#9679; Bullish</span>
              <span style="color:var(--neu-text);">&#9679; Neutral</span>
              <span style="color:var(--bear-text);">&#9679; Bearish</span>
            </div>
          </div>
          <div id="bubbleChart"></div>
        </div>
      </div>

      <!-- PAGE 4: SINGLE-TICKER DEEP DIVE -->
      <div class="page-view" id="page-deepdive">
        <div class="dd-bar" id="ddHeroBar"></div>
        <div class="card" id="smcCard">
          <div class="card-head" style="margin-bottom:10px;">
            <div>
              <h3 class="card-title" id="smcTitle">Smart Money Structure (SMC)</h3>
              <div class="card-sub">Institutional Order Blocks, Fair Value Gaps, BOS/CHoCH &amp; liquidity pools</div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;" id="smcBadges"></div>
          </div>
          <div id="smcBody"></div>
        </div>
        <div class="grid-2">
          <div class="card">
            <div class="card-head">
              <div>
                <h3 class="card-title" id="ddDivTitle">Source Divergence Breakdown</h3>
                <div class="card-sub">Retail social platforms vs. Exa financial news</div>
              </div>
              <span id="divBadge"></span>
            </div>
            <div id="sourceDivergenceChart"></div>
          </div>

          <div class="card">
            <div class="card-head" style="margin-bottom:10px;">
              <div>
                <h3 class="card-title" id="ddDriverTitle">Top Signal Drivers</h3>
                <div class="card-sub">Highest-engagement posts &amp; most relevant Exa news</div>
              </div>
              <div class="tab-pills" id="driverTabs">
                <button class="active" data-drv="social">Social Posts</button>
                <button data-drv="news">Exa News</button>
              </div>
            </div>
            <div class="driver-list" id="driversList"></div>
          </div>
        </div>
      </div>

      <!-- PAGE 5: MODEL PERFORMANCE & VALIDATION -->
      <div class="page-view" id="page-validation">
        <section style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;" id="btKpiRow"></section>
        <div class="grid-2">
          <div class="card">
            <div class="card-head">
              <div>
                <h3 class="card-title">Cost-Aware Equity Curve (OOS)</h3>
                <div class="card-sub">Net after HKEX 18 bps / KRX 22 bps fees vs. Gross &amp; Buy &amp; Hold</div>
              </div>
              <span id="btVerdictBadge"></span>
            </div>
            <div id="equityCurveChart"></div>
          </div>
          <div class="card">
            <div class="card-head">
              <div>
                <h3 class="card-title">Fee Sensitivity &amp; Bootstrap 95% CI</h3>
                <div class="card-sub">Moving-block bootstrap overfitting check (1,000 resamples)</div>
              </div>
            </div>
            <div id="feeSensitivityChart"></div>
          </div>
        </div>
        <div class="grid-2">
          <div class="card">
            <div class="card-head">
              <div>
                <h3 class="card-title">Baseline Comparison (Walk-Forward CV)</h3>
                <div class="card-sub">ML models vs. Naive random walk (P<sub>n+1</sub> = P<sub>n</sub>)</div>
              </div>
            </div>
            <div id="baselineChart"></div>
          </div>
          <div class="card">
            <div class="card-head">
              <div>
                <h3 class="card-title">Actual vs. Predicted (Out-of-Sample)</h3>
                <div class="card-sub">Strict UTC embargo — zero look-ahead leakage</div>
              </div>
              <div class="tab-pills" id="oosModeToggle">
                <button class="active" data-mode="series">Series</button>
                <button data-mode="scatter">Parity</button>
              </div>
            </div>
            <div id="actualVsPredChart"></div>
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <div>
              <h3 class="card-title">Per-Ticker Validation Scorecard</h3>
              <div class="card-sub">{{ horizon_note }}</div>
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
                  <th>Naive Acc %</th>
                  <th>ML Acc %</th>
                  <th>&Delta; vs Naive</th>
                  <th>Spearman IC</th>
                </tr>
              </thead>
              <tbody id="oosScorecardBody"></tbody>
            </table>
          </div>
        </div>

        <footer class="footer">
          <div>
            <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.05em;color:var(--primary);margin-bottom:6px;">Last Sync Timestamps (UTC)</div>
            <div class="sync-grid">
              <div>Apify Social<strong>{{ sync_meta.apify_last_post_utc[:19].replace('T', ' ') }}Z</strong></div>
              <div>Exa / Tavily News<strong>{{ sync_meta.news_last_item_utc[:19].replace('T', ' ') }}Z</strong></div>
              <div>Price Bars<strong>{{ sync_meta.price_last_bar_utc[:19].replace('T', ' ') }}Z</strong></div>
              <div>Generated<strong>{{ generated_at }}Z</strong></div>
            </div>
          </div>
          <div class="export-btns">
            <button class="btn-primary" id="exportCsvBtn">Download CSV</button>
            <button class="btn-outline" id="exportHtmlBtn">Export HTML</button>
            <button class="btn-outline" id="printPdfBtn">Print / PDF</button>
          </div>
        </footer>
      </div>

      <!-- PAGE 6: MACRO, GEOPOLITICS & EVENTS -->
      <div class="page-view" id="page-macro">
        <div class="card" id="macroRegimeCard"></div>
        <section style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;" id="crossAssetGrid"></section>
        <div class="card">
          <div class="card-head">
            <div>
              <h3 class="card-title">Country Exposure &amp; Macro Vulnerability Matrix</h3>
              <div class="card-sub">Approximate annual-report revenue split (%) &middot; Combines global regime, tariff/FX exposure &amp; detected event shocks</div>
            </div>
            <div style="display:flex;gap:12px;font-size:11px;font-weight:600;color:var(--muted);">
              <span><span style="display:inline-block;width:9px;height:9px;border-radius:2px;background:#ef4444;margin-right:4px;"></span>China/HK</span>
              <span><span style="display:inline-block;width:9px;height:9px;border-radius:2px;background:#5750f1;margin-right:4px;"></span>US</span>
              <span><span style="display:inline-block;width:9px;height:9px;border-radius:2px;background:#10b981;margin-right:4px;"></span>Korea</span>
              <span><span style="display:inline-block;width:9px;height:9px;border-radius:2px;background:#94a3b8;margin-right:4px;"></span>Rest of World</span>
            </div>
          </div>
          <div id="geoMatrixBody"></div>
        </div>
        <div class="card">
          <div class="card-head" style="flex-wrap:wrap;gap:10px;">
            <div>
              <h3 class="card-title">Global Macro, Geopolitics &amp; Corporate Event Feed</h3>
              <div class="card-sub">Signed directional inference (-1 bearish to +1 bullish) &amp; severity (1–5) from live news + social posts</div>
            </div>
            <div class="pill-row" id="eventFilterPills"></div>
          </div>
          <div class="driver-list" style="max-height:460px;" id="macroEventsList"></div>
        </div>
      </div>
    </main>
  </div>
</div>

<script>
const SUMMARIES = {{ summaries_json }};
const DETAILS = {{ details_json }};
const GLOBAL_METRICS = {{ metrics_json }};
const BACKTEST = {{ backtest_json }};
const MACRO = {{ macro_json }};
const SYNC_META = {{ sync_json }};
const ALL_DATES = {{ dates_json }};

const SRC_LABELS = {
  lihkg: "LIHKG",
  aastocks: "AAStocks",
  naver_finance: "Naver",
  daum_finance: "Daum",
  telegram: "Telegram",
  exa_news: "Exa News"
};
const BRAND_COLORS = {
  "0700.HK": "#10b981",
  "9988.HK": "#f97316",
  "3690.HK": "#eab308",
  "1810.HK": "#fb923c",
  "0005.HK": "#dc2626",
  "005930.KS": "#2563eb",
  "000660.KS": "#ef4444",
  "035420.KS": "#16a34a",
  "005380.KS": "#1e3a8a",
  "373220.KS": "#7c3aed"
};

const PAGE_META = {
  overview: { title: "Stocks", sub: "Monitor HKEX &amp; KRX social sentiment, Exa news flow, and <code>n+1</code> forecasts effortlessly." },
  market: { title: "Market Overview", sub: "Ranked asset leaderboard with 10-day trends, Signal Pulse, S/R levels, and crowd positions." },
  compare: { title: "Buzz vs. Sentiment", sub: "Spot high-conviction crowd signals across HKEX &amp; KRX in 2 seconds." },
  deepdive: { title: "Ticker Deep Dive", sub: "Inspect source divergence, top retail posts, Exa news headlines, and price levels." },
  validation: { title: "Model Validation", sub: "Strict walk-forward out-of-sample CV, Naive baseline ablation, sync timestamps, and exports." },
  macro: { title: "Macro, Geopolitics &amp; Events", sub: "Cross-asset safe havens (Gold, USD, Yields, VIX), central banks (Fed/BoJ/BoK/PBoC), country exposure &amp; corporate event shocks." },
};

const state = {
  activePage: "overview",
  exchange: "ALL",
  search: "",
  selectedTicker: SUMMARIES.find(s => s.ticker === "0700.HK")?.ticker || (SUMMARIES[0]?.ticker || ""),
  filterSingleTicker: "ALL",
  sortBy: "social_mentions",
  activeSources: new Set(SYNC_META.available_sources || []),
  dateStartIdx: 0,
  dateEndIdx: Math.max(0, ALL_DATES.length - 1),
  priceMode: "line",
  pulseTab: "trending",
  driverTab: "social",
  oosMode: "series",
  eventCat: "ALL",
  targetLang: "en",
  showOrigIds: new Set(),
};

const TR_CACHE_KEY = "crowdpulse_tr_v1";
const trCache = (() => {
  try { return JSON.parse(localStorage.getItem(TR_CACHE_KEY) || "{}"); } catch { return {}; }
})();
function saveTrCache() {
  try { localStorage.setItem(TR_CACHE_KEY, JSON.stringify(trCache)); } catch {}
}
async function translateLive(text, target) {
  if (!text || target === "orig") return text;
  const key = target + "|" + text;
  if (trCache[key]) return trCache[key];
  const url = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=" +
    encodeURIComponent(target) + "&dt=t&q=" + encodeURIComponent(text.slice(0, 480));
  const resp = await fetch(url);
  if (!resp.ok) throw new Error("translate failed");
  const data = await resp.json();
  const out = (data[0] || []).map(p => (p && p[0]) || "").join("").trim();
  if (out) { trCache[key] = out; saveTrCache(); return out; }
  return text;
}
function getDisplayText(item, isNews = false) {
  const orig = isNews ? item.title : item.txt;
  const srcLang = item.lang || (/[가-힣]/.test(orig) ? "ko" : (/[\u4e00-\u9fff]/.test(orig) ? "zh" : "en"));
  const tgt = state.targetLang;
  if (tgt === "orig" || state.showOrigIds.has(isNews ? orig.slice(0, 32) : item.id)) {
    return { text: orig, badge: srcLang.toUpperCase(), translated: false, srcLang };
  }
  if (tgt === "en" && !isNews && item.txt_en && item.txt_en !== orig) {
    return { text: item.txt_en, badge: `${srcLang.toUpperCase()}→EN`, translated: true, srcLang };
  }
  if (tgt === "en" && srcLang === "en") {
    return { text: orig, badge: "EN", translated: false, srcLang };
  }
  const cKey = tgt + "|" + orig;
  if (trCache[cKey]) {
    return { text: trCache[cKey], badge: `${srcLang.toUpperCase()}→${tgt.toUpperCase()}`, translated: true, srcLang };
  }
  // Fallback to pre-translated English while live translation loads
  const fallback = (tgt !== "en" && item.txt_en) ? item.txt_en : orig;
  return { text: fallback, badge: srcLang.toUpperCase(), translated: false, needsFetch: true, srcLang };
}
async function hydrateVisibleTranslations(row) {
  const tgt = state.targetLang;
  if (tgt === "orig") return;
  const nodes = document.querySelectorAll("[data-tr-text]");
  const jobs = [];
  nodes.forEach(node => {
    const raw = node.dataset.trText;
    const id = node.dataset.trId;
    if (!raw || state.showOrigIds.has(id)) return;
    const key = tgt + "|" + raw;
    if (trCache[key]) return;
    // Skip English->English
    if (tgt === "en" && !/[가-힣\u4e00-\u9fff]/.test(raw)) return;
    jobs.push(translateLive(raw, tgt).then(tr => {
      if (state.targetLang !== tgt || state.showOrigIds.has(id)) return;
      node.textContent = tr;
      const bdg = node.closest(".driver-item")?.querySelector(".tr-badge");
      if (bdg) {
        const sL = /[가-힣]/.test(raw) ? "KO" : (/[\u4e00-\u9fff]/.test(raw) ? "ZH" : "EN");
        bdg.textContent = `${sL}→${tgt.toUpperCase()}`;
      }
    }).catch(() => {}));
  });
  if (jobs.length) await Promise.allSettled(jobs);
}

const tt = document.getElementById("tooltip");
function showTip(ev, html) {
  tt.innerHTML = html; tt.style.display = "block";
  const tw = 314, th = tt.offsetHeight || 150;
  let x = ev.clientX + 16, y = ev.clientY + 14;
  if (x + tw > window.innerWidth - 10) x = ev.clientX - tw - 14;
  if (y + th > window.innerHeight - 10) y = ev.clientY - th - 14;
  tt.style.left = Math.max(8, x) + "px";
  tt.style.top = Math.max(8, y) + "px";
}
function hideTip() { tt.style.display = "none"; }

function tickerTipHtml(r, cta = "Click to open Deep Dive →") {
  const ret = r.prediction.predicted_return_pct;
  const sup = r.sr_levels.support_levels?.[0], res = r.sr_levels.resistance_levels?.[0];
  const cats = (r.top_catalysts || []).slice(0, 2).join(" · ") || r.sector;
  return `<div class="tip-head">
      <div class="tip-title">${esc(r.ticker)} <span style="font-weight:500;color:var(--muted);">· ${esc(r.exchange)}</span></div>
      <span class="badge ${r.f_dir}">${r.f_dir}</span>
    </div>
    <div style="font-size:11px;color:var(--muted);margin-bottom:8px;">${esc(r.asset_name)} (${esc(r.local_name)})</div>
    <div class="tip-grid">
      <div>Price<b>${fmtPx(r.current_price, r.currency)}</b></div>
      <div>n+1 Forecast<b style="color:${ret>=0?'var(--bull-text)':'var(--bear-text)'}">${ret>=0?'+':''}${ret.toFixed(2)}%</b></div>
      <div>Mentions<b>${r.f_mentions} posts (${r.f_news_cnt} news)</b></div>
      <div>Sentiment<b style="color:${dirColor(r.f_dir)}">${r.f_combined>=0?'+':''}${r.f_combined.toFixed(2)}</b></div>
      <div>S1 / R1<b>${fmtPx(sup, r.currency)} / ${fmtPx(res, r.currency)}</b></div>
      <div>RSI-14 / Pos<b>${r.sr_levels.rsi_14.toFixed(0)} · ${r.dominant_position}</b></div>
    </div>
    <div class="tip-foot"><span style="color:var(--muted);font-weight:500;">${esc(cats)}</span><span>${cta}</span></div>`;
}

function navigatePage(page) {
  state.activePage = page;
  document.querySelectorAll(".page-view").forEach(el => el.classList.remove("active"));
  const view = document.getElementById("page-" + page);
  if (view) view.classList.add("active");
  document.querySelectorAll(".nav-item[data-page]").forEach(b => b.classList.toggle("active", b.dataset.page === page));
  const meta = PAGE_META[page] || PAGE_META.overview;
  document.getElementById("pageTitle").innerHTML = meta.title;
  document.getElementById("pageSubtitle").innerHTML = meta.sub;
  hideTip();
  window.scrollTo({ top: 0, behavior: "instant" });
}

function isDark() { return document.body.classList.contains("dark"); }
function cGrid() { return isDark() ? "#1e293b" : "#f1f5f9"; }
function cMuted() { return isDark() ? "#94a3b8" : "#6b7280"; }
function cText() { return isDark() ? "#f1f5f9" : "#111827"; }
function cPrimary() { return isDark() ? "#7c75ff" : "#5750f1"; }

function fmtPx(v, cur) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  return cur === "KRW" ? "₩" + Math.round(Number(v)).toLocaleString("en-US") : "HK$" + Number(v).toFixed(2);
}
function esc(s) {
  return String(s || "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}
function dirColor(d) { return d === "BULLISH" ? "#10b981" : (d === "BEARISH" ? "#ef4444" : "#f59e0b"); }
function dirFromScore(s) { return s >= 0.10 ? "BULLISH" : (s <= -0.10 ? "BEARISH" : "NEUTRAL"); }
function dirRank(d) { return d === "BULLISH" ? 2 : (d === "NEUTRAL" ? 1 : 0); }
function monoBadge(ticker, name, large = false) {
  const letters = ticker.endsWith(".KS") ? name.slice(0, 2).toUpperCase() : name.slice(0, 1).toUpperCase();
  const bg = BRAND_COLORS[ticker] || "#5750f1";
  return `<span class="mono-icon ${large ? 'lg' : ''}" style="background:${bg}">${esc(letters)}</span>`;
}
function getDateBounds() { return [ALL_DATES[state.dateStartIdx] || "0000-01-01", ALL_DATES[state.dateEndIdx] || "9999-12-31"]; }

// Smooth SVG cubic bezier path through points
function smoothPath(pts) {
  if (pts.length < 2) return "";
  let d = `M ${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i], p1 = pts[i + 1];
    const cx = (p0[0] + p1[0]) / 2;
    d += ` C ${cx.toFixed(1)},${p0[1].toFixed(1)} ${cx.toFixed(1)},${p1[1].toFixed(1)} ${p1[0].toFixed(1)},${p1[1].toFixed(1)}`;
  }
  return d;
}

function miniSpark(closes, color) {
  if (!closes || closes.length < 2) return "";
  const w = 92, h = 30, mn = Math.min(...closes), mx = Math.max(...closes), span = Math.max(1e-6, mx - mn);
  const pts = closes.map((v, i) => [2 + (i / (closes.length - 1)) * (w - 4), 3 + ((mx - v) / span) * (h - 7)]);
  const lineD = smoothPath(pts);
  const areaD = `${lineD} L ${pts[pts.length-1][0].toFixed(1)},${h} L ${pts[0][0].toFixed(1)},${h} Z`;
  const gid = "sp" + Math.random().toString(36).slice(2, 8);
  return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" style="display:block;">
    <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${color}" stop-opacity="0.28"/><stop offset="100%" stop-color="${color}" stop-opacity="0.0"/></linearGradient></defs>
    <path d="${areaD}" fill="url(#${gid})"/>
    <path d="${lineD}" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round"/>
  </svg>`;
}

function computeFilteredRows() {
  const [dLo, dHi] = getDateBounds();
  const q = state.search.trim().toLowerCase();
  const socialOn = s => state.activeSources.has(s);
  const newsOn = state.activeSources.has("exa_news");

  return SUMMARIES
    .filter(s => state.exchange === "ALL" || s.exchange === state.exchange)
    .filter(s => state.filterSingleTicker === "ALL" || s.ticker === state.filterSingleTicker)
    .filter(s => !q || s.ticker.toLowerCase().includes(q) || s.asset_name.toLowerCase().includes(q) || s.local_name.toLowerCase().includes(q))
    .map(s => {
      const det = DETAILS[s.ticker] || { posts: [], news: [], oos_metrics: [], ohlc: [] };
      const posts = det.posts.filter(p => p.d >= dLo && p.d <= dHi && socialOn(p.src));
      const news = newsOn ? det.news.filter(n => n.d >= dLo && n.d <= dHi) : [];
      let wSum = 0, sWSum = 0, engTotal = 0;
      const bySrc = {};
      posts.forEach(p => {
        const w = Math.max(0.05, p.w || 1);
        wSum += w; sWSum += w * p.s; engTotal += (p.eng || 0);
        if (!bySrc[p.src]) bySrc[p.src] = { w: 0, sw: 0 };
        bySrc[p.src].w += w; bySrc[p.src].sw += w * p.s;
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
        ...s, f_posts: posts, f_news: news, f_mentions: posts.length, f_news_cnt: news.length, f_eng: engTotal,
        f_social_w: socialW, f_news_s: newsAvg, f_combined: combined, f_dir: dirFromScore(combined),
        f_src_scores: srcScores, f_div: posts.length && news.length ? (socialW - newsAvg) : 0,
        f_ml_acc: mlM.directional_accuracy_pct, f_nav_acc: navM.directional_accuracy_pct, f_oos_n: mlM.n_oos_samples,
        f_closes: (det.ohlc || []).slice(-22).map(b => b.c),
      };
    });
}

function sortRows(rows) {
  const k = state.sortBy;
  return rows.slice().sort((a, b) => {
    if (k === "ticker") return a.ticker.localeCompare(b.ticker);
    if (k === "social_mentions") return b.f_mentions - a.f_mentions;
    if (k === "weighted_sentiment") return b.f_combined - a.f_combined;
    if (k === "predicted_direction") return dirRank(b.prediction.predicted_direction) - dirRank(a.prediction.predicted_direction) || b.prediction.predicted_return_pct - a.prediction.predicted_return_pct;
    if (k === "predicted_return_pct") return b.prediction.predicted_return_pct - a.prediction.predicted_return_pct;
    return b.f_mentions - a.f_mentions;
  });
}

function renderControls() {
  const pillsEl = document.getElementById("sourcePills");
  const allOn = state.activeSources.size === SYNC_META.available_sources.length;
  pillsEl.innerHTML = `<span class="src-pill ${allOn ? 'active' : ''}" data-src="__ALL__">All Sources</span>` +
    SYNC_META.available_sources.map(src =>
      `<span class="src-pill ${state.activeSources.has(src) ? 'active' : ''}" data-src="${src}">${SRC_LABELS[src] || src}</span>`
    ).join("");
  pillsEl.querySelectorAll(".src-pill").forEach(el => {
    el.addEventListener("click", () => {
      const s = el.dataset.src;
      if (s === "__ALL__") state.activeSources = new Set(SYNC_META.available_sources);
      else if (state.activeSources.has(s) && state.activeSources.size > 1) state.activeSources.delete(s);
      else state.activeSources.add(s);
      renderAll();
    });
  });

  const sel = document.getElementById("tickerSelect");
  const exList = SUMMARIES.filter(s => state.exchange === "ALL" || s.exchange === state.exchange);
  sel.innerHTML = `<option value="ALL">All ${exList.length} Tickers</option>` +
    exList.map(s => `<option value="${s.ticker}">${s.ticker} · ${s.asset_name}</option>`).join("");
  if (state.filterSingleTicker !== "ALL" && !exList.some(s => s.ticker === state.filterSingleTicker)) state.filterSingleTicker = "ALL";
  sel.value = state.filterSingleTicker;

  const dS = document.getElementById("dateStart"), dE = document.getElementById("dateEnd");
  dS.max = Math.max(0, ALL_DATES.length - 1); dE.max = Math.max(0, ALL_DATES.length - 1);
  dS.value = state.dateStartIdx; dE.value = state.dateEndIdx;
  document.getElementById("dateStartLbl").textContent = (ALL_DATES[state.dateStartIdx] || "—").slice(5);
  document.getElementById("dateEndLbl").textContent = (ALL_DATES[state.dateEndIdx] || "—").slice(5);
}

function renderTickerStrip(rows) {
  document.getElementById("tickerStrip").innerHTML = rows.map(r => {
    const chg = r.change_10d_pct;
    const cls = chg >= 0 ? "pos-txt" : "neg-txt";
    return `<div class="tk-chip ${r.ticker === state.selectedTicker ? 'active' : ''}" data-t="${r.ticker}">
      ${monoBadge(r.ticker, r.asset_name)}
      <span class="tk-sym">${r.ticker.split('.')[0]}</span>
      <span class="tk-px">${fmtPx(r.current_price, r.currency)}</span>
      <span class="${cls}">${chg >= 0 ? '+' : ''}${chg.toFixed(2)}%</span>
    </div>`;
  }).join("");
  const byTk = Object.fromEntries(rows.map(r => [r.ticker, r]));
  document.querySelectorAll(".tk-chip").forEach(el => {
    const r = byTk[el.dataset.t];
    el.addEventListener("click", () => { state.selectedTicker = el.dataset.t; renderAll(); });
    el.addEventListener("mousemove", ev => showTip(ev, tickerTipHtml(r, "Click to focus chart →")));
    el.addEventListener("mouseleave", hideTip);
  });
}

function renderHeroAndWatchlist(rows) {
  const row = rows.find(r => r.ticker === state.selectedTicker) || rows[0];
  if (!row) return;
  state.selectedTicker = row.ticker;
  const det = DETAILS[row.ticker] || { ohlc: [] };
  const [dLo, dHi] = getDateBounds();
  const ohlc = det.ohlc.filter(b => b.d >= dLo && b.d <= dHi);
  const ret = row.prediction.predicted_return_pct;
  const arrow = ret >= 0 ? "&#8593;" : "&#8595;";

  document.getElementById("heroLabel").textContent = `${row.asset_name} (${row.ticker} · ${row.exchange}) — Price & Sentiment Performance`;
  document.getElementById("heroPrice").textContent = fmtPx(row.current_price, row.currency);
  document.getElementById("heroDelta").innerHTML =
    `<span class="${ret >= 0 ? 'pos-txt' : 'neg-txt'}">${arrow} ${ret >= 0 ? '+' : ''}${ret.toFixed(2)}%</span>` +
    `<span style="color:var(--muted);font-weight:500;">n+1 target ${fmtPx(row.prediction.predicted_close_n1, row.currency)} &middot; Sentiment ${row.f_combined >= 0 ? '+' : ''}${row.f_combined.toFixed(2)} (${row.f_dir})</span>`;

  // Smooth spline chart matching NextAdmin reference
  const w = 720, h = 258, pl = 58, pr = 46, pt = 18, pb = 30;
  if (ohlc.length < 2) {
    document.getElementById("overlayChart").innerHTML = `<div class="card-sub" style="padding:48px;text-align:center;">No bars in selected UTC window.</div>`;
  } else {
    const sup = row.sr_levels.support_levels?.[0], res = row.sr_levels.resistance_levels?.[0];
    const pxAll = ohlc.flatMap(b => [b.h, b.l]).concat([row.prediction.predicted_close_n1, row.prediction.lower_90_pct_price, row.prediction.upper_90_pct_price]);
    if (sup && state.priceMode !== "sent") pxAll.push(sup);
    if (res && state.priceMode !== "sent") pxAll.push(res);
    const mn = Math.min(...pxAll) * 0.996, mx = Math.max(...pxAll) * 1.004;
    const plotW = w - pl - pr - 34;
    const xOf = i => pl + (i / Math.max(1, ohlc.length - 1)) * plotW;
    const yOf = p => pt + ((mx - p) / Math.max(1e-6, mx - mn)) * (h - pt - pb - (state.priceMode === "sent" ? 46 : 8));
    const lastX = xOf(ohlc.length - 1), lastY = yOf(ohlc[ohlc.length - 1].c);
    const predX = w - pr - 4, predY = yOf(row.prediction.predicted_close_n1);
    const loY = yOf(row.prediction.lower_90_pct_price), hiY = yOf(row.prediction.upper_90_pct_price);
    const pri = cPrimary(), grd = cGrid(), mut = cMuted();

    let layer = "";
    const smcData = row.smc || null;
    if (state.priceMode === "candle" || state.priceMode === "smc") {
      // Draw SMC institutional zones behind candlesticks when SMC mode is active
      if (state.priceMode === "smc" && smcData) {
        (smcData.order_blocks || []).filter(z => !z.mitigated).slice(0, 4).forEach(z => {
          const yTop = yOf(Math.min(mx, z.high)), yBot = yOf(Math.max(mn, z.low));
          const zh = Math.max(4, yBot - yTop);
          const col = z.direction === "BULLISH" ? "#10b981" : "#ef4444";
          layer += `<rect x="${pl}" y="${yTop.toFixed(1)}" width="${plotW.toFixed(1)}" height="${zh.toFixed(1)}" fill="${col}" fill-opacity="0.14" stroke="${col}" stroke-opacity="0.45" stroke-width="0.9"/>
                    <text x="${pl + 5}" y="${(yTop + 10).toFixed(1)}" fill="${col}" font-size="8.5" font-weight="700">${z.direction === 'BULLISH' ? 'BULL OB' : 'BEAR OB'} (${z.strength.toFixed(0)})</text>`;
        });
        (smcData.fair_value_gaps || []).filter(z => !z.mitigated).slice(0, 3).forEach(z => {
          const yTop = yOf(Math.min(mx, z.high)), yBot = yOf(Math.max(mn, z.low));
          const zh = Math.max(3, yBot - yTop);
          const col = z.direction === "BULLISH" ? "#5750f1" : "#f59e0b";
          layer += `<rect x="${pl + plotW * 0.25}" y="${yTop.toFixed(1)}" width="${(plotW * 0.75).toFixed(1)}" height="${zh.toFixed(1)}" fill="${col}" fill-opacity="0.10" stroke="${col}" stroke-dasharray="3 2" stroke-opacity="0.55" stroke-width="0.9"/>
                    <text x="${(pl + plotW - 4).toFixed(1)}" y="${(yTop + 9).toFixed(1)}" fill="${col}" font-size="8" font-weight="700" text-anchor="end">FVG</text>`;
        });
        if (smcData.equilibrium && smcData.equilibrium >= mn && smcData.equilibrium <= mx) {
          const yEq = yOf(smcData.equilibrium);
          layer += `<line x1="${pl}" y1="${yEq.toFixed(1)}" x2="${w - pr}" y2="${yEq.toFixed(1)}" stroke="${mut}" stroke-dasharray="2 3" stroke-width="1" opacity="0.7"/>
                    <text x="${w - pr + 5}" y="${(yEq + 3).toFixed(1)}" fill="${mut}" font-size="9" font-weight="600">EQ</text>`;
        }
      }
      const cw = Math.max(3, Math.min(8, plotW / ohlc.length * 0.6));
      layer += ohlc.map((b, i) => {
        const x = xOf(i), col = b.c >= b.o ? "#10b981" : "#ef4444";
        const yT = yOf(Math.max(b.o, b.c)), yB = yOf(Math.min(b.o, b.c));
        return `<line x1="${x}" y1="${yOf(b.h)}" x2="${x}" y2="${yOf(b.l)}" stroke="${col}" stroke-width="1.3"/>
                <rect x="${x - cw/2}" y="${yT}" width="${cw}" height="${Math.max(1.5, yB - yT)}" rx="1" fill="${col}"/>`;
      }).join("");
    } else {
      const pts = ohlc.map((b, i) => [xOf(i), yOf(b.c)]);
      const lineD = smoothPath(pts);
      const baseY = state.priceMode === "sent" ? (h - pb - 46) : (h - pb);
      const areaD = `${lineD} L ${pts[pts.length-1][0].toFixed(1)},${baseY} L ${pts[0][0].toFixed(1)},${baseY} Z`;
      layer = `<defs><linearGradient id="heroGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${pri}" stop-opacity="0.16"/><stop offset="100%" stop-color="${pri}" stop-opacity="0.01"/></linearGradient></defs>
               <path d="${areaD}" fill="url(#heroGrad)"/>
               <path d="${lineD}" fill="none" stroke="${pri}" stroke-width="2.1" stroke-linecap="round"/>`;
      if (state.priceMode === "sent") {
        const sBase = h - pb - 20;
        const bw = Math.max(2, plotW / ohlc.length * 0.58);
        layer += `<line x1="${pl}" y1="${sBase}" x2="${w - pr}" y2="${sBase}" stroke="${grd}" stroke-width="1"/>` +
          ohlc.map((b, i) => {
            const sh = Math.abs(b.s) * 18, sy = b.s >= 0 ? sBase - sh : sBase;
            return `<rect x="${(xOf(i) - bw/2).toFixed(1)}" y="${sy.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1.5, sh).toFixed(1)}" rx="1.5" fill="${b.s >= 0 ? '#10b981' : '#ef4444'}" opacity="0.78"/>`;
          }).join("");
      }
    }

    const xTicks = [0, Math.floor(ohlc.length / 3), Math.floor(ohlc.length * 2 / 3), ohlc.length - 1];
    document.getElementById("overlayChart").innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" style="display:block;">
      ${[0, 0.25, 0.5, 0.75, 1].map(f => {
        const v = mn + (mx - mn) * (1 - f), yy = yOf(v);
        return `<line x1="${pl}" y1="${yy}" x2="${w - pr}" y2="${yy}" stroke="${grd}" stroke-width="1"/>
                <text x="${pl - 8}" y="${yy + 3.5}" fill="${mut}" font-size="10" text-anchor="end">${fmtPx(v, row.currency)}</text>`;
      }).join("")}
      ${res && state.priceMode !== "sent" ? `<line x1="${pl}" y1="${yOf(res)}" x2="${w - pr}" y2="${yOf(res)}" stroke="#ef4444" stroke-dasharray="4 4" stroke-width="1" opacity="0.65"/><text x="${w - pr + 5}" y="${yOf(res) + 3}" fill="#ef4444" font-size="9.5" font-weight="600">R1</text>` : ''}
      ${sup && state.priceMode !== "sent" ? `<line x1="${pl}" y1="${yOf(sup)}" x2="${w - pr}" y2="${yOf(sup)}" stroke="#10b981" stroke-dasharray="4 4" stroke-width="1" opacity="0.65"/><text x="${w - pr + 5}" y="${yOf(sup) + 3}" fill="#10b981" font-size="9.5" font-weight="600">S1</text>` : ''}
      ${layer}
      <polygon points="${lastX},${lastY} ${predX},${hiY} ${predX},${loY}" fill="rgba(87,80,241,0.12)"/>
      <line x1="${lastX}" y1="${lastY}" x2="${predX}" y2="${predY}" stroke="${pri}" stroke-width="1.8" stroke-dasharray="4 3"/>
      <circle cx="${predX}" cy="${predY}" r="4.5" fill="${pri}" stroke="#fff" stroke-width="1.6"/>
      <text x="${predX}" y="${Math.max(12, predY - 9)}" fill="${pri}" font-size="10" font-weight="700" text-anchor="end">n+1</text>
      ${xTicks.map(idx => `<text x="${xOf(idx)}" y="${h - 8}" fill="${mut}" font-size="10" text-anchor="middle">${ohlc[idx].t.slice(5, 10)}</text>`).join("")}
      ${ohlc.map((b, i) => `<rect class="ov-hit" data-i="${i}" x="${(xOf(i) - plotW/ohlc.length/2).toFixed(1)}" y="${pt}" width="${(plotW/ohlc.length).toFixed(1)}" height="${h - pt - pb}" fill="transparent"/>`).join("")}
    </svg>`;
    document.querySelectorAll(".ov-hit").forEach(el => {
      const b = ohlc[Number(el.dataset.i)];
      el.addEventListener("mousemove", ev => showTip(ev,
        `<strong>${b.t}</strong><br/>O: ${fmtPx(b.o, row.currency)} &middot; H: ${fmtPx(b.h, row.currency)}<br/>L: ${fmtPx(b.l, row.currency)} &middot; C: <b>${fmtPx(b.c, row.currency)}</b><br/>Sentiment: <b style="color:${b.s>=0?'#10b981':'#ef4444'}">${b.s>=0?'+':''}${b.s.toFixed(2)}</b>`
      ));
      el.addEventListener("mouseleave", hideTip);
    });
  }

  // Watchlist (top 5 active)
  const watch = rows.slice(0, 5);
  document.getElementById("watchCount").textContent = `${rows.length} assets`;
  document.getElementById("watchList").innerHTML = watch.map(r => {
    const retR = r.prediction.predicted_return_pct;
    return `<div class="watch-item ${r.ticker === state.selectedTicker ? 'active' : ''}" data-t="${r.ticker}">
      <div class="watch-left">
        ${monoBadge(r.ticker, r.asset_name, true)}
        <div style="min-width:0;">
          <div style="font-weight:700;font-size:13px;">${r.ticker.split('.')[0]} <span style="font-weight:500;color:var(--dim);font-size:11px;">${r.exchange}</span></div>
          <div class="watch-name">${esc(r.asset_name)}</div>
        </div>
      </div>
      <div class="watch-right">
        <div style="font-weight:700;font-size:13px;">${fmtPx(r.current_price, r.currency)}</div>
        <div class="${retR >= 0 ? 'pos-txt' : 'neg-txt'}">${retR >= 0 ? '&#8593;' : '&#8595;'} ${Math.abs(retR).toFixed(2)}%</div>
      </div>
    </div>`;
  }).join("");
  const byWk = Object.fromEntries(rows.map(r => [r.ticker, r]));
  document.querySelectorAll(".watch-item").forEach(el => {
    const r = byWk[el.dataset.t];
    el.addEventListener("click", () => { state.selectedTicker = el.dataset.t; renderAll(); });
    el.addEventListener("mousemove", ev => showTip(ev, tickerTipHtml(r, "Click to preview →")));
    el.addEventListener("mouseleave", hideTip);
  });
}

function renderKPIs(rows) {
  const totalSocial = rows.reduce((a, r) => a + r.f_mentions, 0);
  const totalNews = rows.reduce((a, r) => a + r.f_news_cnt, 0);
  const totalSpam = rows.reduce((a, r) => a + r.spam_filtered_count, 0);
  const topBuzz = rows.slice().sort((a, b) => b.f_mentions - a.f_mentions)[0];
  const mostBull = rows.slice().sort((a, b) => b.f_combined - a.f_combined)[0];
  const mostBear = rows.slice().sort((a, b) => a.f_combined - b.f_combined)[0];
  const totalOos = rows.reduce((a, r) => a + (r.f_oos_n || 0), 0);
  const avgAcc = totalOos > 0 ? rows.reduce((a, r) => a + r.f_ml_acc * r.f_oos_n, 0) / totalOos : 50;

  document.getElementById("kpiRow").innerHTML = `
    <div class="kpi-card" data-tip="Combined count of deduplicated social posts (Apify) and relevant financial news articles (Exa/Tavily) in the selected UTC window."><div class="kpi-lbl">Total Data Ingested</div><div class="kpi-val">${(totalSocial + totalNews).toLocaleString()}</div><div class="kpi-sub">${totalSocial.toLocaleString()} social &middot; ${totalNews} news &middot; ${totalSpam} spam</div></div>
    <div class="kpi-card" data-tip="Highest retail chatter volume over the filtered window. High buzz often precedes volatility expansion."><div class="kpi-lbl">Top Mentioned Asset</div><div class="kpi-val" style="color:var(--primary);">${topBuzz ? topBuzz.ticker : '—'}</div><div class="kpi-sub">${topBuzz ? `${topBuzz.asset_name} (${topBuzz.f_mentions})` : '—'}</div></div>
    <div class="kpi-card" data-tip="Strongest positive engagement-weighted sentiment score (72% social + 28% Exa news)."><div class="kpi-lbl">Most Bullish Ticker</div><div class="kpi-val" style="color:var(--bull-text);">${mostBull ? mostBull.ticker : '—'}</div><div class="kpi-sub">${mostBull ? `${mostBull.f_combined >= 0 ? '+' : ''}${mostBull.f_combined.toFixed(2)} sentiment` : '—'}</div></div>
    <div class="kpi-card" data-tip="Strongest negative engagement-weighted sentiment score. Watch for downside risk or contrarian bounce setups."><div class="kpi-lbl">Most Bearish Ticker</div><div class="kpi-val" style="color:var(--bear-text);">${mostBear ? mostBear.ticker : '—'}</div><div class="kpi-sub">${mostBear ? `${mostBear.f_combined >= 0 ? '+' : ''}${mostBear.f_combined.toFixed(2)} sentiment` : '—'}</div></div>
    <div class="kpi-card" data-tip="Strict out-of-sample walk-forward directional hit rate across purged UTC folds vs 50% random-walk baseline."><div class="kpi-lbl">Model Dir. Accuracy</div><div class="kpi-val" style="color:${avgAcc >= 50 ? 'var(--bull-text)' : 'var(--neu-text)'};">${avgAcc.toFixed(1)}%</div><div class="kpi-sub">OOS walk-forward (${totalOos} bars)</div></div>
  `;
  document.querySelectorAll(".kpi-card[data-tip]").forEach(el => {
    el.style.cursor = "help";
    el.addEventListener("mousemove", ev => showTip(ev, `<div class="tip-title" style="margin-bottom:4px;">${el.querySelector('.kpi-lbl').textContent}</div><div style="color:var(--muted);line-height:1.45;">${esc(el.dataset.tip)}</div>`));
    el.addEventListener("mouseleave", hideTip);
  });
}

function renderPulseAndMarket(rows) {
  // Signal Pulse (left card matching "Exchange stock")
  let pulseRows = rows.slice();
  if (state.pulseTab === "trending") pulseRows.sort((a, b) => b.f_mentions - a.f_mentions);
  else if (state.pulseTab === "gainer") pulseRows.sort((a, b) => b.f_combined - a.f_combined);
  else pulseRows.sort((a, b) => a.f_combined - b.f_combined);

  document.getElementById("pulseList").innerHTML = pulseRows.slice(0, 3).map(r => `
    <div class="pulse-item">
      <div class="pulse-top">
        <div class="watch-left">
          ${monoBadge(r.ticker, r.asset_name, true)}
          <div><div style="font-weight:700;font-size:13px;">${esc(r.asset_name)}</div><div class="card-sub">${r.ticker} &middot; ${r.f_mentions} posts</div></div>
        </div>
        <div class="watch-right">
          <div style="font-weight:700;font-size:13px;">${fmtPx(r.current_price, r.currency)}</div>
          <div class="${r.f_combined >= 0 ? 'pos-txt' : 'neg-txt'}">${r.f_combined >= 0 ? '&#8593;' : '&#8595;'} ${r.f_combined >= 0 ? '+' : ''}${r.f_combined.toFixed(2)}</div>
        </div>
      </div>
      <div class="pulse-actions">
        <button class="btn-outline pulse-go" data-t="${r.ticker}">S/R Levels</button>
        <button class="btn-primary pulse-go" data-t="${r.ticker}">${r.dominant_position === 'SHORT' ? 'Review Short' : 'Inspect'}</button>
      </div>
    </div>
  `).join("");
  document.querySelectorAll(".pulse-go").forEach(btn => {
    btn.addEventListener("click", () => {
      state.selectedTicker = btn.dataset.t; renderAll();
      navigatePage("deepdive");
    });
  });

  // Market Overview Table (right card)
  document.getElementById("summaryTableBody").innerHTML = rows.map(r => {
    const ret = r.prediction.predicted_return_pct;
    const spCol = r.f_combined >= 0 ? "#10b981" : "#ef4444";
    const sup = r.sr_levels.support_levels?.[0], res = r.sr_levels.resistance_levels?.[0];
    return `<tr class="row-click ${r.ticker === state.selectedTicker ? 'row-selected' : ''}" data-t="${r.ticker}">
      <td><div style="display:flex;align-items:center;gap:10px;">
        ${monoBadge(r.ticker, r.asset_name)}
        <div><div style="font-weight:700;">${r.ticker.split('.')[0]} <span style="color:var(--dim);font-weight:500;font-size:11px;">${r.exchange}</span></div><div class="card-sub">${esc(r.asset_name)}</div></div>
      </div></td>
      <td>${miniSpark(r.f_closes, spCol)}</td>
      <td><div style="font-weight:700;">${fmtPx(r.current_price, r.currency)} &rarr; ${fmtPx(r.prediction.predicted_close_n1, r.currency)}</div>
          <div class="${ret >= 0 ? 'pos-txt' : 'neg-txt'}" style="font-size:11.5px;">${ret >= 0 ? '+' : ''}${ret.toFixed(2)}% n+1</div></td>
      <td style="font-weight:600;">${r.f_mentions} <span class="card-sub">(${r.f_news_cnt} news)</span></td>
      <td><span class="${r.f_combined >= 0 ? 'pos-txt' : 'neg-txt'}">${r.f_combined >= 0 ? '+' : ''}${r.f_combined.toFixed(2)}</span> <span class="badge ${r.f_dir}" style="margin-left:4px;">${r.f_dir}</span></td>
      <td class="card-sub"><span style="color:var(--bull-text);font-weight:600;">${fmtPx(sup, r.currency)}</span> / <span style="color:var(--bear-text);font-weight:600;">${fmtPx(res, r.currency)}</span></td>
      <td><span class="badge ${r.dominant_position}">${r.dominant_position}</span></td>
    </tr>`;
  }).join("");
  const byRow = Object.fromEntries(rows.map(r => [r.ticker, r]));
  document.querySelectorAll("tr.row-click").forEach(tr => {
    const r = byRow[tr.dataset.t];
    tr.addEventListener("click", () => {
      state.selectedTicker = tr.dataset.t; renderAll();
      navigatePage("deepdive");
    });
    tr.addEventListener("mousemove", ev => showTip(ev, tickerTipHtml(r, "Click to open Deep Dive →")));
    tr.addEventListener("mouseleave", hideTip);
  });
}

function renderComparisons(rows) {
  const mut = cMuted(), txt = cText(), grd = cGrid();
  document.getElementById("volChartScope").textContent = `${rows.length} assets`;
  document.getElementById("sentChartScope").textContent = `${rows.length} assets`;

  // Mention Volume horizontal bars
  const byVol = rows.slice().sort((a, b) => b.f_mentions - a.f_mentions);
  const maxV = Math.max(1, ...byVol.map(r => r.f_mentions));
  const rowH = 30, w = 480, hv = Math.max(90, byVol.length * rowH + 10);
  document.getElementById("mentionBarChart").innerHTML = `<svg viewBox="0 0 ${w} ${hv}" width="100%" style="display:block;">
    ${byVol.map((r, i) => {
      const y = 6 + i * rowH, bw = Math.max(4, (r.f_mentions / maxV) * (w - 172));
      return `<g class="bar-g" data-t="${r.ticker}" style="cursor:pointer;">
        <text x="2" y="${y + 16}" fill="${txt}" font-size="11.5" font-weight="600">${r.ticker}</text>
        <rect x="88" y="${y + 4}" width="${w - 160}" height="16" rx="8" fill="${grd}"/>
        <rect x="88" y="${y + 4}" width="${bw.toFixed(1)}" height="16" rx="8" fill="${cPrimary()}" opacity="0.88"/>
        <text x="${w - 4}" y="${y + 16}" fill="${mut}" font-size="11" font-weight="600" text-anchor="end">${r.f_mentions}</text>
      </g>`;
    }).join("")}
  </svg>`;

  // Diverging Sentiment horizontal bars
  const bySent = rows.slice().sort((a, b) => b.f_combined - a.f_combined);
  const hs = Math.max(90, bySent.length * rowH + 10), xMid = 260, halfW = 148;
  document.getElementById("sentimentBarChart").innerHTML = `<svg viewBox="0 0 ${w} ${hs}" width="100%" style="display:block;">
    <line x1="${xMid}" y1="2" x2="${xMid}" y2="${hs - 4}" stroke="${mut}" stroke-dasharray="3 3" opacity="0.5"/>
    ${bySent.map((r, i) => {
      const y = 6 + i * rowH, bw = Math.min(halfW, Math.abs(r.f_combined) * halfW);
      const bx = r.f_combined >= 0 ? xMid : xMid - bw;
      return `<g class="bar-g" data-t="${r.ticker}" style="cursor:pointer;">
        <text x="2" y="${y + 16}" fill="${txt}" font-size="11.5" font-weight="600">${r.ticker}</text>
        <rect x="${xMid - halfW}" y="${y + 4}" width="${halfW * 2}" height="16" rx="8" fill="${grd}"/>
        <rect x="${bx.toFixed(1)}" y="${y + 4}" width="${Math.max(3, bw).toFixed(1)}" height="16" rx="8" fill="${dirColor(r.f_dir)}"/>
        <text x="${w - 4}" y="${y + 16}" fill="${txt}" font-size="11" font-weight="700" text-anchor="end">${r.f_combined >= 0 ? '+' : ''}${r.f_combined.toFixed(2)}</text>
      </g>`;
    }).join("")}
  </svg>`;
  const byBar = Object.fromEntries(rows.map(r => [r.ticker, r]));
  document.querySelectorAll(".bar-g").forEach(g => {
    const r = byBar[g.dataset.t];
    g.addEventListener("click", () => { state.selectedTicker = g.dataset.t; renderAll(); navigatePage("deepdive"); });
    g.addEventListener("mousemove", ev => showTip(ev, tickerTipHtml(r, "Click to open Deep Dive →")));
    g.addEventListener("mouseleave", hideTip);
  });

  // Buzz vs Sentiment Bubble Chart
  const bw = 980, bh = 310, pl = 56, pr = 34, pt = 22, pb = 42;
  const maxM = Math.max(10, ...rows.map(r => r.f_mentions)) * 1.15;
  const minM = Math.max(0, Math.min(...rows.map(r => r.f_mentions)) * 0.78);
  const maxE = Math.max(1, ...rows.map(r => r.f_eng));
  const sx = m => pl + ((m - minM) / Math.max(1, maxM - minM)) * (bw - pl - pr);
  const sy = s => pt + ((1 - Math.max(-0.92, Math.min(0.92, s))) / 1.84) * (bh - pt - pb);
  const sr = e => 11 + Math.sqrt(Math.max(0, e) / maxE) * 16;
  const yZero = sy(0), xMed = sx((minM + maxM) / 2);

  document.getElementById("bubbleChart").innerHTML = `<svg viewBox="0 0 ${bw} ${bh}" width="100%" style="display:block;">
    <line x1="${pl}" y1="${yZero}" x2="${bw - pr}" y2="${yZero}" stroke="${mut}" stroke-dasharray="5 4" opacity="0.5"/>
    <line x1="${xMed}" y1="${pt}" x2="${xMed}" y2="${bh - pb}" stroke="${grd}" stroke-dasharray="4 4"/>
    <text x="${bw - pr - 6}" y="${pt + 16}" fill="#10b981" font-size="10" font-weight="700" text-anchor="end">HIGH-CONVICTION BULL</text>
    <text x="${bw - pr - 6}" y="${bh - pb - 10}" fill="#ef4444" font-size="10" font-weight="700" text-anchor="end">HIGH-CONVICTION BEAR</text>
    ${[-0.75, -0.5, 0, 0.5, 0.75].map(v => `<text x="${pl - 8}" y="${sy(v) + 3.5}" fill="${mut}" font-size="10" text-anchor="end">${v>0?'+':''}${v.toFixed(2)}</text>`).join("")}
    <text x="${(pl + bw - pr)/2}" y="${bh - 10}" fill="${mut}" font-size="11" text-anchor="middle">Social Mention Volume</text>
    ${rows.map(r => {
      const cx = sx(r.f_mentions), cy = sy(r.f_combined), rad = sr(r.f_eng);
      const col = dirColor(r.prediction.predicted_direction);
      const sel = r.ticker === state.selectedTicker;
      return `<g class="bub" data-t="${r.ticker}" style="cursor:pointer;">
        <circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${rad.toFixed(1)}" fill="${col}" fill-opacity="0.18" stroke="${sel ? cPrimary() : col}" stroke-width="${sel ? 2.6 : 1.6}"/>
        <text x="${cx.toFixed(1)}" y="${(cy + 3.5).toFixed(1)}" fill="${txt}" font-size="10" font-weight="700" text-anchor="middle">${r.ticker.split('.')[0]}</text>
      </g>`;
    }).join("")}
  </svg>`;
  const byT = Object.fromEntries(rows.map(r => [r.ticker, r]));
  document.querySelectorAll(".bub").forEach(el => {
    const r = byT[el.dataset.t];
    el.addEventListener("mousemove", ev => showTip(ev, tickerTipHtml(r, "Click to open Deep Dive →")));
    el.addEventListener("mouseleave", hideTip);
    el.addEventListener("click", () => { state.selectedTicker = r.ticker; renderAll(); navigatePage("deepdive"); });
  });
}

function renderDeepDive(rows) {
  const row = rows.find(r => r.ticker === state.selectedTicker) || rows[0];
  if (!row) return;
  const mut = cMuted(), txt = cText(), grd = cGrid();

  document.getElementById("ddHeroBar").innerHTML = `
    <div style="display:flex;align-items:center;gap:12px;">
      ${monoBadge(row.ticker, row.asset_name, true)}
      <div>
        <div style="font-size:17px;font-weight:800;">${row.ticker} <span style="font-weight:500;color:var(--muted);font-size:13.5px;">${esc(row.asset_name)} · ${esc(row.local_name)}</span></div>
        <div class="card-sub">${esc(row.sector)} · Crowd target: ${row.sr_levels.crowd_target_median ? `${fmtPx(row.sr_levels.crowd_target_low, row.currency)}–${fmtPx(row.sr_levels.crowd_target_high, row.currency)} (med ${fmtPx(row.sr_levels.crowd_target_median, row.currency)})` : '—'}</div>
      </div>
    </div>
    <div class="dd-metrics">
      <div class="dd-m">Current Price<strong>${fmtPx(row.current_price, row.currency)}</strong></div>
      <div class="dd-m">n+1 Target<strong style="color:${row.prediction.predicted_return_pct>=0?'var(--bull-text)':'var(--bear-text)'}">${fmtPx(row.prediction.predicted_close_n1, row.currency)} (${row.prediction.predicted_return_pct>=0?'+':''}${row.prediction.predicted_return_pct.toFixed(2)}%)</strong></div>
      <div class="dd-m">S1 / R1<strong><span style="color:var(--bull-text);">${fmtPx(row.sr_levels.support_levels?.[0], row.currency)}</span> / <span style="color:var(--bear-text);">${fmtPx(row.sr_levels.resistance_levels?.[0], row.currency)}</span></strong></div>
      <div class="dd-m">Sentiment<strong><span class="badge ${row.f_dir}">${row.f_combined>=0?'+':''}${row.f_combined.toFixed(2)} ${row.f_dir}</span></strong></div>
      <div class="dd-m">Position<strong><span class="badge ${row.dominant_position}">${row.dominant_position}</span></strong></div>
    </div>`;

  // Smart Money Concepts (SMC) Deep-Dive Card
  const smc = row.smc || null;
  document.getElementById("smcTitle").textContent = `${row.ticker} — Smart Money Structure (SMC)`;
  if (!smc) {
    document.getElementById("smcBadges").innerHTML = "";
    document.getElementById("smcBody").innerHTML = `<div class="card-sub">Insufficient OHLCV bars for SMC structure.</div>`;
  } else {
    const zCol = smc.price_zone === "DISCOUNT" ? "BULLISH" : (smc.price_zone === "PREMIUM" ? "BEARISH" : "NEUTRAL");
    const bCol = smc.structure_bias === "BULLISH" ? "BULLISH" : (smc.structure_bias === "BEARISH" ? "BEARISH" : "NEUTRAL");
    document.getElementById("smcBadges").innerHTML = `<span class="badge ${bCol}">Bias: ${smc.structure_bias}</span><span class="badge ${zCol}">${smc.price_zone} (${smc.range_position_pct.toFixed(0)}%)</span>`;

    const activeObs = (smc.order_blocks || []).filter(z => !z.mitigated).slice(0, 4);
    const activeFvgs = (smc.fair_value_gaps || []).filter(z => !z.mitigated).slice(0, 4);
    const evs = (smc.structure_events || []).slice(-4).reverse();

    document.getElementById("smcBody").innerHTML = `
      <div style="margin-bottom:14px;">
        <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--muted);margin-bottom:5px;">
          <span>Discount (${fmtPx(smc.range_low, row.currency)})</span>
          <span>Equilibrium (${fmtPx(smc.equilibrium, row.currency)})</span>
          <span>Premium (${fmtPx(smc.range_high, row.currency)})</span>
        </div>
        <div style="position:relative;height:10px;border-radius:99px;background:linear-gradient(90deg, rgba(16,185,129,0.35) 0%, rgba(245,158,11,0.28) 50%, rgba(239,68,68,0.35) 100%);">
          <div style="position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--muted);"></div>
          <div style="position:absolute;left:calc(${Math.max(2, Math.min(98, smc.range_position_pct))}% - 6px);top:-2px;width:14px;height:14px;border-radius:50%;background:var(--primary);border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.25);"></div>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;">
        <div style="background:var(--hover-bg);border:1px solid var(--border);border-radius:10px;padding:10px 12px;">
          <div style="font-size:11px;font-weight:700;color:var(--muted);text-transform:uppercase;margin-bottom:6px;">Active Order Blocks (${activeObs.length})</div>
          ${activeObs.length ? activeObs.map(z => `<div style="display:flex;justify-content:space-between;font-size:11.5px;padding:3px 0;border-bottom:1px solid var(--border-soft);">
            <span class="badge ${z.direction}" style="padding:1px 6px;font-size:9.5px;">${z.direction==='BULLISH'?'BULL':'BEAR'}</span>
            <strong>${fmtPx(z.low, row.currency)}–${fmtPx(z.high, row.currency)}</strong>
            <span class="card-sub">${z.strength.toFixed(0)}</span>
          </div>`).join("") : `<div class="card-sub">No active unmitigated OBs</div>`}
        </div>
        <div style="background:var(--hover-bg);border:1px solid var(--border);border-radius:10px;padding:10px 12px;">
          <div style="font-size:11px;font-weight:700;color:var(--muted);text-transform:uppercase;margin-bottom:6px;">Fair Value Gaps (${activeFvgs.length})</div>
          ${activeFvgs.length ? activeFvgs.map(z => `<div style="display:flex;justify-content:space-between;font-size:11.5px;padding:3px 0;border-bottom:1px solid var(--border-soft);">
            <span class="badge ${z.direction}" style="padding:1px 6px;font-size:9.5px;">${z.direction==='BULLISH'?'BULL':'BEAR'}</span>
            <strong>${fmtPx(z.low, row.currency)}–${fmtPx(z.high, row.currency)}</strong>
            <span class="card-sub">${z.fill_pct.toFixed(0)}%</span>
          </div>`).join("") : `<div class="card-sub">No open FVGs</div>`}
          <div style="margin-top:8px;font-size:11px;color:var(--muted);">
            EQH: <strong style="color:var(--bear-text);">${(smc.eqh_liquidity||[]).map(x=>fmtPx(x,row.currency)).join(', ') || '—'}</strong><br/>
            EQL: <strong style="color:var(--bull-text);">${(smc.eql_liquidity||[]).map(x=>fmtPx(x,row.currency)).join(', ') || '—'}</strong>
          </div>
        </div>
        <div style="background:var(--hover-bg);border:1px solid var(--border);border-radius:10px;padding:10px 12px;">
          <div style="font-size:11px;font-weight:700;color:var(--muted);text-transform:uppercase;margin-bottom:6px;">Recent BOS / CHoCH (${evs.length})</div>
          ${evs.length ? evs.map(e => `<div style="display:flex;justify-content:space-between;align-items:center;font-size:11.5px;padding:3px 0;border-bottom:1px solid var(--border-soft);">
            <span class="badge ${e.direction}" style="padding:1px 6px;font-size:9.5px;">${e.event_type}</span>
            <strong>${fmtPx(e.price, row.currency)}</strong>
            <span class="card-sub">${e.vol_confirmed ? 'VOL&#10003;' : e.volume_ratio.toFixed(1)+'x'}</span>
          </div>`).join("") : `<div class="card-sub">No recent breaks</div>`}
        </div>
      </div>`;
  }

  document.getElementById("ddDivTitle").textContent = `${row.ticker} — Source Divergence`;
  document.getElementById("ddDriverTitle").textContent = `${row.ticker} — Top Signal Drivers`;

  const absDiv = Math.abs(row.f_div);
  document.getElementById("divBadge").innerHTML = row.f_news_cnt && row.f_mentions
    ? `<span class="badge ${absDiv >= 0.25 ? 'BEARISH' : 'BULLISH'}">${absDiv >= 0.25 ? 'DIVERGENCE' : 'ALIGNED'} &Delta; ${row.f_div>=0?'+':''}${row.f_div.toFixed(2)}</span>`
    : '';
  const ents = Object.entries(row.f_src_scores);
  const dw = 460, dh = Math.max(120, ents.length * 46 + 34), dxMid = 240, dHalf = 128;
  document.getElementById("sourceDivergenceChart").innerHTML = ents.length
    ? `<svg viewBox="0 0 ${dw} ${dh}" width="100%" style="display:block;">
        <line x1="${dxMid}" y1="6" x2="${dxMid}" y2="${dh - 22}" stroke="${mut}" stroke-dasharray="4 3" opacity="0.5"/>
        ${ents.map(([src, sc], i) => {
          const y = 16 + i * 46, bw = Math.min(dHalf, Math.abs(sc) * dHalf), bx = sc >= 0 ? dxMid : dxMid - bw;
          const col = src === "exa_news" ? cPrimary() : dirColor(dirFromScore(sc));
          return `<g class="div-bar" data-src="${src}" data-sc="${sc.toFixed(3)}" style="cursor:help;">
                  <text x="4" y="${y + 16}" fill="${src === 'exa_news' ? cPrimary() : txt}" font-size="12" font-weight="600">${SRC_LABELS[src] || src}</text>
                  <rect x="${dxMid - dHalf}" y="${y + 4}" width="${dHalf * 2}" height="16" rx="8" fill="${grd}"/>
                  <rect x="${bx.toFixed(1)}" y="${y + 4}" width="${Math.max(3, bw).toFixed(1)}" height="16" rx="8" fill="${col}"/>
                  <text x="${dw - 4}" y="${y + 16}" fill="${txt}" font-size="11.5" font-weight="700" text-anchor="end">${sc>=0?'+':''}${sc.toFixed(2)}</text>
                  </g>`;
        }).join("")}
        <text x="${dxMid}" y="${dh - 4}" fill="${mut}" font-size="10" text-anchor="middle">Bearish (-1) &larr; 0 &rarr; Bullish (+1)</text>
      </svg>`
    : `<div class="card-sub" style="padding:28px;text-align:center;">Enable social and news sources to compare.</div>`;
  document.querySelectorAll(".div-bar").forEach(g => {
    const src = g.dataset.src, sc = Number(g.dataset.sc);
    const cnt = src === "exa_news" ? row.f_news_cnt : row.f_posts.filter(p => p.src === src).length;
    g.addEventListener("mousemove", ev => showTip(ev,
      `<div class="tip-head"><div class="tip-title">${esc(SRC_LABELS[src] || src)}</div><span class="badge ${dirFromScore(sc)}">${dirFromScore(sc)}</span></div>
       <div class="tip-grid"><div>Sentiment<b>${sc>=0?'+':''}${sc.toFixed(3)}</b></div><div>Items<b>${cnt}</b></div></div>
       <div class="tip-foot"><span style="color:var(--muted);">${src==='exa_news'?'Institutional News':'Retail Social Board'}</span><span>${row.ticker}</span></div>`
    ));
    g.addEventListener("mouseleave", hideTip);
  });

  // Signal drivers tab (with built-in language translation & per-post Original toggle)
  if (state.driverTab === "social") {
    const topP = row.f_posts.slice().sort((a, b) => b.eng - a.eng).slice(0, 5);
    document.getElementById("driversList").innerHTML = topP.length
      ? topP.map(p => {
          const dt = getDisplayText(p, false);
          const isShowingOrig = state.showOrigIds.has(p.id);
          const showToggle = state.targetLang !== "orig" && (p.lang !== state.targetLang);
          return `<div class="driver-item ${p.dir}">
            <div class="tr-body" data-tr-id="${esc(p.id)}" data-tr-text="${esc(p.txt)}">${esc(dt.text)}</div>
            <div class="driver-meta">
              <span style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
                <span class="badge ${p.dir}">${p.dir} ${p.s>=0?'+':''}${p.s.toFixed(2)}</span>
                <code>${SRC_LABELS[p.src]||p.src}</code>
                <span class="tr-badge" style="font-size:9.5px;padding:1px 6px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-weight:700;">${esc(dt.badge)}</span>
                ${showToggle ? `<a href="#" class="tr-toggle" data-id="${esc(p.id)}" style="font-size:10px;color:var(--muted);font-weight:600;">${isShowingOrig ? 'Translate' : 'Original'}</a>` : ''}
              </span>
              <span>&#9829; ${p.likes} &middot; &#8635; ${p.rep} &middot; flw ${p.flw.toLocaleString()} &middot; ${p.t.slice(5,16)}Z</span>
            </div>
          </div>`;
        }).join("")
      : `<div class="card-sub" style="padding:24px;text-align:center;">No matching social posts.</div>`;
  } else {
    const topN = row.f_news.slice().sort((a, b) => b.rel - a.rel).slice(0, 5);
    document.getElementById("driversList").innerHTML = topN.length
      ? topN.map(n => {
          const nid = n.title.slice(0, 32);
          const dt = getDisplayText(n, true);
          const isShowingOrig = state.showOrigIds.has(nid);
          const showToggle = state.targetLang !== "orig";
          return `<div class="driver-item ${n.dir}">
            <div><a href="${esc(n.url)}" target="_blank" rel="noopener" class="tr-body" data-tr-id="${esc(nid)}" data-tr-text="${esc(n.title)}">${esc(dt.text)}</a></div>
            <div class="driver-meta">
              <span style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
                <span class="badge ${n.dir}">${n.dir} ${n.s>=0?'+':''}${n.s.toFixed(2)}</span>
                <code>${esc(n.dom||n.prov)}</code>
                <span class="tr-badge" style="font-size:9.5px;padding:1px 6px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-weight:700;">${esc(dt.badge)}</span>
                ${showToggle ? `<a href="#" class="tr-toggle" data-id="${esc(nid)}" style="font-size:10px;color:var(--muted);font-weight:600;">${isShowingOrig ? 'Translate' : 'Original'}</a>` : ''}
              </span>
              <span>rel ${(n.rel*100).toFixed(0)}% &middot; ${n.t.slice(5,16)}Z</span>
            </div>
          </div>`;
        }).join("")
      : `<div class="card-sub" style="padding:24px;text-align:center;">No matching news articles.</div>`;
  }
  document.querySelectorAll(".tr-toggle").forEach(a => a.addEventListener("click", ev => {
    ev.preventDefault();
    const id = a.dataset.id;
    if (state.showOrigIds.has(id)) state.showOrigIds.delete(id);
    else state.showOrigIds.add(id);
    renderDeepDive(window.__CURRENT_ROWS__ || []);
  }));
  hydrateVisibleTranslations(row);
}

function renderValidation(rows) {
  const mut = cMuted(), txt = cText(), grd = cGrid(), pri = cPrimary();

  // Cost-Aware Backtest KPI strip, Equity Curve & Fee Sensitivity / Bootstrap CI
  if (BACKTEST && BACKTEST.n_bars > 0) {
    const boot = BACKTEST.bootstrap || {};
    const vCls = (boot.verdict || "").includes("SIGNIFICANT (p < 0.05)") ? "BULLISH" : ((boot.verdict || "").includes("MARGINAL") ? "NEUTRAL" : "BEARISH");
    document.getElementById("btVerdictBadge").innerHTML = `<span class="badge ${vCls}">${esc(boot.verdict || "NOT SIGNIFICANT")}</span>`;
    document.getElementById("btKpiRow").innerHTML = `
      <div class="kpi-card"><div class="kpi-lbl">Net Return (After Fees)</div><div class="kpi-val" style="color:${BACKTEST.net_return_pct>=0?'var(--bull-text)':'var(--bear-text)'};">${BACKTEST.net_return_pct>=0?'+':''}${BACKTEST.net_return_pct.toFixed(2)}%</div><div class="kpi-sub">Gross ${BACKTEST.gross_return_pct>=0?'+':''}${BACKTEST.gross_return_pct.toFixed(2)}% &middot; B&amp;H ${BACKTEST.buy_hold_return_pct>=0?'+':''}${BACKTEST.buy_hold_return_pct.toFixed(2)}%</div></div>
      <div class="kpi-card"><div class="kpi-lbl">Fee Drag / Turnover</div><div class="kpi-val" style="color:var(--neu-text);">-${BACKTEST.total_fees_pct.toFixed(2)}%</div><div class="kpi-sub">${BACKTEST.trade_count} trades &middot; Win ${BACKTEST.win_rate_pct.toFixed(1)}%</div></div>
      <div class="kpi-card"><div class="kpi-lbl">Max Drawdown / Sharpe</div><div class="kpi-val" style="color:var(--bear-text);">${BACKTEST.max_drawdown_pct.toFixed(2)}%</div><div class="kpi-sub">Net Sharpe ${BACKTEST.sharpe_net.toFixed(2)} (Gross ${BACKTEST.sharpe_gross.toFixed(2)})</div></div>
      <div class="kpi-card"><div class="kpi-lbl">Bootstrap p-value (vs 50%)</div><div class="kpi-val" style="color:var(--primary);">p = ${(boot.p_value_dir_acc ?? 1).toFixed(3)}</div><div class="kpi-sub">95% CI: ${(boot.dir_acc_ci95_low ?? 50).toFixed(1)}%–${(boot.dir_acc_ci95_high ?? 50).toFixed(1)}%</div></div>
    `;

    // Equity Curve SVG
    const ec = BACKTEST.equity_curve || [];
    const ew = 520, eh = 225, epl = 48, epr = 18, ept = 22, epb = 32;
    if (ec.length >= 2) {
      const allE = ec.flatMap(d => [d.net, d.gross, d.bh]);
      const mnE = Math.min(...allE) * 0.996, mxE = Math.max(...allE) * 1.004;
      const sxE = i => epl + (i / (ec.length - 1)) * (ew - epl - epr);
      const syE = v => ept + ((mxE - v) / Math.max(1e-6, mxE - mnE)) * (eh - ept - epb);
      const dNet = smoothPath(ec.map((d, i) => [sxE(i), syE(d.net)]));
      const dGrs = smoothPath(ec.map((d, i) => [sxE(i), syE(d.gross)]));
      const dBh = smoothPath(ec.map((d, i) => [sxE(i), syE(d.bh)]));
      document.getElementById("equityCurveChart").innerHTML = `<svg viewBox="0 0 ${ew} ${eh}" width="100%" style="display:block;">
        <line x1="${epl}" y1="${syE(100)}" x2="${ew - epr}" y2="${syE(100)}" stroke="${mut}" stroke-dasharray="3 3" opacity="0.4"/>
        <path d="${dBh}" fill="none" stroke="#94a3b8" stroke-width="1.5" opacity="0.8"/>
        <path d="${dGrs}" fill="none" stroke="#10b981" stroke-width="1.6" stroke-dasharray="4 3"/>
        <path d="${dNet}" fill="none" stroke="${pri}" stroke-width="2.2"/>
        <text x="${epl}" y="13" fill="${mut}" font-size="9.5"><tspan fill="${pri}" font-weight="700">&#8212; Net (fees)</tspan> &middot; <tspan fill="#10b981" font-weight="600">-- Gross</tspan> &middot; <tspan fill="#94a3b8">Buy &amp; Hold</tspan></text>
        <text x="${epl - 6}" y="${syE(mxE) + 4}" fill="${mut}" font-size="9.5" text-anchor="end">${mxE.toFixed(1)}</text>
        <text x="${epl - 6}" y="${syE(mnE) + 4}" fill="${mut}" font-size="9.5" text-anchor="end">${mnE.toFixed(1)}</text>
        <text x="${epl}" y="${eh - 9}" fill="${mut}" font-size="9.5">${ec[0].t.slice(5,10)} UTC</text>
        <text x="${ew - epr}" y="${eh - 9}" fill="${mut}" font-size="9.5" text-anchor="end">${ec[ec.length-1].t.slice(5,10)} UTC</text>
      </svg>`;
    }

    // Fee Sensitivity Sweep SVG
    const fs = BACKTEST.fee_sensitivity || [];
    const fw = 520, fh = 225, fpl = 46, fpr = 18, fpt = 26, fpb = 40;
    if (fs.length) {
      const vals = fs.map(x => x.net_return_pct);
      const loF = Math.min(0, ...vals) - 0.5, hiF = Math.max(0.5, ...vals) + 0.5;
      const syF = v => fpt + ((hiF - v) / Math.max(1e-6, hiF - loF)) * (fh - fpt - fpb);
      const y0 = syF(0);
      const bwF = 44, stF = (fw - fpl - fpr) / fs.length;
      document.getElementById("feeSensitivityChart").innerHTML = `<svg viewBox="0 0 ${fw} ${fh}" width="100%" style="display:block;">
        <line x1="${fpl}" y1="${y0}" x2="${fw - fpr}" y2="${y0}" stroke="${mut}" stroke-width="1"/>
        <text x="${fpl}" y="14" fill="${mut}" font-size="9.5">Net OOS return by round-trip fee (bps) &middot; Dir. Acc 95% CI: ${(boot.dir_acc_ci95_low??50).toFixed(1)}%–${(boot.dir_acc_ci95_high??50).toFixed(1)}%</text>
        ${fs.map((x, i) => {
          const cx = fpl + stF * i + stF / 2;
          const yV = syF(x.net_return_pct);
          const top = Math.min(y0, yV), hBar = Math.max(2, Math.abs(yV - y0));
          const col = x.net_return_pct >= 0 ? "#10b981" : "#ef4444";
          return `<rect x="${cx - bwF/2}" y="${top}" width="${bwF}" height="${hBar}" rx="5" fill="${col}" opacity="0.86"/>
                  <text x="${cx}" y="${x.net_return_pct >= 0 ? top - 5 : top + hBar + 12}" fill="${txt}" font-size="9.5" font-weight="700" text-anchor="middle">${x.net_return_pct>=0?'+':''}${x.net_return_pct.toFixed(1)}%</text>
                  <text x="${cx}" y="${fh - 10}" fill="${mut}" font-size="9.5" text-anchor="middle">${x.fee_bps} bps</text>`;
        }).join("")}
      </svg>`;
    }
  } else {
    document.getElementById("btKpiRow").innerHTML = "";
    document.getElementById("equityCurveChart").innerHTML = `<div class="card-sub" style="padding:32px;text-align:center;">No backtest data available.</div>`;
    document.getElementById("feeSensitivityChart").innerHTML = "";
  }

  const w = 520, h = 235, pl = 46, pr = 16, pt = 26, pb = 48;
  const maxA = Math.max(62, ...GLOBAL_METRICS.map(m => m.directional_accuracy_pct)) + 6;
  const barW = 68, step = (w - pl - pr) / Math.max(1, GLOBAL_METRICS.length);
  const yOf = v => pt + ((maxA - v) / maxA) * (h - pt - pb);
  const cols = ["#cbd5e1", "#93c5fd", "#818cf8", pri];

  document.getElementById("baselineChart").innerHTML = `<svg viewBox="0 0 ${w} ${h}" width="100%" style="display:block;">
    <line x1="${pl}" y1="${yOf(50)}" x2="${w - pr}" y2="${yOf(50)}" stroke="#f59e0b" stroke-dasharray="4 3" stroke-width="1.3"/>
    <text x="${pl - 6}" y="${yOf(50) + 3.5}" fill="#d97706" font-size="9.5" font-weight="700" text-anchor="end">50%</text>
    <text x="${pl}" y="14" fill="${mut}" font-size="10">Dashed line = 50% coin-flip Naive baseline (P<tspan baseline-shift="sub" font-size="8">n+1</tspan> = P<tspan baseline-shift="sub" font-size="8">n</tspan>)</text>
    ${GLOBAL_METRICS.map((m, i) => {
      const cx = pl + step * i + step / 2, top = yOf(m.directional_accuracy_pct), bh = (h - pb) - top;
      const lbl = m.model_name.replace(" (Random Walk)", "").replace("Tech + Sentiment", "Tech+Sent").replace("Technical Only", "Tech Only");
      return `<g class="mod-bar" data-mi="${i}" style="cursor:help;">
              <rect x="${cx - barW/2}" y="${top}" width="${barW}" height="${bh}" rx="7" fill="${cols[i % cols.length]}"/>
              <text x="${cx}" y="${top - 6}" fill="${txt}" font-size="11" font-weight="700" text-anchor="middle">${m.directional_accuracy_pct.toFixed(1)}%</text>
              <text x="${cx}" y="${h - pb + 15}" fill="${txt}" font-size="10" font-weight="600" text-anchor="middle">${lbl}</text>
              <text x="${cx}" y="${h - pb + 29}" fill="${mut}" font-size="9.5" text-anchor="middle">IC ${m.spearman_ic>=0?'+':''}${m.spearman_ic.toFixed(3)}</text>
            </g>`;
    }).join("")}
  </svg>`;
  document.querySelectorAll(".mod-bar").forEach(g => {
    const m = GLOBAL_METRICS[Number(g.dataset.mi)];
    g.addEventListener("mousemove", ev => showTip(ev,
      `<div class="tip-head"><div class="tip-title">${esc(m.model_name)}</div></div>
       <div class="tip-grid">
         <div>Dir. Acc<b style="color:${m.directional_accuracy_pct>50?'var(--bull-text)':'var(--text)'}">${m.directional_accuracy_pct.toFixed(2)}%</b></div>
         <div>Spearman IC<b>${m.spearman_ic>=0?'+':''}${m.spearman_ic.toFixed(4)}</b></div>
         <div>MAPE<b>${m.mape_pct.toFixed(3)}%</b></div>
         <div>OOS Bars<b>${m.n_oos_samples}</b></div>
         <div>MAE<b>${m.mae.toFixed(2)}</b></div>
         <div>RMSE<b>${m.rmse.toFixed(2)}</b></div>
       </div>`
    ));
    g.addEventListener("mouseleave", hideTip);
  });

  const ow = 520, oh = 235, opl = 56, opr = 18, opt = 22, opb = 34;
  if (state.oosMode === "series") {
    const det = DETAILS[state.selectedTicker] || { oos_series: [] };
    const tInfo = SUMMARIES.find(s => s.ticker === state.selectedTicker) || { currency: "HKD" };
    const ser = det.oos_series || [];
    if (ser.length < 2) {
      document.getElementById("actualVsPredChart").innerHTML = `<div class="card-sub" style="padding:48px;text-align:center;">Insufficient OOS series.</div>`;
    } else {
      const allV = ser.flatMap(d => [d.act, d.pred]);
      const mn = Math.min(...allV) * 0.996, mx = Math.max(...allV) * 1.004;
      const sx = i => opl + (i / (ser.length - 1)) * (ow - opl - opr);
      const sy = v => opt + ((mx - v) / Math.max(1e-6, mx - mn)) * (oh - opt - opb);
      const aD = smoothPath(ser.map((d, i) => [sx(i), sy(d.act)]));
      const pD = smoothPath(ser.map((d, i) => [sx(i), sy(d.pred)]));
      document.getElementById("actualVsPredChart").innerHTML = `<svg viewBox="0 0 ${ow} ${oh}" width="100%" style="display:block;">
        <line x1="${opl}" y1="${sy(mx)}" x2="${ow - opr}" y2="${sy(mx)}" stroke="${grd}"/>
        <line x1="${opl}" y1="${sy((mx+mn)/2)}" x2="${ow - opr}" y2="${sy((mx+mn)/2)}" stroke="${grd}"/>
        <line x1="${opl}" y1="${sy(mn)}" x2="${ow - opr}" y2="${sy(mn)}" stroke="${grd}"/>
        <path d="${aD}" fill="none" stroke="${pri}" stroke-width="1.9"/>
        <path d="${pD}" fill="none" stroke="#f59e0b" stroke-width="1.7" stroke-dasharray="4 3"/>
        <text x="${opl}" y="13" fill="${mut}" font-size="10">${state.selectedTicker} &middot; <tspan fill="${pri}" font-weight="600">&#8212; Actual Close</tspan> &middot; <tspan fill="#d97706" font-weight="600">-- Predicted</tspan></text>
        <text x="${opl - 7}" y="${sy(mx) + 4}" fill="${mut}" font-size="9.5" text-anchor="end">${fmtPx(mx, tInfo.currency)}</text>
        <text x="${opl - 7}" y="${sy(mn) + 4}" fill="${mut}" font-size="9.5" text-anchor="end">${fmtPx(mn, tInfo.currency)}</text>
        <text x="${opl}" y="${oh - 10}" fill="${mut}" font-size="9.5">${ser[0].t.slice(5,10)} UTC</text>
        <text x="${ow - opr}" y="${oh - 10}" fill="${mut}" font-size="9.5" text-anchor="end">${ser[ser.length-1].t.slice(5,10)} UTC</text>
      </svg>`;
    }
  } else {
    const pts = rows.flatMap(r => (DETAILS[r.ticker]?.oos_series || []).slice(0, 45).map(d => ({ a: d.act_ret, p: d.pred_ret })));
    const xL = 4.0, yL = Math.max(0.55, ...pts.map(d => Math.abs(d.p))) * 1.15;
    const sx = v => opl + ((Math.max(-xL, Math.min(xL, v)) + xL) / (2 * xL)) * (ow - opl - opr);
    const sy = v => opt + ((yL - Math.max(-yL, Math.min(yL, v))) / (2 * yL)) * (oh - opt - opb);
    document.getElementById("actualVsPredChart").innerHTML = `<svg viewBox="0 0 ${ow} ${oh}" width="100%" style="display:block;">
      <line x1="${opl}" y1="${sy(0)}" x2="${ow - opr}" y2="${sy(0)}" stroke="${grd}" stroke-width="1.2"/>
      <line x1="${sx(0)}" y1="${opt}" x2="${sx(0)}" y2="${oh - opb}" stroke="${grd}" stroke-width="1.2"/>
      <line x1="${sx(-yL)}" y1="${sy(-yL)}" x2="${sx(yL)}" y2="${sy(yL)}" stroke="${pri}" stroke-dasharray="4 3" opacity="0.5"/>
      ${pts.map(d => `<circle cx="${sx(d.a).toFixed(1)}" cy="${sy(d.p).toFixed(1)}" r="2.4" fill="${Math.sign(d.a) === Math.sign(d.p) ? '#10b981' : '#ef4444'}" opacity="0.55"/>`).join("")}
      <text x="${(opl + ow - opr)/2}" y="${oh - 9}" fill="${mut}" font-size="10" text-anchor="middle">Actual OOS Return (%)</text>
    </svg>`;
  }

  document.getElementById("oosScorecardBody").innerHTML = rows.map(r => {
    const ms = DETAILS[r.ticker]?.oos_metrics || [];
    const ml = ms.find(m => m.model_name.includes("Ensemble")) || { n_oos_samples: 0, rmse: 0, mae: 0, mape_pct: 0, directional_accuracy_pct: 50, spearman_ic: 0 };
    const nv = ms.find(m => m.model_name.includes("Naive")) || { directional_accuracy_pct: 50 };
    const d = ml.directional_accuracy_pct - nv.directional_accuracy_pct;
    return `<tr>
      <td><strong>${r.ticker}</strong> <span class="card-sub">${esc(r.asset_name)}</span></td>
      <td><code>${r.exchange}</code></td>
      <td>${ml.n_oos_samples}</td>
      <td>${fmtPx(ml.rmse, r.currency)}</td>
      <td>${fmtPx(ml.mae, r.currency)}</td>
      <td>${ml.mape_pct.toFixed(3)}%</td>
      <td>${nv.directional_accuracy_pct.toFixed(1)}%</td>
      <td><strong>${ml.directional_accuracy_pct.toFixed(1)}%</strong></td>
      <td class="${d >= 0 ? 'pos-txt' : 'neg-txt'}">${d >= 0 ? '+' : ''}${d.toFixed(1)}%</td>
      <td>${ml.spearman_ic >= 0 ? '+' : ''}${ml.spearman_ic.toFixed(3)}</td>
    </tr>`;
  }).join("");
}

const EVENT_LABELS = {
  ALL: "All Events",
  CENTRAL_BANK_MACRO: "Central Banks",
  WAR_GEOPOLITICS: "War / Geo",
  TARIFF_SANCTIONS: "Tariffs",
  BOARD_INSIDER_CEO: "Board / CEO",
  PRODUCT_LAUNCH: "Product Launch",
  LAYOFFS_RESTRUCTURE: "Layoffs",
  REGULATORY_LEGAL: "Regulatory",
  EARNINGS_GUIDANCE: "Earnings",
  BUYBACK_DIVIDEND: "Buybacks",
};

function renderMacroPage(rows) {
  if (!MACRO || (!MACRO.cross_assets?.length && !MACRO.events?.length && !MACRO.ticker_macro_risk?.length)) {
    document.getElementById("macroRegimeCard").innerHTML = `<div class="card-sub">No macro context available for this run.</div>`;
    return;
  }
  const rCls = MACRO.regime === "RISK-ON" ? "BULLISH" : (MACRO.regime === "RISK-OFF" ? "BEARISH" : "NEUTRAL");
  const gaugePct = Math.max(2, Math.min(98, (MACRO.global_risk_score + 100) / 2));
  document.getElementById("macroRegimeCard").innerHTML = `
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px;">
      <div>
        <div class="card-sub">Global Cross-Asset Risk Regime (Gold &middot; DXY &middot; US 10Y &middot; VIX &middot; Oil &middot; FX &middot; Indices)</div>
        <div style="font-size:24px;font-weight:800;margin-top:2px;">${MACRO.global_risk_score >= 0 ? '+' : ''}${MACRO.global_risk_score.toFixed(1)} <span style="font-size:13px;font-weight:500;color:var(--muted);">/ 100</span></div>
        <div style="font-size:12.5px;color:var(--text-secondary);margin-top:3px;">${esc(MACRO.regime_summary)}</div>
      </div>
      <span class="badge ${rCls}" style="font-size:13px;padding:7px 14px;">${MACRO.regime}</span>
    </div>
    <div style="position:relative;height:11px;border-radius:99px;background:linear-gradient(90deg, rgba(239,68,68,0.4) 0%, rgba(245,158,11,0.3) 50%, rgba(16,185,129,0.4) 100%);">
      <div style="position:absolute;left:50%;top:0;bottom:0;width:1px;background:var(--muted);"></div>
      <div style="position:absolute;left:calc(${gaugePct}% - 7px);top:-2px;width:15px;height:15px;border-radius:50%;background:var(--primary);border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,0.25);"></div>
    </div>
    <div style="display:flex;justify-content:space-between;font-size:10.5px;color:var(--muted);margin-top:5px;">
      <span>Risk-Off (-100: Gold/USD/VIX spike)</span><span>Neutral (0)</span><span>Risk-On (+100: Equities rally)</span>
    </div>`;

  // Cross-asset cards
  document.getElementById("crossAssetGrid").innerHTML = (MACRO.cross_assets || []).map(c => {
    const col = c.risk_signal === "RISK-ON" ? "#10b981" : (c.risk_signal === "RISK-OFF" ? "#ef4444" : "#f59e0b");
    const cls = c.risk_signal === "RISK-ON" ? "BULLISH" : (c.risk_signal === "RISK-OFF" ? "BEARISH" : "NEUTRAL");
    return `<div class="kpi-card" style="display:flex;flex-direction:column;gap:8px;" data-macro-note="${esc(c.note)}">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">
        <div><div class="kpi-lbl">${esc(c.name)}</div><div style="font-size:10px;color:var(--dim);font-family:ui-monospace,monospace;">${esc(c.symbol)}</div></div>
        <span class="badge ${cls}" style="font-size:9.5px;">${c.risk_signal}</span>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:flex-end;gap:8px;">
        <div>
          <div style="font-size:20px;font-weight:800;">${c.last_price.toLocaleString("en-US")}</div>
          <div style="font-size:11.5px;font-weight:600;color:${c.change_10d_pct>=0?'var(--text-secondary)':'var(--muted)'};">
            1D: <span class="${c.change_1d_pct>=0?'pos-txt':'neg-txt'}">${c.change_1d_pct>=0?'+':''}${c.change_1d_pct.toFixed(2)}%</span> &middot;
            10D: <span class="${c.change_10d_pct>=0?'pos-txt':'neg-txt'}">${c.change_10d_pct>=0?'+':''}${c.change_10d_pct.toFixed(2)}%</span>
          </div>
        </div>
        ${miniSpark(c.sparkline, col)}
      </div>
    </div>`;
  }).join("");
  document.querySelectorAll("#crossAssetGrid [data-macro-note]").forEach(el => {
    el.addEventListener("mousemove", ev => showTip(ev, `<div class="tip-title">${el.querySelector('.kpi-lbl').textContent}</div><div style="color:var(--muted);margin-top:4px;line-height:1.45;">${esc(el.dataset.macroNote)}</div>`));
    el.addEventListener("mouseleave", hideTip);
  });

  // Country exposure stacked bars
  const visibleTickers = new Set(rows.map(r => r.ticker));
  const geoRows = (MACRO.ticker_macro_risk || []).filter(g => visibleTickers.has(g.ticker));
  document.getElementById("geoMatrixBody").innerHTML = geoRows.map(g => {
    const cn = g.geo_exposure.china_hk || 0, us = g.geo_exposure.us || 0, kr = g.geo_exposure.korea || 0, rw = g.geo_exposure.row || 0;
    const fCol = g.macro_fit_score >= 10 ? "BULLISH" : (g.macro_fit_score <= -10 ? "BEARISH" : "NEUTRAL");
    return `<div style="display:grid;grid-template-columns:165px 1fr 120px 185px;align-items:center;gap:14px;padding:9px 0;border-bottom:1px solid var(--border-soft);font-size:12px;">
      <div><strong>${esc(g.ticker)}</strong> <span class="card-sub">${esc(g.exchange)}</span><div class="card-sub">${esc(g.asset_name)}</div></div>
      <div>
        <div style="display:flex;height:14px;border-radius:7px;overflow:hidden;background:var(--chip-bg);">
          ${cn ? `<div style="width:${cn}%;background:#ef4444;" title="China/HK ${cn}%"></div>` : ''}
          ${us ? `<div style="width:${us}%;background:#5750f1;" title="US ${us}%"></div>` : ''}
          ${kr ? `<div style="width:${kr}%;background:#10b981;" title="Korea ${kr}%"></div>` : ''}
          ${rw ? `<div style="width:${rw}%;background:#94a3b8;" title="Rest of World ${rw}%"></div>` : ''}
        </div>
        <div style="font-size:10px;color:var(--muted);margin-top:3px;">CN/HK ${cn}% &middot; US ${us}% &middot; KR ${kr}% &middot; Global ${rw}%</div>
      </div>
      <div style="text-align:right;"><span class="badge ${fCol}">Fit ${g.macro_fit_score>=0?'+':''}${g.macro_fit_score.toFixed(0)}</span><div class="card-sub">${g.event_count} events (${g.event_shock_score>=0?'+':''}${g.event_shock_score.toFixed(2)})</div></div>
      <div style="text-align:right;font-size:11px;color:var(--text-secondary);font-weight:600;">${esc(g.key_risk_tag)}</div>
    </div>`;
  }).join("");

  // Event filter pills
  const catsPresent = ["ALL", ...new Set((MACRO.events || []).map(e => e.category))];
  document.getElementById("eventFilterPills").innerHTML = catsPresent.map(c =>
    `<span class="src-pill ${state.eventCat === c ? 'active' : ''}" data-ec="${c}">${EVENT_LABELS[c] || c}</span>`
  ).join("");
  document.querySelectorAll("#eventFilterPills .src-pill").forEach(p => p.addEventListener("click", () => {
    state.eventCat = p.dataset.ec; renderMacroPage(rows);
  }));

  const evs = (MACRO.events || []).filter(e => state.eventCat === "ALL" || e.category === state.eventCat);
  document.getElementById("macroEventsList").innerHTML = evs.length
    ? evs.map(e => `<div class="driver-item ${e.direction}">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
          <a href="${esc(e.url || '#')}" target="_blank" rel="noopener">${esc(e.title)}</a>
          <span class="badge ${e.direction}" style="flex-shrink:0;">Sev ${e.severity}/5</span>
        </div>
        <div class="driver-meta">
          <span style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
            <code>${esc(EVENT_LABELS[e.category] || e.category)}</code>
            <code>${esc(e.ticker)}</code>
            <span style="font-weight:700;color:${dirColor(e.direction)};">Impact ${e.impact_score>=0?'+':''}${e.impact_score.toFixed(2)}</span>
          </span>
          <span>${esc(e.source)} &middot; ${String(e.timestamp_utc).slice(5, 16).replace('T', ' ')}Z</span>
        </div>
      </div>`).join("")
    : `<div class="card-sub" style="padding:24px;text-align:center;">No events match this filter.</div>`;
}

function renderAll() {
  renderControls();
  const rows = sortRows(computeFilteredRows());
  window.__CURRENT_ROWS__ = rows;
  if (rows.length && !rows.some(r => r.ticker === state.selectedTicker)) state.selectedTicker = rows[0].ticker;
  renderTickerStrip(rows);
  renderHeroAndWatchlist(rows);
  renderKPIs(rows);
  renderPulseAndMarket(rows);
  renderComparisons(rows);
  renderDeepDive(rows);
  renderValidation(rows);
  renderMacroPage(rows);
}

function downloadCsv() {
  const rows = window.__CURRENT_ROWS__ || [];
  const cols = ["exchange","ticker","asset_name","currency","current_price","predicted_close_n1","predicted_return_pct","social_mentions","news_count","weighted_sentiment","direction","support_1","resistance_1","suggested_position","ml_dir_acc_pct"];
  const lines = [cols.join(",")];
  rows.forEach(r => lines.push([
    r.exchange, r.ticker, `"${r.asset_name.replace(/"/g, '""')}"`, r.currency,
    r.current_price, r.prediction.predicted_close_n1, r.prediction.predicted_return_pct,
    r.f_mentions, r.f_news_cnt, r.f_combined.toFixed(3), r.f_dir,
    r.sr_levels.support_levels?.[0] ?? "", r.sr_levels.resistance_levels?.[0] ?? "",
    r.dominant_position, r.f_ml_acc.toFixed(2)
  ].join(",")));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" }));
  a.download = `sentiment_summary_${state.exchange.toLowerCase()}.csv`;
  a.click();
}

// Wire UI
document.querySelectorAll("#exSelector button").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll("#exSelector button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); state.exchange = btn.dataset.ex; state.filterSingleTicker = "ALL"; renderAll();
}));
document.getElementById("searchInput").addEventListener("input", e => { state.search = e.target.value; renderAll(); });
document.getElementById("tickerSelect").addEventListener("change", e => {
  state.filterSingleTicker = e.target.value; if (e.target.value !== "ALL") state.selectedTicker = e.target.value; renderAll();
});
document.getElementById("sortSelect").addEventListener("change", e => { state.sortBy = e.target.value; renderAll(); });
document.querySelectorAll("th[data-sort]").forEach(th => th.addEventListener("click", () => {
  state.sortBy = th.dataset.sort; document.getElementById("sortSelect").value = th.dataset.sort; renderAll();
}));
document.getElementById("dateStart").addEventListener("input", e => { state.dateStartIdx = Math.min(Number(e.target.value), state.dateEndIdx); renderAll(); });
document.getElementById("dateEnd").addEventListener("input", e => { state.dateEndIdx = Math.max(Number(e.target.value), state.dateStartIdx); renderAll(); });
document.querySelectorAll("#priceModeToggle button").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll("#priceModeToggle button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); state.priceMode = btn.dataset.mode; renderHeroAndWatchlist(window.__CURRENT_ROWS__ || []);
}));
document.querySelectorAll("#pulseTabs button").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll("#pulseTabs button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); state.pulseTab = btn.dataset.pulse; renderPulseAndMarket(window.__CURRENT_ROWS__ || []);
}));
document.querySelectorAll("#driverTabs button").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll("#driverTabs button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); state.driverTab = btn.dataset.drv; renderDeepDive(window.__CURRENT_ROWS__ || []);
}));
document.querySelectorAll("#oosModeToggle button").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll("#oosModeToggle button").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); state.oosMode = btn.dataset.mode; renderValidation(window.__CURRENT_ROWS__ || []);
}));
document.querySelectorAll(".nav-item[data-page]").forEach(btn => btn.addEventListener("click", () => {
  navigatePage(btn.dataset.page);
}));
document.getElementById("jumpMarketBtn").addEventListener("click", () => navigatePage("market"));
document.querySelectorAll(".info-dot[data-info]").forEach(el => {
  el.addEventListener("mousemove", ev => showTip(ev, `<div class="tip-title" style="margin-bottom:4px;">Metric Details</div><div style="color:var(--muted);line-height:1.45;">${esc(el.dataset.info)}</div>`));
  el.addEventListener("mouseleave", hideTip);
});
document.getElementById("langSelect").addEventListener("change", e => {
  state.targetLang = e.target.value;
  state.showOrigIds.clear();
  renderDeepDive(window.__CURRENT_ROWS__ || []);
});
document.getElementById("themeToggle").addEventListener("click", () => { document.body.classList.toggle("dark"); renderAll(); });
document.getElementById("sidebarCsvBtn").addEventListener("click", downloadCsv);
document.getElementById("tableCsvBtn").addEventListener("click", downloadCsv);
document.getElementById("exportCsvBtn").addEventListener("click", downloadCsv);
document.getElementById("exportHtmlBtn").addEventListener("click", () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([document.documentElement.outerHTML], { type: "text/html;charset=utf-8;" }));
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
    backtest: Optional[Any] = None,
    macro_context: Optional[Any] = None,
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
        backtest_json=json.dumps(backtest.model_dump(mode="json") if backtest is not None else {}, ensure_ascii=False),
        macro_json=json.dumps(macro_context.model_dump(mode="json") if macro_context is not None else {}, ensure_ascii=False),
        sync_json=json.dumps(meta, ensure_ascii=False),
        dates_json=json.dumps(all_dates, ensure_ascii=False),
    )
    output_path.write_text(html, encoding="utf-8")
    return output_path

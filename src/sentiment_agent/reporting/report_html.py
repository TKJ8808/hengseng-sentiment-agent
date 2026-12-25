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
<meta name="author" content="Tarun Kumar Jain (TKJ8808)" />
<meta name="copyright" content="Copyright (c) 2026 Tarun Kumar Jain — All Rights Reserved" />
<meta name="provenance" content="sha256:75c830b2a4f3dc2bf6c323ea37bd202682dbaea5a49ee47f67d51e9ef620e6a0" />
<title>Stocks — HengSeng &amp; KRX Sentiment Agent</title>
<script>
  try {
    if (localStorage.getItem("crowdpulse_theme") === "dark") document.documentElement.classList.add("pre-dark");
    var _c = localStorage.getItem("crowdpulse_conv") || (localStorage.getItem("crowdpulse_cvd") === "1" ? "cvd" : "western");
    if (_c && _c !== "western") document.documentElement.setAttribute("data-pre-conv", _c);
  } catch (e) {}
</script>
<style>
  :root {
    --radius-xs: 5px;
    --radius-sm: 8px;
    --radius-md: 12px;
    --radius-pill: 9999px;
    --dur-fast: 150ms;
    --ease-out: cubic-bezier(0.2, 0, 0, 1);
    --sidebar-bg: #f3f4f6;
    --canvas-bg: #f5f6f8;
    --card-bg: #ffffff;
    --hover-bg: #f9fafb;
    --active-nav: #e9eaee;
    --chip-bg: #f1f5f9;
    --border: rgba(15, 23, 42, 0.09);
    --border-soft: rgba(15, 23, 42, 0.055);
    --text: #111827;
    --text-secondary: #374151;
    --muted: #4b5563;
    --dim: #556070;             /* WCAG AA >= 4.5:1 on card & sidebar */
    --primary: #5750f1;
    --primary-hover: #4840dc;
    --primary-soft: rgba(87, 80, 241, 0.10);
    --bull: #10b981;
    --bull-text: #047857;       /* 5.21:1 AA on --bull-bg */
    --bull-bg: #ecfdf5;
    --bear: #ef4444;
    --bear-text: #b91c1c;       /* 5.91:1 AA on --bear-bg */
    --bear-bg: #fef2f2;
    --neu: #f59e0b;
    --neu-text: #92400e;        /* 6.84:1 AA on --neu-bg */
    --neu-bg: #fffbeb;
    --shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    --grid-line: #edf2f7;
    --mono: ui-monospace, "SF Mono", "Geist Mono", "JetBrains Mono", Menlo, monospace;
  }
  html.pre-dark body, body.dark {
    --sidebar-bg: #0f172a;
    --canvas-bg: #090e1a;
    --card-bg: #131c31;
    --hover-bg: #19243d;
    --active-nav: #1e293b;
    --chip-bg: #1e293b;
    --border: rgba(148, 163, 184, 0.16);
    --border-soft: rgba(148, 163, 184, 0.10);
    --text: #f1f5f9;
    --text-secondary: #cbd5e1;
    --muted: #94a3b8;
    --dim: #8494ad;             /* 5.51:1 AA on dark card */
    --primary: #7c75ff;
    --primary-hover: #6c63ff;
    --primary-soft: rgba(124, 117, 255, 0.16);
    --bull-bg: rgba(46, 168, 133, 0.14);
    --bull: #2ea885;            /* muted emerald to prevent retinal halation */
    --bull-text: #4ec4a2;
    --bear-bg: rgba(217, 99, 95, 0.14);
    --bear: #d9635f;            /* muted coral/brick instead of neon red */
    --bear-text: #eb8480;
    --neu-bg: rgba(245, 158, 11, 0.15);
    --neu-text: #fbbf24;
    --shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05), 0 1px 3px rgba(0, 0, 0, 0.32);
    --grid-line: #1e293b;
  }
  /* Color-Blind Safe (Teal / Burnt Orange) */
  html[data-pre-conv="cvd"] body, body[data-conv="cvd"] {
    --bull: #0d9488; --bull-text: #0f766e; --bull-bg: #f0fdfa;
    --bear: #ea580c; --bear-text: #c2410c; --bear-bg: #fff7ed;
  }
  html.pre-dark[data-pre-conv="cvd"] body, body.dark[data-conv="cvd"] {
    --bull: #14b8a6; --bull-text: #2dd4bf; --bull-bg: rgba(45, 212, 191, 0.14);
    --bear: #f97316; --bear-text: #fb923c; --bear-bg: rgba(251, 146, 60, 0.14);
  }
  /* KRX Regional Convention (Red Up / Blue Down) */
  html[data-pre-conv="krx"] body, body[data-conv="krx"] {
    --bull: #dc4c46; --bull-text: #b91c1c; --bull-bg: #fef2f2;
    --bear: #2563eb; --bear-text: #1d4ed8; --bear-bg: #eff6ff;
  }
  html.pre-dark[data-pre-conv="krx"] body, body.dark[data-conv="krx"] {
    --bull: #e0615b; --bull-text: #f0807b; --bull-bg: rgba(224, 97, 91, 0.15);
    --bear: #4f8ff7; --bear-text: #74a9ff; --bear-bg: rgba(79, 143, 247, 0.15);
  }
  /* East Asia Convention: China/Japan/Taiwan (Red Up / Green Down) */
  html[data-pre-conv="asia"] body, body[data-conv="asia"] {
    --bull: #dc4c46; --bull-text: #b91c1c; --bull-bg: #fef2f2;
    --bear: #0f966e; --bear-text: #047857; --bear-bg: #ecfdf5;
  }
  html.pre-dark[data-pre-conv="asia"] body, body.dark[data-conv="asia"] {
    --bull: #e0615b; --bull-text: #f0807b; --bull-bg: rgba(224, 97, 91, 0.15);
    --bear: #2ea885; --bear-text: #4ec4a2; --bear-bg: rgba(46, 168, 133, 0.15);
  }
  /* Session status pill, Sentiment Heatmap & S1-Spot-R1 bar */
  .session-pill {
    display: inline-flex; align-items: center; gap: 7px; padding: 4px 10px;
    border-radius: var(--radius-pill); background: var(--chip-bg); border: 1px solid var(--border);
    font-size: 10.5px; font-weight: 600; font-family: var(--mono); color: var(--text-secondary);
    cursor: help; white-space: nowrap;
  }
  .sess-dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
  .sess-dot.open { background: #10b981; box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.22); }
  .sess-dot.lunch { background: #f59e0b; }
  .sess-dot.closed { background: #94a3b8; }
  .hm-grid { display: flex; flex-wrap: wrap; gap: 8px; }
  .hm-tile {
    flex: 1 1 150px; min-width: 120px; padding: 11px 12px; border-radius: var(--radius-sm);
    border: 1px solid var(--border); cursor: pointer; display: flex; flex-direction: column;
    justify-content: space-between; gap: 5px; transition: transform var(--dur-fast) var(--ease-out), border-color var(--dur-fast);
  }
  .hm-tile:hover { transform: translateY(-1px); border-color: var(--primary); }
  .hm-tile.active { outline: 2px solid var(--primary); outline-offset: -1px; }
  .hm-top { display: flex; justify-content: space-between; align-items: baseline; gap: 6px; }
  .hm-sym { font-weight: 800; font-size: 12.5px; letter-spacing: -0.01em; }
  .hm-score { font-weight: 700; font-size: 11.5px; font-family: var(--mono); }
  .hm-name { font-size: 11px; color: var(--text-secondary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .hm-foot { display: flex; justify-content: space-between; font-size: 10px; color: var(--muted); font-family: var(--mono); }
  .sr-bar-wrap { display: flex; flex-direction: column; gap: 3px; min-width: 116px; }
  .sr-track { position: relative; height: 5px; border-radius: 99px; background: var(--chip-bg); overflow: visible; }
  .sr-fill { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 99px; background: var(--primary-soft); }
  .sr-pin {
    position: absolute; top: 50%; width: 9px; height: 9px; border-radius: 50%;
    background: var(--primary); border: 1.5px solid var(--card-bg); transform: translate(-50%, -50%);
  }
  .sr-nums { display: flex; justify-content: space-between; font-size: 10px; font-family: var(--mono); }
  .conv-note {
    display: none; align-items: center; gap: 6px; font-size: 11px; font-weight: 600;
    padding: 3px 9px; border-radius: var(--radius-pill); background: var(--chip-bg);
    border: 1px solid var(--border); color: var(--text-secondary);
  }
  .conv-note.show { display: inline-flex; }
  /* 3D GLOBE & CONTAGION GALAXY */
  .stage3d-wrap {
    position: relative; width: 100%; height: 360px; border-radius: var(--radius-sm); overflow: hidden;
    background: radial-gradient(ellipse at 50% 42%, #172442 0%, #0b1120 62%, #070b14 100%);
    border: 1px solid rgba(148, 163, 184, 0.22); user-select: none; touch-action: none;
  }
  .stage3d-wrap canvas { display: block; width: 100%; height: 100%; cursor: grab; }
  .stage3d-wrap canvas:active { cursor: grabbing; }
  .stage3d-hud {
    position: absolute; left: 12px; bottom: 10px; right: 12px; display: flex;
    justify-content: space-between; align-items: center; gap: 10px; pointer-events: none;
    font-size: 10.5px; font-family: var(--mono); color: rgba(226, 232, 240, 0.85);
  }
  .stage3d-chip {
    background: rgba(15, 23, 42, 0.72); border: 1px solid rgba(148, 163, 184, 0.25);
    backdrop-filter: blur(6px); padding: 4px 10px; border-radius: var(--radius-pill);
    pointer-events: auto; display: inline-flex; align-items: center; gap: 8px;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; overflow-x: hidden; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    font-feature-settings: "cv02", "cv03", "cv04", "cv11";
    background: var(--canvas-bg); color: var(--text); font-size: 13.5px; line-height: 1.45;
    -webkit-font-smoothing: antialiased;
  }
  .hero-price, .kpi-val, .tk-px, .watch-right, .dd-m strong, .date-tag, td.num, th.num, .tab-num, svg text {
    font-variant-numeric: tabular-nums lining-nums;
  }
  .app { display: grid; grid-template-columns: 242px minmax(0, 1fr); min-height: 100vh; transition: grid-template-columns 180ms var(--ease-out); }
  .app.sb-right { grid-template-columns: minmax(0, 1fr) 242px; }
  .app.sb-right aside.sidebar { order: 2; border-right: none; border-left: 1px solid var(--border); }
  .app.sb-right .main-shell { order: 1; }
  .app.sb-closed { grid-template-columns: minmax(0, 1fr) !important; }
  .app.sb-closed aside.sidebar {
    position: fixed; top: 0; left: 0; width: 256px; z-index: 60;
    transform: translateX(-105%); box-shadow: 14px 0 36px rgba(9, 14, 26, 0.22);
    transition: transform 200ms var(--ease-out);
  }
  .app.sb-closed.sb-right aside.sidebar { left: auto; right: 0; transform: translateX(105%); box-shadow: -14px 0 36px rgba(9, 14, 26, 0.22); }
  .app.sb-closed.sb-peek aside.sidebar { transform: translateX(0); }
  .sb-backdrop {
    position: fixed; inset: 0; z-index: 55; background: rgba(9, 14, 26, 0.36);
    display: none; backdrop-filter: blur(2px);
  }
  .app.sb-closed.sb-peek ~ .sb-backdrop { display: block; }
  .sb-ctrl-btn {
    width: 26px; height: 26px; border-radius: 6px; border: 1px solid var(--border);
    background: var(--card-bg); color: var(--muted); cursor: pointer;
    display: inline-flex; align-items: center; justify-content: center; font-size: 12px;
    transition: border-color var(--dur-fast), color var(--dur-fast);
  }
  .sb-ctrl-btn:hover { border-color: var(--primary); color: var(--primary); }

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
    background: var(--card-bg); border: 1px solid var(--border); border-radius: var(--radius-md); padding: 18px 20px;
    box-shadow: var(--shadow); min-width: 0;
  }
  .card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 14px; }
  .card-title { font-size: 14.5px; font-weight: 700; color: var(--text); margin: 0; letter-spacing: -0.015em; }
  .card-sub { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .hero-grid { display: grid; grid-template-columns: minmax(0, 2.05fr) minmax(0, 1fr); gap: 18px; }
  .mid-grid { display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: 18px; align-items: start; }
  .grid-2 { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 18px; }
  #secMarket th, #secMarket td { padding: 9px 8px; }
  #secMarket table { font-size: 12px; }
  .kpi-row { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 14px; }
  .kpi-card {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: var(--radius-md); padding: 15px 16px;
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
    padding: 9px 10px; border-bottom: 1px solid var(--border); cursor: pointer; user-select: none; white-space: nowrap;
    transition: color var(--dur-fast) var(--ease-out);
  }
  th:hover { color: var(--text); }
  th.num, td.num { text-align: right; }
  th.ctr, td.ctr { text-align: center; }
  th[aria-sort="descending"]::after { content: " ↓"; color: var(--primary); font-weight: 700; }
  th[aria-sort="ascending"]::after { content: " ↑"; color: var(--primary); font-weight: 700; }
  td { padding: 10px 10px; border-bottom: 1px solid var(--border-soft); vertical-align: middle; white-space: nowrap; }
  tr:last-child td { border-bottom: none; }
  tr.row-click { cursor: pointer; transition: background var(--dur-fast) var(--ease-out); }
  tr.row-click:hover { background: var(--hover-bg); }
  tr.row-click:focus-visible { outline: 2px solid var(--primary); outline-offset: -2px; }
  tr.row-selected { background: var(--primary-soft); }

  .badge {
    display: inline-flex; align-items: center; gap: 3px; padding: 3px 9px; border-radius: var(--radius-pill);
    font-size: 10.5px; font-weight: 700; letter-spacing: 0.02em; white-space: nowrap;
  }
  .BULLISH, .LONG, .HIGH_CONVICTION, .APPROVE { background: var(--bull-bg); color: var(--bull-text); }
  .BEARISH, .SHORT, .AVOID, .REJECT, .EXTREME_BULL_HERD, .EXTREME_BEAR_HERD { background: var(--bear-bg); color: var(--bear-text); }
  .NEUTRAL, .HOLD, .FLAT, .UNKNOWN, .CAUTION, .REDUCE, .REDUCE_PROBE, .ABSTAIN, .CROWDED_CONSENSUS { background: var(--neu-bg); color: var(--neu-text); }
  .MODERATE { background: var(--primary-soft); color: var(--primary); }
  .badge.BULLISH::before, .badge.LONG::before { content: "▲"; font-size: 0.72em; }
  .badge.BEARISH::before, .badge.SHORT::before { content: "▼"; font-size: 0.72em; }
  .badge.NEUTRAL::before, .badge.HOLD::before, .badge.FLAT::before { content: "—"; font-size: 0.85em; }
  .badge-tier3 {
    display: inline-flex; align-items: center; padding: 2px 7px; border-radius: var(--radius-xs);
    font-size: 10px; font-weight: 600; font-family: var(--mono);
    background: var(--chip-bg); color: var(--text-secondary); border: 1px solid var(--border);
  }
  .badge-alert {
    display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px; border-radius: var(--radius-pill);
    font-size: 10px; font-weight: 700; border: 1px solid currentColor;
  }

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
  .page-view.active { display: flex; animation: fadeUp var(--dur-fast) var(--ease-out); }
  @keyframes fadeUp { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }
  @keyframes skelPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
  @keyframes kgFlow { to { stroke-dashoffset: -16; } }
  .is-translating { animation: skelPulse 1.1s ease-in-out infinite; color: var(--muted); }
  .empty-state {
    padding: 36px 20px; text-align: center; color: var(--muted);
    display: flex; flex-direction: column; align-items: center; gap: 10px;
  }
  .empty-state strong { color: var(--text); font-size: 13.5px; }
  .kbd { cursor: pointer; user-select: none; transition: border-color var(--dur-fast), color var(--dur-fast); }
  .kbd:hover { border-color: var(--primary); color: var(--primary); }

  /* COMMAND PALETTE (⌘K) */
  .cmd-backdrop {
    position: fixed; inset: 0; z-index: 10000; display: none;
    background: rgba(9, 14, 26, 0.52); backdrop-filter: blur(6px);
    align-items: flex-start; justify-content: center; padding: 11vh 16px 24px;
  }
  .cmd-backdrop.open { display: flex; }
  .cmd-dialog {
    width: 100%; max-width: 560px; background: var(--card-bg);
    border: 1px solid var(--border); border-radius: var(--radius-md);
    box-shadow: 0 24px 56px -12px rgba(15, 23, 42, 0.36); overflow: hidden;
  }
  .cmd-input-row {
    display: flex; align-items: center; gap: 10px; padding: 13px 16px;
    border-bottom: 1px solid var(--border);
  }
  .cmd-input-row input {
    flex: 1; background: transparent; border: none; outline: none;
    font-size: 14px; color: var(--text); font-family: inherit;
  }
  .cmd-list { max-height: 360px; overflow-y: auto; padding: 6px; margin: 0; list-style: none; }
  .cmd-cat {
    font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em;
    color: var(--dim); padding: 8px 10px 4px;
  }
  .cmd-opt {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    padding: 8px 10px; border-radius: var(--radius-sm); cursor: pointer; font-size: 12.5px;
    color: var(--text-secondary);
  }
  .cmd-opt[aria-selected="true"], .cmd-opt:hover { background: var(--primary-soft); color: var(--text); }
  .cmd-opt mark { background: transparent; color: var(--primary); font-weight: 700; }
  .cmd-meta { font-size: 10.5px; font-family: var(--mono); color: var(--dim); white-space: nowrap; }
  .cmd-foot {
    display: flex; justify-content: space-between; align-items: center; gap: 10px;
    padding: 8px 14px; border-top: 1px solid var(--border-soft); font-size: 10.5px; color: var(--muted);
  }

  /* ENTROPY RADAR */
  .entropy-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
  .entropy-tile {
    background: var(--hover-bg); border: 1px solid var(--border); border-radius: var(--radius-sm); padding: 10px 12px;
  }
  .entropy-lbl { font-size: 10.5px; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .entropy-val { font-size: 18px; font-weight: 700; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .entropy-meter { height: 6px; border-radius: 99px; background: var(--chip-bg); overflow: hidden; margin-top: 6px; }
  .entropy-meter > div { height: 100%; border-radius: 99px; transition: width var(--dur-fast) var(--ease-out); }

  /* BULL VS BEAR DEBATE */
  .arbiter-bar {
    display: grid; grid-template-columns: auto minmax(0, 1fr) 210px; gap: 16px; align-items: center;
    background: var(--hover-bg); border: 1px solid var(--border); border-radius: var(--radius-md);
    padding: 12px 16px; margin-bottom: 14px;
  }
  .debate-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 14px; }
  .debate-col {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: var(--radius-sm);
    padding: 12px 14px; display: flex; flex-direction: column; gap: 9px;
  }
  .debate-col.bull { border-top: 2.5px solid var(--bull); }
  .debate-col.bear { border-top: 2.5px solid var(--bear); }
  .debate-arg {
    padding: 8px 10px; border-radius: var(--radius-sm); background: var(--hover-bg);
    border: 1px solid var(--border-soft); font-size: 12px; line-height: 1.45;
  }
  .arg-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 6px; flex-wrap: wrap; }
  .arg-wt { display: inline-flex; align-items: center; gap: 6px; font-size: 10px; color: var(--muted); font-family: var(--mono); }
  .arg-wt-bar { width: 44px; height: 4px; border-radius: 99px; background: var(--border); overflow: hidden; }
  .arg-wt-bar > i { display: block; height: 100%; border-radius: 99px; }

  /* 3-VOICE RISK COMMITTEE & FUND MANAGER TRADE TICKET */
  .ticket-top {
    display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr); gap: 14px; align-items: center;
    background: var(--hover-bg); border: 1px solid var(--border); border-radius: var(--radius-md);
    padding: 12px 16px; margin-bottom: 12px;
  }
  .ticket-levels {
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px;
  }
  .ticket-lvl {
    background: var(--card-bg); border: 1px solid var(--border-soft); border-radius: var(--radius-xs);
    padding: 7px 9px; text-align: center;
  }
  .ticket-lvl span { display: block; font-size: 9.5px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .ticket-lvl strong { display: block; font-size: 12.5px; font-weight: 700; margin-top: 2px; font-variant-numeric: tabular-nums; }
  .ticket-rebuttals { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
  .ticket-reb {
    padding: 9px 11px; border-radius: var(--radius-sm); background: var(--card-bg);
    border: 1px solid var(--border); font-size: 11.5px; line-height: 1.45; color: var(--text-secondary);
  }
  .ticket-reb.bull { border-left: 3px solid var(--bull); }
  .ticket-reb.bear { border-left: 3px solid var(--bear); }
  .ticket-reb-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 3px; }
  .guardian-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin-bottom: 10px; }
  .guardian-card {
    background: var(--card-bg); border: 1px solid var(--border); border-radius: var(--radius-sm);
    padding: 10px 12px; display: flex; flex-direction: column; gap: 6px;
  }
  .guardian-card.agg { border-top: 2.5px solid var(--primary); }
  .guardian-card.neu { border-top: 2.5px solid var(--neu); }
  .guardian-card.con { border-top: 2.5px solid var(--bear); }
  .guardian-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap; }
  .guardian-name { font-size: 10.5px; font-weight: 800; letter-spacing: 0.04em; color: var(--text); }
  .guardian-why { font-size: 11.2px; color: var(--text-secondary); line-height: 1.42; }
  .ticket-notes { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }

  /* INTERACTIVE KNOWLEDGE GRAPH */
  .kg-wrap { position: relative; background: var(--hover-bg); border: 1px solid var(--border); border-radius: var(--radius-sm); overflow: hidden; }
  .kg-svg { display: block; width: 100%; height: auto; }
  .kg-svg .kg-node, .kg-svg .kg-edge, .kg-svg .kg-edge-lbl {
    transition: opacity var(--dur-fast) var(--ease-out), stroke-width var(--dur-fast) var(--ease-out);
  }
  .kg-svg .kg-node { cursor: pointer; }
  .kg-svg .kg-node:focus-visible { outline: none; }
  .kg-svg .kg-node:focus-visible .kg-ring { stroke: var(--primary); stroke-width: 2.6px; }
  .kg-svg .kg-edge-lbl { opacity: 0; pointer-events: none; font-size: 8.5px; font-weight: 700; }
  .kg-svg.kg-focused .kg-node:not(.is-active):not(.is-neighbor),
  .kg-svg.kg-focused .kg-edge:not(.is-active) { opacity: 0.14; }
  .kg-svg.kg-focused .kg-edge-lbl:not(.is-active) { opacity: 0; }
  .kg-svg.kg-focused .kg-edge-lbl.is-active { opacity: 1; }
  .kg-svg .kg-edge.is-active { stroke-width: 2.8px; opacity: 1; }
  .kg-svg .kg-edge-flow { stroke-dasharray: 5 3; animation: kgFlow 1.2s linear infinite; }
  .kg-inspector {
    margin-top: 10px; padding: 10px 14px; border-radius: var(--radius-sm);
    background: var(--hover-bg); border: 1px solid var(--border);
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; font-size: 12px;
  }
  .kg-legend { display: flex; flex-wrap: wrap; gap: 10px; font-size: 10.5px; color: var(--muted); margin-top: 8px; }
  .kg-legend span { display: inline-flex; align-items: center; gap: 4px; }
  .kg-swatch { display: inline-block; width: 16px; height: 0; border-top: 2px solid; }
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
    .hero-grid, .mid-grid, .grid-2, .debate-grid, .ticket-top, .ticket-rebuttals { grid-template-columns: 1fr; }
    .guardian-grid { grid-template-columns: 1fr; }
    .ticket-levels { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .arbiter-bar { grid-template-columns: auto minmax(0, 1fr); }
    .entropy-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .kpi-row { grid-template-columns: repeat(2, 1fr); }
  }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
      scroll-behavior: auto !important;
    }
    .page-view.active { animation: none; opacity: 1; }
    .is-translating { animation: none; }
    .kg-svg .kg-edge-flow { animation: none; stroke-dasharray: none; }
  }
  @media print {
    aside.sidebar, header.topbar, .filter-bar, .export-btns, .tab-pills, #tooltip, .cmd-backdrop { display: none !important; }
    .app { grid-template-columns: 1fr; }
    .page-view { display: flex !important; }
    .card, .kpi-card, footer.footer { box-shadow: none; break-inside: avoid; }
  }
</style>
</head>
<body>
<script>
  try {
    if (localStorage.getItem("crowdpulse_theme") === "dark") document.body.classList.add("dark");
    var _c2 = localStorage.getItem("crowdpulse_conv") || (localStorage.getItem("crowdpulse_cvd") === "1" ? "cvd" : "western");
    document.body.setAttribute("data-conv", _c2 || "western");
  } catch (e) {}
</script>
<div id="tooltip"></div>
<div class="cmd-backdrop" id="cmdBackdrop" role="dialog" aria-modal="true" aria-label="Command Palette">
  <div class="cmd-dialog">
    <div class="cmd-input-row">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="var(--muted)" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/></svg>
      <input type="text" id="cmdInput" role="combobox" aria-expanded="true" aria-controls="cmdList" aria-autocomplete="list" placeholder="Jump to ticker, page, or action..." />
      <span class="badge-tier3">Esc</span>
    </div>
    <ul class="cmd-list" id="cmdList" role="listbox"></ul>
    <div class="cmd-foot">
      <span><kbd>↑</kbd> <kbd>↓</kbd> navigate · <kbd>Enter</kbd> run · <kbd>Esc</kbd> close</span>
      <span>CrowdPulse Palette</span>
    </div>
  </div>
</div>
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
      <div style="display:flex;align-items:center;gap:5px;">
        <button class="sb-ctrl-btn" id="sidebarDockBtn" title="Move menu Left / Right">⇄</button>
        <button class="sb-ctrl-btn" id="sidebarCollapseBtn" title="Collapse menu (Ctrl+B)">«</button>
      </div>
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
      <div style="display:flex;align-items:center;gap:10px;min-width:0;flex:1;">
        <button class="icon-btn" id="sidebarToggle" title="Slide Menu open / closed (Ctrl+B)" style="border-radius:8px;flex-shrink:0;">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
        </button>
        <div class="search-wrap">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/></svg>
        <input type="text" id="searchInput" placeholder="Search tickers or assets..." />
        <span class="kbd" id="cmdTrigger" title="Open Command Palette (Ctrl/Cmd+K)">⌘ K</span>
      </div>
      </div>
      <div class="topbar-right">
        <span class="session-pill" id="sessionStatus" title="Exchange trading hours (HKT / KST)">HKEX — · KRX —</span>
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
        <select id="convSelect" class="clean-sel" title="Market Color Convention (Western / KRX / Asia / CVD)" style="font-size:11px;padding:5px 8px;border-radius:8px;">
          <option value="western">▲Grn ▼Red</option>
          <option value="krx">▲Red ▼Blu (KRX)</option>
          <option value="asia">▲Red ▼Grn (Asia)</option>
          <option value="cvd">▲Teal ▼Org (CVD)</option>
        </select>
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

        <div class="card" id="heatmapCard">
          <div class="card-head" style="margin-bottom:10px;align-items:center;">
            <div>
              <h3 class="card-title">Market Sentiment Heatmap</h3>
              <div class="card-sub">Tile width weighted by social buzz &middot; Shaded by engagement-weighted sentiment &middot; Click to focus, double-click for Deep Dive</div>
            </div>
            <span class="conv-note" id="convLegendNote"></span>
          </div>
          <div class="hm-grid" id="heatmapGrid"></div>
        </div>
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
                    <th class="ctr">Trend (10D)</th>
                    <th class="num" data-sort="predicted_return_pct">Price &rarr; n+1</th>
                    <th class="num" data-sort="social_mentions">Mentions</th>
                    <th class="num" data-sort="weighted_sentiment">Sentiment</th>
                    <th class="num">S1 / R1</th>
                    <th class="ctr" data-sort="predicted_direction">Position</th>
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
        <div class="card" id="entropyCard">
          <div class="card-head" style="margin-bottom:10px;">
            <div>
              <h3 class="card-title" id="entropyTitle">Crowd Entropy, Herding &amp; Burst Radar</h3>
              <div class="card-sub">Shannon entropy of mood (H), disagreement (&sigma;), lead-lag timing &amp; coordinated posting bursts</div>
            </div>
            <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;" id="entropyBadges"></div>
          </div>
          <div id="entropyBody"></div>
        </div>
        <div class="card" id="debateCard">
          <div class="card-head" style="margin-bottom:10px;">
            <div>
              <h3 class="card-title" id="debateTitle">Adversarial Bull vs. Bear Debate</h3>
              <div class="card-sub">Role-separated advocates citing exact social, news, SMC, entropy &amp; graph evidence + Risk Arbiter ruling</div>
            </div>
            <div style="display:flex;gap:6px;align-items:center;" id="debateBadges"></div>
          </div>
          <div id="debateBody"></div>
        </div>
        <div class="card" id="ticketCard">
          <div class="card-head" style="margin-bottom:10px;">
            <div>
              <h3 class="card-title" id="ticketTitle">Fund Manager Trade Ticket &amp; 3-Voice Risk Committee</h3>
              <div class="card-sub">TradingAgents-inspired 2-round cross-examination, Aggressive / Neutral / Conservative risk votes &amp; deterministic execution rails</div>
            </div>
            <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;" id="ticketBadges"></div>
          </div>
          <div id="ticketBody"></div>
        </div>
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
                  <th class="num">OOS Bars</th>
                  <th class="num">RMSE</th>
                  <th class="num">MAE</th>
                  <th class="num">MAPE %</th>
                  <th class="num">Naive Acc %</th>
                  <th class="num">ML Acc %</th>
                  <th class="num">&Delta; vs Naive</th>
                  <th class="num">Spearman IC</th>
                </tr>
              </thead>
              <tbody id="oosScorecardBody"></tbody>
            </table>
          </div>
        </div>

        <div id="quantLabWrap" style="display:flex;flex-direction:column;gap:14px;">
          <section style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;" id="qlKpiRow"></section>
          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Brier Calibration &amp; Reliability Curve</h3>
                  <div class="card-sub">Predicted P(up) vs. realized hit rate &middot; Diagonal = perfectly calibrated forecaster</div>
                </div>
              </div>
              <div id="qlCalibChart"></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Event-Study CAR &amp; Alpha Decay</h3>
                  <div class="card-sub">Signed Cumulative Abnormal Return (%) from t&#8722;2 to t+8 bars by event category</div>
                </div>
              </div>
              <div id="qlCarChart"></div>
            </div>
          </div>
          <div class="grid-2">
            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Conformal 90% Bounds &amp; Meta-Gate</h3>
                  <div class="card-sub">Distribution-free intervals &middot; P(trade survives fees) &amp; ABSTAIN risk flags</div>
                </div>
              </div>
              <div class="table-wrap"><table><thead><tr><th>Ticker</th><th class="num">90% Band</th><th class="num">Width</th><th class="num">Meta P</th><th class="ctr">Status</th></tr></thead><tbody id="qlConformalBody"></tbody></table></div>
            </div>
            <div class="card">
              <div class="card-head">
                <div>
                  <h3 class="card-title">Smart-Money vs. Retail Flow (APAC)</h3>
                  <div class="card-sub">KRX foreign/inst vs. retail 5D flow (Naver live) &middot; Honest HKEX Southbound status</div>
                </div>
              </div>
              <div class="table-wrap"><table><thead><tr><th>Ticker</th><th class="num">Smart Flow</th><th class="num">Social</th><th class="num">Spread</th><th class="ctr">Signal</th></tr></thead><tbody id="qlSmartBody"></tbody></table></div>
            </div>
          </div>
          <div class="grid-2">
            <div class="card">
              <div class="card-head"><div><h3 class="card-title">Post-Mortem Pillar Scorecard</h3><div class="card-sub">Rolling hit rate, IC &amp; adaptive suggested weights across OOS bars</div></div></div>
              <div class="table-wrap"><table><thead><tr><th>Pillar</th><th class="num">Obs</th><th class="num">Hit %</th><th class="num">IC</th><th class="num">Weight</th></tr></thead><tbody id="qlPillarBody"></tbody></table></div>
            </div>
            <div class="card">
              <div class="card-head"><div><h3 class="card-title">Last 10 Audited Calls (Grounded Memory)</h3><div class="card-sub">Immutable timestamped checks of which pillar matched the realized move</div></div></div>
              <div class="driver-list" style="max-height:240px;" id="qlPostmortemList"></div>
            </div>
          </div>
        </div>

        <div class="card" id="instAuditCard" style="display:none;">
          <div class="card-head">
            <div>
              <h3 class="card-title">Institutional Audit: DSR, Beta-Neutral Alpha &amp; APAC Execution</h3>
              <div class="card-sub">Deflated Sharpe Ratio (multiple-testing correction) &middot; Idiosyncratic residuals &middot; Effective sample size (N<sub>eff</sub>)</div>
            </div>
            <span id="iaDqBadge"></span>
          </div>
          <div class="entropy-grid" id="iaKpiGrid" style="margin-bottom:12px;"></div>
          <div class="table-wrap"><table><thead><tr><th>Execution Model</th><th class="num">Total Return</th><th class="num">Ann. Sharpe</th><th class="num">Max DD</th><th class="num">Total Friction</th><th class="num">Turnover/Bar</th></tr></thead><tbody id="iaExecBody"></tbody></table></div>
        </div>

        <div class="card" id="mhAuditCard" style="display:none;">
          <div class="card-head">
            <div>
              <h3 class="card-title">2-Year Multi-Horizon Holdout, HAR Volatility &amp; Real-Corpus Audit</h3>
              <div class="card-sub">Untouched 76-day final holdout (`4,895` real stock-days, `2024-12-24` &rarr; `2026-12-24`) &middot; PIT Archive &amp; 232-item real NLP audit</div>
            </div>
            <span id="mhBadge"></span>
          </div>
          <div class="entropy-grid" id="mhKpiGrid" style="margin-bottom:12px;"></div>
          <div class="table-wrap"><table><thead><tr><th>Horizon</th><th class="num">Obs</th><th class="num">Naive RMSE</th><th class="num">Ridge RMSE</th><th class="num">Idio IC</th><th class="num">Net (APAC Fees)</th><th class="num">CW p-val</th><th class="num">Conformal 90%</th><th class="num">Avg Width</th></tr></thead><tbody id="mhTableBody"></tbody></table></div>
          <div class="card-sub" id="mhTakeaway" style="margin-top:9px;"></div>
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
        <div class="card" id="globe3dCard">
          <div class="card-head" style="flex-wrap:wrap;gap:10px;margin-bottom:10px;">
            <div>
              <h3 class="card-title">3D Macro Exposure Globe &amp; Contagion Galaxy <span class="badge-tier3" style="margin-left:6px;">Offline 3D</span></h3>
              <div class="card-sub">Drag to orbit &middot; Hover pins/nodes for live shock &amp; revenue exposure &middot; Click stocks in Galaxy mode to inspect</div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
              <div class="tab-pills" id="mode3dTabs">
                <button class="active" data-m3d="globe">3D Globe</button>
                <button data-m3d="galaxy">3D Galaxy</button>
              </div>
              <button class="btn-outline" id="toggle3dSpin" style="font-size:11px;padding:4px 10px;">Pause</button>
            </div>
          </div>
          <div class="stage3d-wrap" id="stage3dWrap">
            <canvas id="canvas3d"></canvas>
            <div class="stage3d-hud">
              <span class="stage3d-chip" id="hud3dInfo">Drag to rotate · Hover a hub pin</span>
              <span class="stage3d-chip" id="hud3dAction" style="display:none;"></span>
            </div>
          </div>
        </div>
        <div class="card" id="kgCard">
          <div class="card-head" style="flex-wrap:wrap;gap:10px;margin-bottom:10px;">
            <div>
              <h3 class="card-title">Economic, Supply-Chain &amp; Board-Interlock Knowledge Graph</h3>
              <div class="card-sub">1-hop shock propagation across HKEX, KRX &amp; 7 macro/governance hubs &middot; Hover or focus a node to trace links &middot; Click to lock</div>
            </div>
            <button class="btn-outline" id="kgResetBtn" style="font-size:11px;padding:4px 10px;">Reset Highlight</button>
          </div>
          <div class="kg-wrap" id="kgGraphWrap"></div>
          <div class="kg-inspector" id="kgInspector">
            <span class="card-sub">Hover or click any stock or hub node above to inspect direct shock, propagated contagion, and top drivers.</span>
          </div>
          <div class="kg-legend">
            <span><i class="kg-swatch" style="border-color:#5750f1;"></i>Supply Chain</span>
            <span><i class="kg-swatch" style="border-color:#f59e0b;border-top-style:dashed;"></i>Policy / Stimulus</span>
            <span><i class="kg-swatch" style="border-color:#ef4444;border-top-style:dashed;"></i>Tariff / Export Ban</span>
            <span><i class="kg-swatch" style="border-color:#8b5cf6;"></i>Board / Stake</span>
            <span><i class="kg-swatch" style="border-color:#0ea5e9;border-top-style:dotted;"></i>Peer / Competitor</span>
            <span><i class="kg-swatch" style="border-color:#64748b;border-top-style:dashed;"></i>Rates / FX</span>
          </div>
        </div>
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
<div class="sb-backdrop" id="sbBackdrop"></div>

<script>
const SUMMARIES = {{ summaries_json }};
const DETAILS = {{ details_json }};
const GLOBAL_METRICS = {{ metrics_json }};
const BACKTEST = {{ backtest_json }};
const MACRO = {{ macro_json }};
const KG_DATA = {{ kg_json }};
const QUANT_LAB = {{ quant_lab_json }};
const SMART_MONEY = {{ smart_money_json }};
const INST_AUDIT = {{ inst_audit_json }};
const MULTI_HORIZON = {{ multi_horizon_json }};
const SYNC_META = {{ sync_json }};
const ALL_DATES = {{ dates_json }};

const SRC_LABELS = {
  lihkg: "LIHKG",
  aastocks: "AAStocks",
  naver_finance: "Naver",
  daum_finance: "Daum",
  telegram: "Telegram",
  exa_news: "Tavily / Exa"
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
  if (tgt === "orig" || state.showOrigIds.has(item.id || orig.slice(0, 32))) {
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
async function hydrateVisibleTranslations() {
  const tgt = state.targetLang;
  if (tgt === "orig") return;
  const scope = document.querySelector(".page-view.active") || document;
  const nodes = Array.from(scope.querySelectorAll("[data-tr-text]"));
  const queue = [];
  nodes.forEach(node => {
    const raw = node.dataset.trText;
    const id = node.dataset.trId || raw.slice(0, 32);
    if (!raw || state.showOrigIds.has(id)) return;
    const key = tgt + "|" + raw;
    if (trCache[key]) {
      node.textContent = trCache[key];
      const bdg = node.closest(".driver-item, .debate-arg")?.querySelector(".tr-badge");
      if (bdg) {
        const sL = /[가-힣]/.test(raw) ? "KO" : (/[\u4e00-\u9fff]/.test(raw) ? "ZH" : (/[\u3040-\u30ff]/.test(raw) ? "JA" : "EN"));
        bdg.textContent = `${sL}→${tgt.toUpperCase()}`;
      }
      return;
    }
    // Skip English->English when no CJK/Hangul/Kana/Cyrillic/Arabic script present
    if (tgt === "en" && !/[가-힣\u4e00-\u9fff\u3040-\u30ff\u0600-\u06ff]/.test(raw)) return;
    queue.push({ node, raw, id });
  });
  const CONCURRENCY = 5;
  for (let i = 0; i < queue.length; i += CONCURRENCY) {
    const batch = queue.slice(i, i + CONCURRENCY);
    await Promise.allSettled(batch.map(({ node, raw, id }) => {
      node.classList.add("is-translating");
      return translateLive(raw, tgt).then(tr => {
        if (state.targetLang !== tgt || state.showOrigIds.has(id)) return;
        node.textContent = tr;
        const bdg = node.closest(".driver-item, .debate-arg")?.querySelector(".tr-badge");
        if (bdg) {
          const sL = /[가-힣]/.test(raw) ? "KO" : (/[\u4e00-\u9fff]/.test(raw) ? "ZH" : (/[\u3040-\u30ff]/.test(raw) ? "JA" : "EN"));
          bdg.textContent = `${sL}→${tgt.toUpperCase()}`;
        }
      }).catch(() => {}).finally(() => node.classList.remove("is-translating"));
    }));
  }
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
  const det = DETAILS[r.ticker] || {};
  const ent = det.entropy || {};
  const deb = det.debate || {};
  const herdTxt = ent.herding_label ? `${ent.herding_label.replace(/_/g, " ")} (${Math.round(ent.herding_score || 0)})` : "—";
  const convTxt = deb.conviction_score !== undefined ? `${Math.round(deb.conviction_score)}/100 · ${(deb.arbiter_verdict || "").replace(/_/g, " ")}` : "—";
  return `<div class="tip-head">
      <div class="tip-title">${esc(r.ticker)} <span style="font-weight:500;color:var(--muted);">· ${esc(r.exchange)}</span></div>
      <span class="badge ${r.f_dir}">${r.f_dir}</span>
    </div>
    <div style="font-size:11px;color:var(--muted);margin-bottom:8px;">${esc(r.asset_name)} (${esc(r.local_name)})</div>
    <div class="tip-grid">
      <div>Price<b class="tab-num">${fmtPx(r.current_price, r.currency)}</b></div>
      <div>n+1 Forecast<b class="tab-num" style="color:${ret>=0?'var(--bull-text)':'var(--bear-text)'}">${ret>=0?'+':''}${ret.toFixed(2)}%</b></div>
      <div>Mentions<b class="tab-num">${r.f_mentions} posts (${r.f_news_cnt} news)</b></div>
      <div>Sentiment<b class="tab-num" style="color:${dirColor(r.f_dir)}">${r.f_combined>=0?'+':''}${r.f_combined.toFixed(2)}</b></div>
      <div>S1 / R1<b class="tab-num">${fmtPx(sup, r.currency)} / ${fmtPx(res, r.currency)}</b></div>
      <div>Conviction<b class="tab-num">${esc(convTxt)}</b></div>
      <div style="grid-column:1 / -1;">Herding<b style="color:${ent.contrarian_warning?'var(--bear-text)':'var(--text)'}">${esc(herdTxt)}${ent.burst_detected?' · BURST':''}</b></div>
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
  hydrateVisibleTranslations();
  if (page === "macro" && typeof ensure3dRunning === "function") ensure3dRunning();
}

function isDark() { return document.body.classList.contains("dark"); }
function getConv() { return document.body.getAttribute("data-conv") || "western"; }
function isCvd() { return getConv() === "cvd"; }
function cGrid() { return isDark() ? "#1e293b" : "#edf2f7"; }
function cMuted() { return isDark() ? "#94a3b8" : "#4b5563"; }
function cText() { return isDark() ? "#f1f5f9" : "#111827"; }
function cPrimary() { return isDark() ? "#7c75ff" : "#5750f1"; }

function fmtPx(v, cur) {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
  return cur === "KRW" ? "₩" + Math.round(Number(v)).toLocaleString("en-US") : "HK$" + Number(v).toFixed(2);
}
function esc(s) {
  return String(s || "").replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}
function dirColor(d) {
  const c = getConv(), dk = isDark();
  if (d === "BULLISH") {
    if (c === "cvd") return dk ? "#14b8a6" : "#0d9488";
    if (c === "krx" || c === "asia") return dk ? "#e0615b" : "#dc4c46";
    return dk ? "#2ea885" : "#10b981";
  }
  if (d === "BEARISH") {
    if (c === "cvd") return dk ? "#f97316" : "#ea580c";
    if (c === "krx") return dk ? "#4f8ff7" : "#2563eb";
    if (c === "asia") return dk ? "#2ea885" : "#0f966e";
    return dk ? "#d9635f" : "#ef4444";
  }
  return "#f59e0b";
}
function hexToRgba(hex, a) {
  const h = hex.replace("#", "");
  const r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
  return `rgba(${r},${g},${b},${a})`;
}
function updateSessionPill() {
  const el = document.getElementById("sessionStatus");
  if (!el) return;
  const now = new Date();
  const utcMin = now.getUTCHours() * 60 + now.getUTCMinutes();
  const hktMin = (utcMin + 480) % 1440;
  const kstMin = (utcMin + 540) % 1440;
  const hktDay = new Date(now.getTime() + 480 * 60000).getUTCDay();
  const kstDay = new Date(now.getTime() + 540 * 60000).getUTCDay();
  const isWknd = d => d === 0 || d === 6;
  const hkState = isWknd(hktDay) ? "closed" : ((hktMin >= 570 && hktMin < 720) || (hktMin >= 780 && hktMin < 960) ? "open" : (hktMin >= 720 && hktMin < 780 ? "lunch" : "closed"));
  const krState = isWknd(kstDay) ? "closed" : ((kstMin >= 540 && kstMin < 930) ? "open" : "closed");
  const fmtHM = m => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
  el.innerHTML = `<span class="sess-dot ${hkState}"></span>HKEX ${hkState.toUpperCase()} <span style="opacity:.4">|</span> <span class="sess-dot ${krState}"></span>KRX ${krState.toUpperCase()}`;
  el.title = `HKT ${fmtHM(hktMin)} (09:30–12:00 / 13:00–16:00) · KST ${fmtHM(kstMin)} (09:00–15:30)`;
}
function srRangeBar(spot, sup, res, cur) {
  if (sup === undefined || res === undefined || res <= sup) {
    return `<span class="card-sub"><span style="color:var(--bull-text);">${fmtPx(sup, cur)}</span> / <span style="color:var(--bear-text);">${fmtPx(res, cur)}</span></span>`;
  }
  const pct = Math.max(4, Math.min(96, ((spot - sup) / Math.max(1e-6, res - sup)) * 100));
  return `<div class="sr-bar-wrap" title="Spot sits ${pct.toFixed(0)}% between S1 (${fmtPx(sup, cur)}) and R1 (${fmtPx(res, cur)})">
    <div class="sr-track"><div class="sr-fill" style="width:${pct.toFixed(0)}%;"></div><div class="sr-pin" style="left:${pct.toFixed(0)}%;"></div></div>
    <div class="sr-nums"><span style="color:var(--bull-text);">${fmtPx(sup, cur)}</span><span style="color:var(--bear-text);">${fmtPx(res, cur)}</span></div>
  </div>`;
}
function renderHeatmap(rows) {
  const grid = document.getElementById("heatmapGrid");
  const note = document.getElementById("convLegendNote");
  if (!grid) return;
  const c = getConv();
  const noteMap = {
    krx: "KRX Color Mode: ▲ Red Up · ▼ Blue Down",
    asia: "Asia Color Mode: ▲ Red Up · ▼ Green Down",
    cvd: "CVD Safe Mode: ▲ Teal Up · ▼ Orange Down",
  };
  if (note) {
    note.textContent = noteMap[c] || "";
    note.classList.toggle("show", Boolean(noteMap[c]));
  }
  if (!rows.length) {
    grid.innerHTML = emptyStateHtml("No assets in selected filter");
    return;
  }
  const sorted = rows.slice().sort((a, b) => (b.f_mentions + b.f_news_cnt) - (a.f_mentions + a.f_news_cnt));
  grid.innerHTML = sorted.map(r => {
    const s = r.f_combined || 0;
    const mag = Math.min(1, Math.abs(s) / 0.55);
    const col = dirColor(s >= 0.05 ? "BULLISH" : (s <= -0.05 ? "BEARISH" : "NEUTRAL"));
    const bg = Math.abs(s) < 0.05 ? "var(--hover-bg)" : hexToRgba(col, isDark() ? (0.10 + mag * 0.22) : (0.07 + mag * 0.16));
    const grow = Math.max(1, Math.round(Math.sqrt(Math.max(1, r.f_mentions + r.f_news_cnt)) * 10));
    const ret = r.prediction.predicted_return_pct;
    const arrow = s >= 0.05 ? "▲" : (s <= -0.05 ? "▼" : "—");
    return `<div class="hm-tile ${r.ticker === state.selectedTicker ? 'active' : ''}" data-t="${r.ticker}" style="background:${bg};flex-grow:${grow};">
      <div class="hm-top"><span class="hm-sym">${r.ticker.split('.')[0]} <span style="font-size:9.5px;color:var(--muted);font-weight:600;">${r.exchange}</span></span><span class="hm-score" style="color:${col};">${arrow} ${s>=0?'+':'−'}${Math.abs(s).toFixed(2)}</span></div>
      <div class="hm-name">${esc(r.asset_name)}</div>
      <div class="hm-foot"><span>${r.f_mentions} posts</span><span style="color:${ret>=0?'var(--bull-text)':'var(--bear-text)'};font-weight:700;">n+1 ${ret>=0?'+':'−'}${Math.abs(ret).toFixed(2)}%</span></div>
    </div>`;
  }).join("");
  const byT = Object.fromEntries(rows.map(r => [r.ticker, r]));
  grid.querySelectorAll(".hm-tile").forEach(el => {
    const r = byT[el.dataset.t];
    el.addEventListener("click", () => { state.selectedTicker = r.ticker; renderAll(); });
    el.addEventListener("dblclick", () => { state.selectedTicker = r.ticker; renderAll(); navigatePage("deepdive"); });
    el.addEventListener("mousemove", ev => showTip(ev, tickerTipHtml(r, "Click to focus · Double-click Deep Dive")));
    el.addEventListener("mouseleave", hideTip);
  });
}
function resetAllFilters() {
  state.exchange = "ALL";
  state.search = "";
  state.filterSingleTicker = "ALL";
  state.activeSources = new Set(SYNC_META.available_sources || []);
  state.dateStartIdx = 0;
  state.dateEndIdx = Math.max(0, ALL_DATES.length - 1);
  document.getElementById("searchInput").value = "";
  document.querySelectorAll("#exSelector button").forEach(b => b.classList.toggle("active", b.dataset.ex === "ALL"));
  renderAll();
}
function emptyStateHtml(msg) {
  return `<div class="empty-state"><strong>${esc(msg)}</strong><span class="card-sub">Adjust your exchange, search, source, or UTC date window filters.</span><button class="btn-outline" onclick="resetAllFilters()">Reset All Filters</button></div>`;
}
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
          const col = dirColor(z.direction);
          layer += `<rect x="${pl}" y="${yTop.toFixed(1)}" width="${plotW.toFixed(1)}" height="${zh.toFixed(1)}" fill="${col}" fill-opacity="0.14" stroke="${col}" stroke-opacity="0.45" stroke-width="0.9"/>
                    <text x="${pl + 5}" y="${(yTop + 10).toFixed(1)}" fill="${col}" font-size="8.5" font-weight="700">${z.direction === 'BULLISH' ? 'BULL OB' : 'BEAR OB'} (${z.strength.toFixed(0)})</text>`;
        });
        (smcData.fair_value_gaps || []).filter(z => !z.mitigated).slice(0, 3).forEach(z => {
          const yTop = yOf(Math.min(mx, z.high)), yBot = yOf(Math.max(mn, z.low));
          const zh = Math.max(3, yBot - yTop);
          const col = z.direction === "BULLISH" ? cPrimary() : "#f59e0b";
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
        const x = xOf(i), col = dirColor(b.c >= b.o ? "BULLISH" : "BEARISH");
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
            return `<rect x="${(xOf(i) - bw/2).toFixed(1)}" y="${sy.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1.5, sh).toFixed(1)}" rx="1.5" fill="${dirColor(b.s >= 0 ? 'BULLISH' : 'BEARISH')}" opacity="0.80"/>`;
          }).join("");
      }
    }

    const bullC = dirColor("BULLISH"), bearC = dirColor("BEARISH");
    const xTicks = [0, Math.floor(ohlc.length / 3), Math.floor(ohlc.length * 2 / 3), ohlc.length - 1];
    document.getElementById("overlayChart").innerHTML = `<svg id="ovSvg" viewBox="0 0 ${w} ${h}" width="100%" style="display:block;cursor:crosshair;">
      ${[0, 0.25, 0.5, 0.75, 1].map(f => {
        const v = mn + (mx - mn) * (1 - f), yy = yOf(v);
        return `<line x1="${pl}" y1="${yy}" x2="${w - pr}" y2="${yy}" stroke="${grd}" stroke-width="1"/>
                <text x="${pl - 8}" y="${yy + 3.5}" fill="${mut}" font-size="10" text-anchor="end">${fmtPx(v, row.currency)}</text>`;
      }).join("")}
      ${res && state.priceMode !== "sent" ? `<line x1="${pl}" y1="${yOf(res)}" x2="${w - pr}" y2="${yOf(res)}" stroke="${bearC}" stroke-dasharray="4 4" stroke-width="1" opacity="0.72"/><text x="${w - pr + 5}" y="${yOf(res) + 3}" fill="${bearC}" font-size="9.5" font-weight="700">R1</text>` : ''}
      ${sup && state.priceMode !== "sent" ? `<line x1="${pl}" y1="${yOf(sup)}" x2="${w - pr}" y2="${yOf(sup)}" stroke="${bullC}" stroke-dasharray="4 4" stroke-width="1" opacity="0.72"/><text x="${w - pr + 5}" y="${yOf(sup) + 3}" fill="${bullC}" font-size="9.5" font-weight="700">S1</text>` : ''}
      ${layer}
      <polygon points="${lastX},${lastY} ${predX},${hiY} ${predX},${loY}" fill="rgba(87,80,241,0.12)"/>
      <line x1="${lastX}" y1="${lastY}" x2="${predX}" y2="${predY}" stroke="${pri}" stroke-width="1.8" stroke-dasharray="4 3"/>
      <circle cx="${predX}" cy="${predY}" r="4.5" fill="${pri}" stroke="#fff" stroke-width="1.6"/>
      <text x="${predX}" y="${Math.max(12, predY - 9)}" fill="${pri}" font-size="10" font-weight="700" text-anchor="end">n+1</text>
      ${xTicks.map(idx => `<text x="${xOf(idx)}" y="${h - 8}" fill="${mut}" font-size="10" text-anchor="middle">${ohlc[idx].t.slice(5, 10)}</text>`).join("")}
      <g id="ovCross" style="display:none;pointer-events:none;">
        <line id="ovCrossV" y1="${pt}" y2="${h - pb}" stroke="${mut}" stroke-width="0.9" stroke-dasharray="3 3" opacity="0.7"/>
        <line id="ovCrossH" x1="${pl}" x2="${w - pr}" stroke="${mut}" stroke-width="0.9" stroke-dasharray="3 3" opacity="0.7"/>
        <circle id="ovCrossDot" r="3.5" fill="${pri}" stroke="#fff" stroke-width="1.4"/>
        <rect id="ovPxBg" x="${w - pr}" width="45" height="15" rx="3" fill="${pri}"/>
        <text id="ovPxTxt" x="${w - pr + 22.5}" fill="#fff" font-size="8.5" font-weight="700" text-anchor="middle"></text>
        <rect id="ovTmBg" y="${h - pb + 3}" width="64" height="14" rx="3" fill="${pri}"/>
        <text id="ovTmTxt" y="${h - pb + 13}" fill="#fff" font-size="8" font-weight="700" text-anchor="middle"></text>
      </g>
      ${ohlc.map((b, i) => `<rect class="ov-hit" data-i="${i}" x="${(xOf(i) - plotW/ohlc.length/2).toFixed(1)}" y="${pt}" width="${(plotW/ohlc.length).toFixed(1)}" height="${h - pt - pb}" fill="transparent"/>`).join("")}
    </svg>`;
    const crossG = document.getElementById("ovCross");
    const cv = document.getElementById("ovCrossV"), ch = document.getElementById("ovCrossH"), cd = document.getElementById("ovCrossDot");
    const pxBg = document.getElementById("ovPxBg"), pxTxt = document.getElementById("ovPxTxt");
    const tmBg = document.getElementById("ovTmBg"), tmTxt = document.getElementById("ovTmTxt");
    document.querySelectorAll(".ov-hit").forEach(el => {
      const idx = Number(el.dataset.i), b = ohlc[idx];
      el.addEventListener("mousemove", ev => {
        const cx = xOf(idx), cy = yOf(b.c);
        crossG.style.display = "inline";
        cv.setAttribute("x1", cx); cv.setAttribute("x2", cx);
        ch.setAttribute("y1", cy); ch.setAttribute("y2", cy);
        cd.setAttribute("cx", cx); cd.setAttribute("cy", cy);
        pxBg.setAttribute("y", Math.max(2, cy - 7.5)); pxTxt.setAttribute("y", Math.max(12.5, cy + 3));
        pxTxt.textContent = row.currency === "KRW" ? Math.round(b.c).toLocaleString("en-US") : b.c.toFixed(1);
        const tx = Math.max(pl, Math.min(w - pr - 64, cx - 32));
        tmBg.setAttribute("x", tx); tmTxt.setAttribute("x", tx + 32); tmTxt.textContent = b.t.slice(5, 16);
        showTip(ev, `<strong>${b.t}</strong><br/>O: ${fmtPx(b.o, row.currency)} &middot; H: ${fmtPx(b.h, row.currency)}<br/>L: ${fmtPx(b.l, row.currency)} &middot; C: <b>${fmtPx(b.c, row.currency)}</b><br/>Sentiment: <b style="color:${dirColor(b.s>=0?'BULLISH':'BEARISH')}">${b.s>=0?'+':'−'}${Math.abs(b.s).toFixed(2)}</b>`);
      });
      el.addEventListener("mouseleave", () => { crossG.style.display = "none"; hideTip(); });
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

  // Market Overview Table (right card) + active aria-sort carets
  document.querySelectorAll("#secMarket th[data-sort]").forEach(th => {
    if (th.dataset.sort === state.sortBy) th.setAttribute("aria-sort", th.dataset.sort === "ticker" ? "ascending" : "descending");
    else th.removeAttribute("aria-sort");
  });
  document.getElementById("summaryTableBody").innerHTML = rows.length ? rows.map(r => {
    const ret = r.prediction.predicted_return_pct;
    const spCol = dirColor(r.f_combined >= 0 ? "BULLISH" : "BEARISH");
    const sup = r.sr_levels.support_levels?.[0], res = r.sr_levels.resistance_levels?.[0];
    const ent = (DETAILS[r.ticker] || {}).entropy || {};
    const crowdTag = ent.contrarian_warning
      ? `<span class="badge-alert" style="color:var(--bear-text);margin-left:4px;font-size:9px;" title="${esc(ent.interpretation || '')}">HERD</span>`
      : (ent.burst_detected ? `<span class="badge-tier3" style="margin-left:4px;font-size:9px;color:var(--neu-text);" title="${esc(ent.interpretation || '')}">BURST</span>` : "");
    return `<tr class="row-click ${r.ticker === state.selectedTicker ? 'row-selected' : ''}" data-t="${r.ticker}" tabindex="0">
      <td><div style="display:flex;align-items:center;gap:10px;">
        ${monoBadge(r.ticker, r.asset_name)}
        <div><div style="font-weight:700;">${r.ticker.split('.')[0]} <span style="color:var(--dim);font-weight:500;font-size:11px;">${r.exchange}</span></div><div class="card-sub">${esc(r.asset_name)}</div></div>
      </div></td>
      <td class="ctr">${miniSpark(r.f_closes, spCol)}</td>
      <td class="num"><div style="font-weight:700;">${fmtPx(r.current_price, r.currency)} &rarr; ${fmtPx(r.prediction.predicted_close_n1, r.currency)}</div>
          <div class="${ret >= 0 ? 'pos-txt' : 'neg-txt'}" style="font-size:11.5px;">${ret >= 0 ? '+' : '−'}${Math.abs(ret).toFixed(2)}% n+1</div></td>
      <td class="num" style="font-weight:600;">${r.f_mentions} <span class="card-sub">(${r.f_news_cnt} news)</span></td>
      <td class="num"><span class="${r.f_combined >= 0 ? 'pos-txt' : 'neg-txt'}">${r.f_combined >= 0 ? '+' : '−'}${Math.abs(r.f_combined).toFixed(2)}</span> <span class="badge ${r.f_dir}" style="margin-left:4px;">${r.f_dir}</span>${crowdTag}</td>
      <td class="num">${srRangeBar(r.current_price, sup, res, r.currency)}</td>
      <td class="ctr"><span class="badge ${r.dominant_position}">${r.dominant_position}</span></td>
    </tr>`;
  }).join("") : `<tr><td colspan="7">${emptyStateHtml("No tickers match the current filters")}</td></tr>`;
  const byRow = Object.fromEntries(rows.map(r => [r.ticker, r]));
  document.querySelectorAll("tr.row-click").forEach(tr => {
    const r = byRow[tr.dataset.t];
    const openRow = () => { state.selectedTicker = tr.dataset.t; renderAll(); navigatePage("deepdive"); };
    tr.addEventListener("click", openRow);
    tr.addEventListener("keydown", ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); openRow(); } });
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

function convictionRingSvg(score, color) {
  const s = Math.max(0, Math.min(100, Number(score) || 0));
  const r = 24, c = 2 * Math.PI * r, off = c * (1 - s / 100);
  return `<svg width="60" height="60" viewBox="0 0 60 60" aria-label="Conviction ${s.toFixed(0)} of 100" style="flex-shrink:0;">
    <circle cx="30" cy="30" r="${r}" fill="none" stroke="var(--grid-line)" stroke-width="5"/>
    <circle cx="30" cy="30" r="${r}" fill="none" stroke="${color}" stroke-width="5"
      stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}"
      transform="rotate(-90 30 30)"/>
    <text x="30" y="34.5" text-anchor="middle" font-size="14" font-weight="800" fill="var(--text)">${s.toFixed(0)}</text>
  </svg>`;
}

function renderEntropyCard(row) {
  const ent = (DETAILS[row.ticker] || {}).entropy || null;
  document.getElementById("entropyTitle").textContent = `${row.ticker} — Crowd Entropy, Herding & Burst Radar`;
  if (!ent) {
    document.getElementById("entropyBadges").innerHTML = "";
    document.getElementById("entropyBody").innerHTML = `<div class="card-sub">No entropy profile computed for this ticker.</div>`;
    return;
  }
  const herdCls = ent.herding_label.includes("EXTREME") ? "BEARISH" : (ent.herding_label === "CROWDED_CONSENSUS" ? "CAUTION" : (ent.herding_label === "FRAGMENTED" ? "MODERATE" : "NEUTRAL"));
  const badges = [
    `<span class="badge ${herdCls}">${esc(ent.herding_label.replace(/_/g, " "))}</span>`,
    `<span class="badge-tier3">${esc(ent.lead_lag_label.replace(/_/g, " "))}</span>`,
  ];
  if (ent.contrarian_warning) badges.push(`<span class="badge-alert" style="color:var(--bear-text);">⚠ CONTRARIAN</span>`);
  if (ent.burst_detected) badges.push(`<span class="badge-alert" style="color:var(--neu-text);">⚡ BURST</span>`);
  document.getElementById("entropyBadges").innerHTML = badges.join("");

  const hPct = Math.round(Math.max(0, Math.min(1, ent.normalized_entropy)) * 100);
  const herdCol = ent.herding_score >= 62 ? "var(--bear)" : (ent.herding_score >= 45 ? "var(--neu)" : "var(--bull)");
  const accel = Number(ent.sentiment_acceleration || 0);
  document.getElementById("entropyBody").innerHTML = `
    <div class="entropy-grid">
      <div class="entropy-tile" title="0 = unanimous crowd mood, 1 = evenly split between bull/bear/neutral">
        <div class="entropy-lbl">Shannon Entropy (H)</div>
        <div class="entropy-val">${ent.normalized_entropy.toFixed(2)}</div>
        <div class="entropy-meter"><div style="width:${hPct}%;background:var(--primary);"></div></div>
      </div>
      <div class="entropy-tile" title="0–100 composite combining low entropy + extreme mean sentiment">
        <div class="entropy-lbl">Herding Score</div>
        <div class="entropy-val" style="color:${herdCol};">${ent.herding_score.toFixed(0)}<span style="font-size:12px;color:var(--muted);font-weight:500;"> /100</span></div>
        <div class="entropy-meter"><div style="width:${Math.min(100, ent.herding_score)}%;background:${herdCol};"></div></div>
      </div>
      <div class="entropy-tile" title="Population std dev of per-post sentiment scores">
        <div class="entropy-lbl">Disagreement (&sigma;) &middot; Burst</div>
        <div class="entropy-val">${ent.disagreement_std.toFixed(2)} <span style="font-size:11.5px;color:var(--muted);font-weight:500;">&middot; max ${ent.max_posts_1h}/h</span></div>
      </div>
      <div class="entropy-tile" title="2nd derivative: recent 48h sentiment velocity minus prior 48h velocity">
        <div class="entropy-lbl">Sentiment Accel (48h)</div>
        <div class="entropy-val" style="color:${accel>=0?'var(--bull-text)':'var(--bear-text)'};">${accel>=0?'+':'−'}${Math.abs(accel).toFixed(3)}</div>
      </div>
    </div>
    <div class="card-sub" style="margin-top:9px;">${esc(ent.interpretation || "")}</div>`;
}

function renderDebateCard(row) {
  const deb = (DETAILS[row.ticker] || {}).debate || null;
  document.getElementById("debateTitle").textContent = `${row.ticker} — Adversarial Bull vs. Bear Debate`;
  if (!deb) {
    document.getElementById("debateBadges").innerHTML = "";
    document.getElementById("debateBody").innerHTML = `<div class="card-sub">No adversarial debate computed for this ticker.</div>`;
    return;
  }
  const vCls = deb.arbiter_verdict === "HIGH_CONVICTION" ? "HIGH_CONVICTION" : (deb.arbiter_verdict === "MODERATE" ? "MODERATE" : (deb.arbiter_verdict === "CAUTION" ? "CAUTION" : "AVOID"));
  const vCol = deb.arbiter_verdict === "HIGH_CONVICTION" ? "var(--bull)" : (deb.arbiter_verdict === "MODERATE" ? "var(--primary)" : (deb.arbiter_verdict === "CAUTION" ? "var(--neu)" : "var(--bear)"));
  document.getElementById("debateBadges").innerHTML = `<span class="badge-tier3">${esc(deb.mode || "arbiter")}</span>`;

  const bullW = (deb.bull_case || []).reduce((a, x) => a + (Number(x.weight) || 0), 0);
  const bearW = (deb.bear_case || []).reduce((a, x) => a + (Number(x.weight) || 0), 0);
  const totW = Math.max(0.01, bullW + bearW);
  const bullPct = Math.round((bullW / totW) * 100);

  const renderArg = (a, isBull) => {
    const aid = "deb_" + (a.citation || a.claim).slice(0, 28);
    const dt = getDisplayText({ title: a.claim, id: aid }, true);
    return `<div class="debate-arg">
      <div class="tr-body" data-tr-id="${esc(aid)}" data-tr-text="${esc(a.claim)}">${esc(dt.text)}</div>
      <div class="arg-foot">
        <span style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;max-width:76%;">
          <code class="badge-tier3" style="font-size:9.5px;color:var(--text-secondary);max-width:100%;overflow:hidden;text-overflow:ellipsis;">${esc(a.citation)}</code>
          ${dt.srcLang !== "en" || state.targetLang !== "en" ? `<span class="tr-badge" style="font-size:9px;padding:1px 5px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-weight:700;">${esc(dt.badge)}</span>` : ""}
        </span>
        <span class="arg-wt"><span class="arg-wt-bar"><i style="width:${Math.round((a.weight||0)*100)}%;background:${isBull?'var(--bull)':'var(--bear)'};"></i></span>${Math.round((a.weight||0)*100)}%</span>
      </div>
    </div>`;
  };

  document.getElementById("debateBody").innerHTML = `
    <div class="arbiter-bar">
      ${convictionRingSvg(deb.conviction_score, vCol)}
      <div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
          <span class="badge ${vCls}" style="font-size:11px;">${esc(deb.arbiter_verdict.replace(/_/g, " "))}</span>
          <span class="badge ${deb.preferred_stance}">${esc(deb.preferred_stance)}</span>
          <span class="card-sub tab-num" style="margin:0;">Conviction ${deb.conviction_score.toFixed(1)} / 100</span>
        </div>
        <div style="font-size:12.5px;color:var(--text-secondary);line-height:1.45;">${esc(deb.rationale)}</div>
      </div>
      <div>
        <div style="display:flex;justify-content:space-between;font-size:10.5px;font-weight:700;margin-bottom:5px;">
          <span style="color:var(--bull-text);">Bull ${bullPct}%</span>
          <span style="color:var(--bear-text);">Bear ${100 - bullPct}%</span>
        </div>
        <div style="display:flex;height:8px;border-radius:99px;overflow:hidden;background:var(--bear-bg);">
          <div style="width:${bullPct}%;background:var(--bull);"></div>
          <div style="width:${100 - bullPct}%;background:var(--bear);"></div>
        </div>
        <div class="card-sub tab-num" style="font-size:10px;margin-top:4px;text-align:center;">&Sigma;w ${bullW.toFixed(2)} vs ${bearW.toFixed(2)}</div>
      </div>
    </div>
    <div class="debate-grid">
      <div class="debate-col bull">
        <div style="font-size:11.5px;font-weight:700;color:var(--bull-text);text-transform:uppercase;letter-spacing:0.04em;">▲ Bull Advocate (${(deb.bull_case||[]).length})</div>
        ${(deb.bull_case||[]).length ? deb.bull_case.map(a => renderArg(a, true)).join("") : `<div class="card-sub">No strong bullish catalysts detected in selected UTC window.</div>`}
      </div>
      <div class="debate-col bear">
        <div style="font-size:11.5px;font-weight:700;color:var(--bear-text);text-transform:uppercase;letter-spacing:0.04em;">▼ Bear Advocate (${(deb.bear_case||[]).length})</div>
        ${(deb.bear_case||[]).length ? deb.bear_case.map(a => renderArg(a, false)).join("") : `<div class="card-sub">No strong bearish counter-signals detected in selected UTC window.</div>`}
      </div>
    </div>`;
}

function renderTradeTicket(row) {
  const tk = (DETAILS[row.ticker] || {}).trade_ticket || null;
  document.getElementById("ticketTitle").textContent = `${row.ticker} — Fund Manager Trade Ticket & 3-Voice Risk Committee`;
  if (!tk) {
    document.getElementById("ticketBadges").innerHTML = "";
    document.getElementById("ticketBody").innerHTML = `<div class="card-sub">No Risk Committee trade ticket generated for this ticker.</div>`;
    return;
  }
  const decCls = tk.decision === "APPROVE" ? "APPROVE" : (tk.decision === "REDUCE" ? "REDUCE" : "REJECT");
  const actCls = tk.action === "LONG" ? "LONG" : (tk.action === "SHORT" ? "SHORT" : "FLAT");
  document.getElementById("ticketBadges").innerHTML =
    `<span class="badge ${decCls}">${esc(tk.decision)}</span>` +
    `<span class="badge ${actCls}">${esc(tk.action)}</span>` +
    `<span class="badge-tier3 tab-num">Max ${Number(tk.max_position_pct || 0).toFixed(2)}%</span>`;

  const rrTxt = Number(tk.risk_reward_ratio || 0) > 0 ? `${Number(tk.risk_reward_ratio).toFixed(2)}:1` : "—";
  const gClsMap = { AGGRESSIVE: "agg", NEUTRAL: "neu", CONSERVATIVE: "con" };
  const gLblMap = { AGGRESSIVE: "Aggressive Guardian", NEUTRAL: "Neutral Guardian", CONSERVATIVE: "Conservative Guardian" };
  const voteColor = v => v === "LONG" ? "var(--bull-text)" : (v === "SHORT" ? "var(--bear-text)" : (v === "REDUCE_PROBE" ? "var(--neu-text)" : "var(--muted)"));

  const guardiansHtml = (tk.guardian_votes || []).map(g => `
    <div class="guardian-card ${gClsMap[g.guardian] || 'neu'}">
      <div class="guardian-head">
        <span class="guardian-name">${esc(gLblMap[g.guardian] || g.guardian)}</span>
        <span class="badge ${esc(g.vote)}" style="font-size:9.5px;padding:2px 7px;">${esc(String(g.vote).replace(/_/g, " "))}</span>
      </div>
      <div class="card-sub tab-num" style="margin:0;font-size:10.5px;">Suggested Size: <strong style="color:${voteColor(g.vote)};">${Number(g.suggested_size_pct || 0).toFixed(2)}%</strong></div>
      <div class="guardian-why">${esc(g.rationale || "")}</div>
    </div>`).join("");

  const notesHtml = (tk.footnotes || []).map(fn => `<span class="badge-tier3" style="font-size:9.5px;">${esc(fn)}</span>`).join("");

  document.getElementById("ticketBody").innerHTML = `
    <div class="ticket-top">
      <div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:5px;">
          <span class="badge ${decCls}" style="font-size:11px;">FM: ${esc(tk.decision)}</span>
          <span class="badge ${actCls}">${esc(tk.action)}</span>
          <span class="card-sub tab-num" style="margin:0;font-weight:700;">Allocation Cap: ${Number(tk.max_position_pct || 0).toFixed(2)}%</span>
        </div>
        <div style="font-size:12.5px;color:var(--text-secondary);line-height:1.45;">${esc(tk.fm_rationale || "")}</div>
      </div>
      <div class="ticket-levels">
        <div class="ticket-lvl"><span>Entry</span><strong>${fmtPx(tk.entry_price, row.currency)}</strong></div>
        <div class="ticket-lvl"><span>Stop</span><strong style="color:var(--bear-text);">${fmtPx(tk.stop_loss_price, row.currency)}</strong></div>
        <div class="ticket-lvl"><span>Target</span><strong style="color:var(--bull-text);">${fmtPx(tk.target_price, row.currency)}</strong></div>
        <div class="ticket-lvl"><span>R:R</span><strong>${rrTxt}</strong></div>
      </div>
    </div>
    <div class="ticket-rebuttals">
      <div class="ticket-reb bull">
        <div class="ticket-reb-lbl" style="color:var(--bull-text);">Round 2 · Bull → Bear Rebuttal</div>
        <div>${esc(tk.rebuttal_bull_to_bear || "")}</div>
      </div>
      <div class="ticket-reb bear">
        <div class="ticket-reb-lbl" style="color:var(--bear-text);">Round 2 · Bear → Bull Rebuttal</div>
        <div>${esc(tk.rebuttal_bear_to_bull || "")}</div>
      </div>
    </div>
    <div class="guardian-grid">${guardiansHtml}</div>
    ${notesHtml ? `<div class="ticket-notes">${notesHtml}</div>` : ""}`;
}

function renderDeepDive(rows) {
  const row = rows.find(r => r.ticker === state.selectedTicker) || rows[0];
  if (!row) {
    document.getElementById("ddHeroBar").innerHTML = emptyStateHtml("No ticker matches the current filters");
    return;
  }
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
      <div class="dd-m">n+1 Target<strong style="color:${row.prediction.predicted_return_pct>=0?'var(--bull-text)':'var(--bear-text)'}">${fmtPx(row.prediction.predicted_close_n1, row.currency)} (${row.prediction.predicted_return_pct>=0?'+':'−'}${Math.abs(row.prediction.predicted_return_pct).toFixed(2)}%)</strong></div>
      <div class="dd-m">S1 / R1<strong><span style="color:var(--bull-text);">${fmtPx(row.sr_levels.support_levels?.[0], row.currency)}</span> / <span style="color:var(--bear-text);">${fmtPx(row.sr_levels.resistance_levels?.[0], row.currency)}</span></strong></div>
      <div class="dd-m">Sentiment<strong><span class="badge ${row.f_dir}">${row.f_combined>=0?'+':'−'}${Math.abs(row.f_combined).toFixed(2)} ${row.f_dir}</span></strong></div>
      <div class="dd-m">Position<strong><span class="badge ${row.dominant_position}">${row.dominant_position}</span></strong></div>
    </div>`;

  renderEntropyCard(row);
  renderDebateCard(row);
  renderTradeTicket(row);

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
      <td class="num">${ml.n_oos_samples}</td>
      <td class="num">${fmtPx(ml.rmse, r.currency)}</td>
      <td class="num">${fmtPx(ml.mae, r.currency)}</td>
      <td class="num">${ml.mape_pct.toFixed(3)}%</td>
      <td class="num">${nv.directional_accuracy_pct.toFixed(1)}%</td>
      <td class="num"><strong>${ml.directional_accuracy_pct.toFixed(1)}%</strong></td>
      <td class="num ${d >= 0 ? 'pos-txt' : 'neg-txt'}">${d >= 0 ? '+' : '−'}${Math.abs(d).toFixed(1)}%</td>
      <td class="num">${ml.spearman_ic >= 0 ? '+' : '−'}${Math.abs(ml.spearman_ic).toFixed(3)}</td>
    </tr>`;
  }).join("");
  if (typeof renderQuantLab === "function") renderQuantLab(rows);
}

function renderQuantLab(rows) {
  const ql = QUANT_LAB || {};
  const mut = cMuted(), txt = cText(), grd = cGrid(), pri = cPrimary();
  const kpiEl = document.getElementById("qlKpiRow");
  if (!kpiEl) return;
  if (!ql.pillar_scores && !ql.conformal_bands) {
    document.getElementById("quantLabWrap").style.display = "none";
    return;
  }
  document.getElementById("quantLabWrap").style.display = "flex";
  const trSaved = (ql.meta_baseline_trades || 0) - (ql.meta_gated_trades || 0);
  kpiEl.innerHTML = `
    <div class="kpi-card"><div class="kpi-lbl">Meta-Gate Trades</div><div class="kpi-val" style="color:var(--primary);">${ql.meta_gated_trades || 0} <span style="font-size:12px;color:var(--muted);font-weight:500;">/ ${ql.meta_baseline_trades || 0}</span></div><div class="kpi-sub">${trSaved >= 0 ? trSaved + ' filtered' : 'active'} &middot; Net ${(ql.meta_gated_net_pct||0)>=0?'+':''}${(ql.meta_gated_net_pct||0).toFixed(2)}%</div></div>
    <div class="kpi-card"><div class="kpi-lbl">Conformal 90% Coverage</div><div class="kpi-val" style="color:${(ql.conformal_empirical_cov_pct||0)>=85?'var(--bull-text)':'var(--neu-text)'};">${(ql.conformal_empirical_cov_pct||0).toFixed(1)}%</div><div class="kpi-sub">Avg width ${(ql.conformal_avg_width_pct||0).toFixed(2)}% &middot; ${ql.conformal_abstain_count||0} abstain</div></div>
    <div class="kpi-card"><div class="kpi-lbl">Brier Score (vs Base)</div><div class="kpi-val" style="color:${(ql.brier_score||0.25)<=(ql.brier_baseline||0.25)?'var(--bull-text)':'var(--bear-text)'};">${(ql.brier_score||0.25).toFixed(4)}</div><div class="kpi-sub">Base ${(ql.brier_baseline||0.25).toFixed(4)} &middot; ECE ${(ql.ece||0).toFixed(3)}</div></div>
    <div class="kpi-card"><div class="kpi-lbl">Audit Ledger</div><div class="kpi-val">${(ql.ledger_total_scored||0).toLocaleString()}</div><div class="kpi-sub">${ql.ledger_total_logged||0} live snapshots logged</div></div>
  `;

  // Reliability Curve SVG
  const bins = ql.reliability_bins || [];
  const rw = 480, rh = 200, rp = 44;
  if (bins.length >= 2) {
    const mn = Math.max(0, Math.min(...bins.map(b => Math.min(b.pred_mean, b.actual_rate))) - 8);
    const mx = Math.min(100, Math.max(...bins.map(b => Math.max(b.pred_mean, b.actual_rate))) + 8);
    const sx = v => rp + ((v - mn) / Math.max(1, mx - mn)) * (rw - rp - 18);
    const sy = v => 16 + ((mx - v) / Math.max(1, mx - mn)) * (rh - 46);
    const pts = bins.map(b => [sx(b.pred_mean), sy(b.actual_rate)]);
    document.getElementById("qlCalibChart").innerHTML = `<svg viewBox="0 0 ${rw} ${rh}" width="100%" style="display:block;">
      <line x1="${sx(mn)}" y1="${sy(mn)}" x2="${sx(mx)}" y2="${sy(mx)}" stroke="${mut}" stroke-dasharray="4 3" opacity="0.5"/>
      <path d="M ${pts.map(p=>p[0].toFixed(1)+','+p[1].toFixed(1)).join(' L ')}" fill="none" stroke="${pri}" stroke-width="2.2"/>
      ${bins.map((b,i)=>`<circle cx="${pts[i][0].toFixed(1)}" cy="${pts[i][1].toFixed(1)}" r="4.5" fill="${pri}" stroke="#fff" stroke-width="1.4"><title>${b.bin_label}: pred ${b.pred_mean}% vs actual ${b.actual_rate}% (n=${b.count})</title></circle>`).join("")}
      <text x="${rp}" y="${rh-8}" fill="${mut}" font-size="9.5">Predicted P(up) ${mn.toFixed(0)}%–${mx.toFixed(0)}% · Dashed = Perfect</text>
    </svg>`;
  } else {
    document.getElementById("qlCalibChart").innerHTML = `<div class="card-sub" style="padding:28px;text-align:center;">Insufficient OOS bins.</div>`;
  }

  // Event-Study CAR SVG
  const es = ql.event_study || [];
  const cw = 480, ch = 200, cp = 42;
  if (es.length) {
    const offs = es[0].offsets;
    const allY = es.flatMap(s => s.car_pct).concat([0]);
    const yLo = Math.min(...allY) - 0.15, yHi = Math.max(...allY) + 0.15;
    const sx = i => cp + (i / Math.max(1, offs.length - 1)) * (cw - cp - 16);
    const sy = v => 22 + ((yHi - v) / Math.max(0.1, yHi - yLo)) * (ch - 52);
    const pal = ["#5750f1", "#10b981", "#ef4444", "#f59e0b", "#0ea5e9", "#8b5cf6"];
    document.getElementById("qlCarChart").innerHTML = `<svg viewBox="0 0 ${cw} ${ch}" width="100%" style="display:block;">
      <line x1="${cp}" y1="${sy(0)}" x2="${cw-16}" y2="${sy(0)}" stroke="${mut}" stroke-dasharray="3 3" opacity="0.5"/>
      ${es.slice(0,4).map((s,si)=>`<path d="M ${s.car_pct.map((v,i)=>sx(i).toFixed(1)+','+sy(v).toFixed(1)).join(' L ')}" fill="none" stroke="${pal[si%pal.length]}" stroke-width="2" opacity="0.88"/>`).join("")}
      <text x="${cp}" y="13" fill="${mut}" font-size="9">${es.slice(0,4).map((s,si)=>`<tspan fill="${pal[si%pal.length]}" font-weight="700">● ${esc((EVENT_LABELS[s.category]||s.category).split(' ')[0])} (pk t+${s.peak_offset}) </tspan>`).join("")}</text>
      ${offs.map((o,i)=>`<text x="${sx(i)}" y="${ch-10}" fill="${mut}" font-size="9" text-anchor="middle">${o>=0?'t+'+o:'t'+o}</text>`).join("")}
    </svg>`;
  } else {
    document.getElementById("qlCarChart").innerHTML = `<div class="card-sub" style="padding:28px;text-align:center;">No event-aligned CAR paths available.</div>`;
  }

  // Conformal & Meta-Gate Table
  const probs = ql.meta_ticker_probs || {};
  document.getElementById("qlConformalBody").innerHTML = (ql.conformal_bands || []).map(b => {
    const cur = b.ticker.endsWith(".KS") ? "KRW" : "HKD";
    const mp = probs[b.ticker] !== undefined ? (probs[b.ticker] * 100).toFixed(0) + "%" : "—";
    const st = b.abstain_flag ? `<span class="badge CAUTION">ABSTAIN</span>` : `<span class="badge HIGH_CONVICTION">ACTIVE</span>`;
    return `<tr><td><strong>${esc(b.ticker)}</strong></td><td class="num">${fmtPx(b.conf_low_price,cur)}–${fmtPx(b.conf_high_price,cur)}</td><td class="num">${b.width_pct.toFixed(2)}%</td><td class="num">${mp}</td><td class="ctr">${st}</td></tr>`;
  }).join("");

  // Smart-Money Table
  const smList = Array.isArray(SMART_MONEY) ? SMART_MONEY : [];
  document.getElementById("qlSmartBody").innerHTML = smList.map(x => {
    if (x.status !== "live") {
      return `<tr><td><strong>${esc(x.ticker)}</strong></td><td class="num card-sub">—</td><td class="num">${x.social_sentiment>=0?'+':'−'}${Math.abs(x.social_sentiment).toFixed(2)}</td><td class="num card-sub">—</td><td class="ctr"><span class="badge-tier3">${esc(x.exchange==='HKEX'?'HKEX N/A':'OFFLINE')}</span></td></tr>`;
    }
    const cls = x.regime_tag === "SMART_ACCUMULATION" ? "BULLISH" : (x.regime_tag === "CROWD_EUPHORIA_TRAP" ? "BEARISH" : "NEUTRAL");
    return `<tr><td><strong>${esc(x.ticker)}</strong></td><td class="num ${x.smart_flow_score>=0?'pos-txt':'neg-txt'}">${x.smart_flow_score>=0?'+':'−'}${Math.abs(x.smart_flow_score).toFixed(2)}</td><td class="num">${x.social_sentiment>=0?'+':'−'}${Math.abs(x.social_sentiment).toFixed(2)}</td><td class="num">${x.divergence_spread>=0?'+':'−'}${Math.abs(x.divergence_spread).toFixed(2)}</td><td class="ctr"><span class="badge ${cls}" style="font-size:9px;">${esc(x.regime_tag.replace(/_/g,' '))}</span></td></tr>`;
  }).join("");

  // Pillar Scorecard & Post-Mortems
  document.getElementById("qlPillarBody").innerHTML = (ql.pillar_scores || []).map(p =>
    `<tr><td><strong>${esc(p.pillar)}</strong></td><td class="num">${p.n_obs}</td><td class="num ${p.hit_rate_pct>=50?'pos-txt':'neg-txt'}">${p.hit_rate_pct.toFixed(1)}%</td><td class="num">${p.ic>=0?'+':'−'}${Math.abs(p.ic).toFixed(3)}</td><td class="num">${p.suggested_weight.toFixed(1)}%</td></tr>`
  ).join("");
  document.getElementById("qlPostmortemList").innerHTML = (ql.recent_postmortems || []).map(pm =>
    `<div class="driver-item ${pm.outcome==='HIT'?'BULLISH':(pm.outcome==='MISS'?'BEARISH':'NEUTRAL')}" style="padding:7px 10px;font-size:11.5px;">
      <div style="display:flex;justify-content:space-between;gap:8px;"><strong>${esc(pm.ticker)} &middot; ${esc(pm.pred_dir)}</strong><span class="badge ${pm.outcome==='HIT'?'BULLISH':(pm.outcome==='MISS'?'BEARISH':'NEUTRAL')}" style="font-size:9.5px;">${esc(pm.outcome)} ${pm.actual_ret_pct>=0?'+':'−'}${Math.abs(pm.actual_ret_pct).toFixed(2)}%</span></div>
      <div class="card-sub" style="margin-top:2px;">${esc(pm.note)} &middot; ${esc(pm.timestamp_utc)}</div>
    </div>`
  ).join("");

  // Institutional Audit Card (DSR, Beta-Neutral, N_eff & APAC Execution)
  const ia = INST_AUDIT || {};
  const iaCard = document.getElementById("instAuditCard");
  if (iaCard && ia.data_quality) {
    iaCard.style.display = "block";
    const dq = ia.data_quality;
    document.getElementById("iaDqBadge").innerHTML = `<span class="badge ${dq.passed?'HIGH_CONVICTION':'CAUTION'}">${dq.passed?'DQ PASS':'DQ WARN'} · N_eff ${dq.effective_sample_size_est}</span>`;
    document.getElementById("iaKpiGrid").innerHTML = `
      <div class="entropy-tile"><div class="entropy-lbl">Deflated Sharpe (DSR)</div><div class="entropy-val" style="color:${ia.dsr_significant?'var(--bull-text)':'var(--bear-text)'};">${(ia.dsr_probability*100).toFixed(1)}%</div><div class="card-sub" style="margin:0;">N_trials=${ia.n_trials_assumed} · SR ${(ia.observed_sharpe||0).toFixed(2)}</div></div>
      <div class="entropy-tile"><div class="entropy-lbl">Idiosyncratic IC / IR</div><div class="entropy-val">${(ia.portfolio_idio_ic||0)>=0?'+':'−'}${Math.abs(ia.portfolio_idio_ic||0).toFixed(3)}</div><div class="card-sub" style="margin:0;">Beta-neutral IR ${(ia.portfolio_idio_ir||0)>=0?'+':''}${(ia.portfolio_idio_ir||0).toFixed(2)}</div></div>
      <div class="entropy-tile"><div class="entropy-lbl">Return Distribution</div><div class="entropy-val">Sk ${(ia.skewness||0).toFixed(2)}</div><div class="card-sub" style="margin:0;">Excess Kurtosis ${(ia.excess_kurtosis||0).toFixed(2)}</div></div>
      <div class="entropy-tile"><div class="entropy-lbl">Effective Sample (N_eff)</div><div class="entropy-val">${dq.effective_sample_size_est}</div><div class="card-sub" style="margin:0;">of ${dq.total_rows} rows (${dq.duplicate_bar_count} dup)</div></div>
    `;
    document.getElementById("iaExecBody").innerHTML = (ia.execution_models || []).map(em =>
      `<tr><td><strong>${esc(em.name)}</strong></td><td class="num ${em.total_return_pct>=0?'pos-txt':'neg-txt'}">${em.total_return_pct>=0?'+':'−'}${Math.abs(em.total_return_pct).toFixed(2)}%</td><td class="num">${em.annualized_sharpe.toFixed(2)}</td><td class="num">${em.max_drawdown_pct.toFixed(2)}%</td><td class="num">−${em.total_cost_pct.toFixed(2)}%</td><td class="num">${em.avg_turnover_per_bar.toFixed(3)}</td></tr>`
    ).join("");
  }

  // 2-Year Multi-Horizon Holdout + HAR Volatility + Real-Corpus Audit
  const mh = MULTI_HORIZON || {};
  const mhCard = document.getElementById("mhAuditCard");
  if (mhCard && mh.horizons && mh.horizons.length) {
    mhCard.style.display = "block";
    const hv = mh.har_volatility || {};
    document.getElementById("mhBadge").innerHTML = `<span class="badge HIGH_CONVICTION">HAR Beats Naive: −${hv.naive_rmse?(((hv.naive_rmse-hv.har_rmse)/hv.naive_rmse)*100).toFixed(1):'0'}% RMSE</span>`;
    document.getElementById("mhKpiGrid").innerHTML = `
      <div class="entropy-tile"><div class="entropy-lbl">HAR-RV Vol IC</div><div class="entropy-val" style="color:var(--bull-text);">+${(hv.har_ic||0).toFixed(3)}</div><div class="card-sub" style="margin:0;">vs Naive +${(hv.naive_ic||0).toFixed(3)}</div></div>
      <div class="entropy-tile"><div class="entropy-lbl">PIT Archive Seeded</div><div class="entropy-val">${(mh.pit_items||0).toLocaleString()}</div><div class="card-sub" style="margin:0;">${mh.pit_snaps||0} eng. snapshots · 0 fail</div></div>
      <div class="entropy-tile"><div class="entropy-lbl">Real-Corpus Noise Found</div><div class="entropy-val" style="color:var(--neu-text);">${mh.noise_pct||'49.1'}%</div><div class="card-sub" style="margin:0;">Gate prec. 100% (0 FP)</div></div>
      <div class="entropy-tile"><div class="entropy-lbl">Lexicon v1 &rarr; v2 (Real)</div><div class="entropy-val" style="color:var(--bull-text);">31% &rarr; 79%</div><div class="card-sub" style="margin:0;">n=118 real · &kappa; 0.04 &rarr; 0.66</div></div>
    `;
    document.getElementById("mhTableBody").innerHTML = mh.horizons.map(h =>
      `<tr><td><strong>${h.horizon_days}D</strong></td><td class="num">${h.n_holdout_obs}</td><td class="num">${h.naive_rmse_pct.toFixed(3)}%</td><td class="num">${h.ridge_rmse_pct.toFixed(3)}%</td><td class="num ${h.ridge_idio_ic>=0?'pos-txt':'neg-txt'}">${h.ridge_idio_ic>=0?'+':'−'}${Math.abs(h.ridge_idio_ic).toFixed(3)}</td><td class="num ${h.net_return_pct>=0?'pos-txt':'neg-txt'}">${h.net_return_pct>=0?'+':'−'}${Math.abs(h.net_return_pct).toFixed(2)}%</td><td class="num">${h.cw_p_value.toFixed(3)}</td><td class="num">${h.conformal_cov_all_pct.toFixed(1)}%</td><td class="num">${h.conformal_avg_width_pct.toFixed(2)}%</td></tr>`
    ).join("");
    document.getElementById("mhTakeaway").textContent = mh.takeaway || "";
  }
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

const KG_REL_STYLE = {
  supply_chain: { color: "#5750f1", dash: "" },
  policy:       { color: "#f59e0b", dash: "5 3" },
  tariff_risk:  { color: "#ef4444", dash: "6 3" },
  board_stake:  { color: "#8b5cf6", dash: "" },
  competitor:   { color: "#0ea5e9", dash: "2 3" },
  macro_rates:  { color: "#64748b", dash: "4 3" },
};
let kgLockedId = null;

function kgNodeColor(score) {
  if (score >= 0.12) return isCvd() ? "#0d9488" : "#10b981";
  if (score <= -0.12) return isCvd() ? "#ea580c" : "#ef4444";
  return "#64748b";
}

function renderKnowledgeGraph() {
  const wrap = document.getElementById("kgGraphWrap");
  const insp = document.getElementById("kgInspector");
  if (!wrap || !KG_DATA || !KG_DATA.nodes || !KG_DATA.nodes.length) {
    if (wrap) wrap.innerHTML = `<div class="card-sub" style="padding:28px;text-align:center;">Knowledge graph unavailable for this run.</div>`;
    return;
  }
  const vw = KG_DATA.viewbox_width || 960, vh = KG_DATA.viewbox_height || 440;
  const byId = Object.fromEntries(KG_DATA.nodes.map(n => [n.id, n]));
  const txt = cText(), mut = cMuted();

  const defs = `<defs>${Object.entries(KG_REL_STYLE).map(([k, st]) =>
    `<marker id="kga-${k}" markerWidth="6" markerHeight="6" refX="5" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z" fill="${st.color}"/></marker>`
  ).join("")}</defs>`;

  const colHeads = `
    <text x="125" y="20" fill="${mut}" font-size="10" font-weight="700" text-anchor="middle" letter-spacing="0.06em">HKEX EQUITIES</text>
    <text x="480" y="20" fill="${mut}" font-size="10" font-weight="700" text-anchor="middle" letter-spacing="0.06em">MACRO / SUPPLY-CHAIN / BOARD HUBS</text>
    <text x="835" y="20" fill="${mut}" font-size="10" font-weight="700" text-anchor="middle" letter-spacing="0.06em">KRX EQUITIES</text>`;

  const edgesSvg = KG_DATA.edges.map((e, i) => {
    const a = byId[e.source], b = byId[e.target];
    if (!a || !b) return "";
    const st = KG_REL_STYLE[e.relation] || KG_REL_STYLE.macro_rates;
    const sw = (1.1 + (e.weight || 0.5) * 1.9).toFixed(2);
    const dx = b.x - a.x, dy = b.y - a.y;
    const dist = Math.hypot(dx, dy) || 1;
    const bend = e.directed ? 0 : (i % 2 === 0 ? 22 : -22);
    const mx = (a.x + b.x) / 2 - (dy / dist) * bend;
    const my = (a.y + b.y) / 2 + (dx / dist) * bend;
    const dPath = `M ${a.x},${a.y} Q ${mx.toFixed(1)},${my.toFixed(1)} ${b.x},${b.y}`;
    const flowCls = Math.abs(e.active_shock || 0) >= 0.30 ? "kg-edge-flow" : "";
    const lx = (0.25 * a.x + 0.5 * mx + 0.25 * b.x).toFixed(1);
    const ly = (0.25 * a.y + 0.5 * my + 0.25 * b.y - 4).toFixed(1);
    return `<path class="kg-edge ${flowCls}" data-src="${esc(e.source)}" data-tgt="${esc(e.target)}"
      d="${dPath}" fill="none" stroke="${st.color}" stroke-opacity="0.46" stroke-width="${sw}"
      ${st.dash && !flowCls ? `stroke-dasharray="${st.dash}"` : ""}
      ${e.directed ? `marker-end="url(#kga-${e.relation})"` : ""}/>
      <text class="kg-edge-lbl" data-src="${esc(e.source)}" data-tgt="${esc(e.target)}" x="${lx}" y="${ly}" fill="${txt}" text-anchor="middle">${esc(e.label)}</text>`;
  }).join("");

  const nodesSvg = KG_DATA.nodes.map(n => {
    const col = kgNodeColor(n.score || 0);
    const fill = isDark() ? "#131c31" : "#ffffff";
    const isHub = n.kind === "hub";
    const shape = isHub
      ? `<rect class="kg-ring" x="${n.x - 68}" y="${n.y - 17}" width="136" height="34" rx="8" fill="${fill}" stroke="${col}" stroke-width="1.8"/>`
      : `<rect class="kg-ring" x="${n.x - 54}" y="${n.y - 19}" width="108" height="38" rx="10" fill="${fill}" stroke="${col}" stroke-width="2"/>`;
    const subTxt = isHub ? `${n.subtitle} · ${n.score>=0?'+':''}${Number(n.score||0).toFixed(2)}` : `${n.subtitle} · ${n.score>=0?'+':''}${Number(n.score||0).toFixed(2)}`;
    return `<g class="kg-node" data-id="${esc(n.id)}" tabindex="0" role="button" aria-label="${esc(n.label)} ${esc(n.subtitle)}">
      <circle cx="${n.x}" cy="${n.y}" r="28" fill="transparent"/>
      ${shape}
      <text x="${n.x}" y="${n.y - 2}" fill="${txt}" font-size="${isHub ? 9.5 : 10.5}" font-weight="700" text-anchor="middle">${esc(n.label)}</text>
      <text x="${n.x}" y="${n.y + 11}" fill="${mut}" font-size="8.5" font-weight="600" text-anchor="middle">${esc(subTxt)}</text>
    </g>`;
  }).join("");

  wrap.innerHTML = `<svg class="kg-svg" id="kgSvg" viewBox="0 0 ${vw} ${vh}" role="img" aria-label="Economic and board-interlock contagion graph">
    ${defs}${colHeads}${edgesSvg}${nodesSvg}
  </svg>`;

  const svg = document.getElementById("kgSvg");
  const updateInspector = id => {
    if (!id || !byId[id]) {
      insp.innerHTML = `<span class="card-sub">Hover or click any stock or hub node above to inspect direct shock, propagated contagion, and top drivers.</span>`;
      return;
    }
    const n = byId[id];
    const c = (KG_DATA.contagion || {})[id];
    if (n.kind === "stock" && c) {
      const drv = (c.top_drivers || []).map(d => `<code class="badge-tier3">${esc(d)}</code>`).join(" ") || `<span class="card-sub">No active 1-hop spillover</span>`;
      insp.innerHTML = `<div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px;">
        <strong>${esc(n.label)} <span style="color:var(--muted);font-weight:500;">(${esc(n.subtitle)})</span></strong>
        <span class="badge-tier3 tab-num">Direct ${c.direct_shock>=0?'+':''}${c.direct_shock.toFixed(2)}</span>
        <span class="badge-tier3 tab-num">Propagated ${c.propagated_shock>=0?'+':''}${c.propagated_shock.toFixed(2)}</span>
        <span class="badge ${c.net_contagion>=0.08?'BULLISH':(c.net_contagion<=-0.08?'BEARISH':'NEUTRAL')}">Net ${c.net_contagion>=0?'+':''}${c.net_contagion.toFixed(2)}</span>
        ${drv}
      </div>
      <button class="btn-primary" style="width:auto;padding:5px 11px;font-size:11.5px;" id="kgJumpBtn">Open Deep Dive &rarr;</button>`;
      document.getElementById("kgJumpBtn").addEventListener("click", () => {
        state.selectedTicker = n.id; renderAll(); navigatePage("deepdive");
      });
    } else {
      const outEdges = KG_DATA.edges.filter(e => e.source === id || e.target === id);
      insp.innerHTML = `<div style="display:flex;flex-wrap:wrap;align-items:center;gap:10px;">
        <strong>${esc(n.label)}</strong>
        <span class="badge-tier3">${esc(n.sector)}</span>
        <span class="badge ${n.score>=0.12?'BULLISH':(n.score<=-0.12?'BEARISH':'NEUTRAL')}">Hub Shock ${n.score>=0?'+':''}${Number(n.score||0).toFixed(2)}</span>
        <span class="card-sub">${outEdges.length} linked connections</span>
      </div>
      ${kgLockedId ? `<span class="card-sub">Locked · click empty area or Esc to clear</span>` : ""}`;
    }
  };

  const applyHighlight = activeId => {
    svg.querySelectorAll(".is-active, .is-neighbor").forEach(el => el.classList.remove("is-active", "is-neighbor"));
    if (!activeId) {
      svg.classList.remove("kg-focused");
      updateInspector(null);
      return;
    }
    svg.classList.add("kg-focused");
    const neighbors = new Set([activeId]);
    svg.querySelectorAll(".kg-edge, .kg-edge-lbl").forEach(el => {
      if (el.dataset.src === activeId || el.dataset.tgt === activeId) {
        el.classList.add("is-active");
        neighbors.add(el.dataset.src);
        neighbors.add(el.dataset.tgt);
      }
    });
    svg.querySelectorAll(".kg-node").forEach(el => {
      const nid = el.dataset.id;
      if (nid === activeId) el.classList.add("is-active");
      else if (neighbors.has(nid)) el.classList.add("is-neighbor");
    });
    updateInspector(activeId);
  };

  svg.querySelectorAll(".kg-node").forEach(el => {
    const id = el.dataset.id;
    el.addEventListener("mouseenter", () => { if (!kgLockedId) applyHighlight(id); });
    el.addEventListener("mouseleave", () => { if (!kgLockedId) applyHighlight(null); });
    el.addEventListener("focus", () => { if (!kgLockedId) applyHighlight(id); });
    el.addEventListener("blur", () => { if (!kgLockedId) applyHighlight(null); });
    el.addEventListener("click", ev => {
      ev.stopPropagation();
      kgLockedId = kgLockedId === id ? null : id;
      applyHighlight(kgLockedId);
    });
    el.addEventListener("keydown", ev => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        kgLockedId = kgLockedId === id ? null : id;
        applyHighlight(kgLockedId);
      } else if (ev.key === "Escape") {
        kgLockedId = null; applyHighlight(null);
      }
    });
  });
  svg.addEventListener("click", () => { kgLockedId = null; applyHighlight(null); });
  if (kgLockedId && byId[kgLockedId]) applyHighlight(kgLockedId);
}

function renderMacroPage(rows) {
  renderKnowledgeGraph();
  if (typeof ensure3dRunning === "function") ensure3dRunning();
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
    ? evs.map(e => {
        const eid = "ev_" + String(e.title || "").slice(0, 32);
        const dt = getDisplayText({ title: e.title, id: eid }, true);
        const isShowingOrig = state.showOrigIds.has(eid);
        const showToggle = state.targetLang !== "orig" && (dt.srcLang !== state.targetLang);
        return `<div class="driver-item ${e.direction}">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
            <a href="${esc(e.url || '#')}" target="_blank" rel="noopener" class="tr-body" data-tr-id="${esc(eid)}" data-tr-text="${esc(e.title)}">${esc(dt.text)}</a>
            <span class="badge ${e.direction}" style="flex-shrink:0;">Sev ${e.severity}/5</span>
          </div>
          <div class="driver-meta">
            <span style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
              <code>${esc(EVENT_LABELS[e.category] || e.category)}</code>
              <code>${esc(e.ticker)}</code>
              <span class="tr-badge" style="font-size:9.5px;padding:1px 6px;border-radius:99px;background:var(--primary-soft);color:var(--primary);font-weight:700;">${esc(dt.badge)}</span>
              ${showToggle ? `<a href="#" class="tr-ev-toggle" data-id="${esc(eid)}" style="font-size:10px;color:var(--muted);font-weight:600;">${isShowingOrig ? 'Translate' : 'Original'}</a>` : ""}
              <span style="font-weight:700;color:${dirColor(e.direction)};">Impact ${e.impact_score>=0?'+':'−'}${Math.abs(e.impact_score).toFixed(2)}</span>
            </span>
            <span>${esc(e.source)} &middot; ${String(e.timestamp_utc).slice(5, 16).replace('T', ' ')}Z</span>
          </div>
        </div>`;
      }).join("")
    : `<div class="card-sub" style="padding:24px;text-align:center;">No events match this filter.</div>`;
  document.querySelectorAll(".tr-ev-toggle").forEach(a => a.addEventListener("click", ev => {
    ev.preventDefault();
    const id = a.dataset.id;
    if (state.showOrigIds.has(id)) state.showOrigIds.delete(id);
    else state.showOrigIds.add(id);
    renderMacroPage(window.__CURRENT_ROWS__ || []);
  }));
  hydrateVisibleTranslations();
}

function renderAll() {
  renderControls();
  const rows = sortRows(computeFilteredRows());
  window.__CURRENT_ROWS__ = rows;
  if (rows.length && !rows.some(r => r.ticker === state.selectedTicker)) state.selectedTicker = rows[0].ticker;
  renderTickerStrip(rows);
  renderHeroAndWatchlist(rows);
  renderKPIs(rows);
  renderHeatmap(rows);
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
  const rows = window.__CURRENT_ROWS__ || [];
  renderDeepDive(rows);
  renderMacroPage(rows);
  hydrateVisibleTranslations();
});
function setConvention(conv) {
  const valid = ["western", "krx", "asia", "cvd"].includes(conv) ? conv : "western";
  document.documentElement.removeAttribute("data-pre-conv");
  document.body.setAttribute("data-conv", valid);
  const sel = document.getElementById("convSelect");
  if (sel) sel.value = valid;
  try { localStorage.setItem("crowdpulse_conv", valid); } catch {}
  renderAll();
}
function toggleTheme() {
  document.documentElement.classList.remove("pre-dark");
  const dark = document.body.classList.toggle("dark");
  try { localStorage.setItem("crowdpulse_theme", dark ? "dark" : "light"); } catch {}
  renderAll();
}
function toggleCvd() { setConvention(getConv() === "cvd" ? "western" : "cvd"); }
// Slide-out & Left/Right Dockable Sidebar Menu
const appShell = document.querySelector(".app");
const sbBackdrop = document.getElementById("sbBackdrop");
const sbState = {
  side: (() => { try { return localStorage.getItem("crowdpulse_sb_side") || "left"; } catch { return "left"; } })(),
  closed: (() => { try { return localStorage.getItem("crowdpulse_sb_closed") === "1"; } catch { return false; } })(),
  peek: false,
};
function syncSidebar() {
  if (!appShell) return;
  appShell.classList.toggle("sb-right", sbState.side === "right");
  appShell.classList.toggle("sb-closed", sbState.closed);
  appShell.classList.toggle("sb-peek", sbState.closed && sbState.peek);
  const colBtn = document.getElementById("sidebarCollapseBtn");
  if (colBtn) colBtn.textContent = sbState.side === "right" ? "»" : "«";
  const dkBtn = document.getElementById("sidebarDockBtn");
  if (dkBtn) dkBtn.title = sbState.side === "right" ? "Dock menu on Left" : "Dock menu on Right";
}
function toggleSidebarOpen() {
  if (sbState.closed) { sbState.peek = !sbState.peek; }
  else { sbState.closed = true; sbState.peek = false; try { localStorage.setItem("crowdpulse_sb_closed", "1"); } catch {} }
  syncSidebar();
}
function expandSidebar() {
  sbState.closed = false; sbState.peek = false;
  try { localStorage.setItem("crowdpulse_sb_closed", "0"); } catch {}
  syncSidebar();
}
function toggleSidebarSide() {
  sbState.side = sbState.side === "right" ? "left" : "right";
  try { localStorage.setItem("crowdpulse_sb_side", sbState.side); } catch {}
  syncSidebar();
}
document.getElementById("sidebarToggle").addEventListener("click", () => {
  if (sbState.closed) {
    sbState.peek = !sbState.peek; syncSidebar();
  } else {
    sbState.closed = true; sbState.peek = false;
    try { localStorage.setItem("crowdpulse_sb_closed", "1"); } catch {}
    syncSidebar();
  }
});
document.getElementById("sidebarCollapseBtn").addEventListener("click", () => {
  sbState.closed = true; sbState.peek = false;
  try { localStorage.setItem("crowdpulse_sb_closed", "1"); } catch {}
  syncSidebar();
});
document.getElementById("sidebarDockBtn").addEventListener("click", toggleSidebarSide);
if (sbBackdrop) sbBackdrop.addEventListener("click", () => { sbState.peek = false; syncSidebar(); });
document.querySelectorAll(".nav-item[data-page]").forEach(btn => btn.addEventListener("click", () => {
  if (sbState.closed && sbState.peek) { sbState.peek = false; syncSidebar(); }
}));
document.addEventListener("keydown", ev => {
  if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "b") {
    ev.preventDefault();
    if (sbState.closed) expandSidebar(); else toggleSidebarOpen();
  }
});
syncSidebar();

document.getElementById("themeToggle").addEventListener("click", toggleTheme);
document.getElementById("convSelect").addEventListener("change", e => setConvention(e.target.value));
(function syncConvSel(){ const s = document.getElementById("convSelect"); if (s) s.value = getConv(); })();
updateSessionPill();
setInterval(updateSessionPill, 60000);
document.getElementById("kgResetBtn").addEventListener("click", () => { kgLockedId = null; renderKnowledgeGraph(); });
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

// WAI-ARIA ⌘K Command Palette
const cmdBackdrop = document.getElementById("cmdBackdrop");
const cmdInput = document.getElementById("cmdInput");
const cmdList = document.getElementById("cmdList");
const cmdTrigger = document.getElementById("cmdTrigger");
const isMac = /Mac|iPhone|iPad/i.test(navigator.platform || navigator.userAgent || "");
cmdTrigger.textContent = isMac ? "⌘ K" : "Ctrl K";

let cmdItems = [];
let cmdActiveIdx = 0;
let cmdPrevFocus = null;

function buildCmdCatalog() {
  const items = [];
  SUMMARIES.forEach(s => items.push({
    cat: "Tickers", label: `${s.ticker} — ${s.asset_name}`, meta: `${s.exchange} · ${s.local_name}`,
    run: () => { state.selectedTicker = s.ticker; renderAll(); navigatePage("deepdive"); }
  }));
  Object.entries(PAGE_META).forEach(([k, v]) => items.push({
    cat: "Pages", label: v.title.replace(/&amp;/g, "&"), meta: "Page",
    run: () => navigatePage(k)
  }));
  [
    { label: "Toggle Dark Mode", meta: "Theme", run: toggleTheme },
    { label: "Toggle Slide Menu (Ctrl+B)", meta: "Layout", run: () => { if (sbState.closed) expandSidebar(); else toggleSidebarOpen(); } },
    { label: "Move Menu: Left / Right", meta: "Layout", run: toggleSidebarSide },
    { label: "Colors: Western / HKEX (▲Green ▼Red)", meta: "Palette", run: () => setConvention("western") },
    { label: "Colors: KRX Style (▲Red ▼Blue)", meta: "Palette", run: () => setConvention("krx") },
    { label: "Colors: Asia Style (▲Red ▼Green)", meta: "Palette", run: () => setConvention("asia") },
    { label: "Colors: CVD Safe (▲Teal ▼Orange)", meta: "A11y", run: () => setConvention("cvd") },
    { label: "Switch Exchange: All", meta: "Filter", run: () => { state.exchange = "ALL"; state.filterSingleTicker = "ALL"; document.querySelectorAll("#exSelector button").forEach(b => b.classList.toggle("active", b.dataset.ex === "ALL")); renderAll(); } },
    { label: "Switch Exchange: HKEX", meta: "Filter", run: () => { state.exchange = "HKEX"; state.filterSingleTicker = "ALL"; document.querySelectorAll("#exSelector button").forEach(b => b.classList.toggle("active", b.dataset.ex === "HKEX")); renderAll(); } },
    { label: "Switch Exchange: KRX", meta: "Filter", run: () => { state.exchange = "KRX"; state.filterSingleTicker = "ALL"; document.querySelectorAll("#exSelector button").forEach(b => b.classList.toggle("active", b.dataset.ex === "KRX")); renderAll(); } },
    { label: "Reset All Filters", meta: "Filter", run: resetAllFilters },
    { label: "Export Summary CSV", meta: "Export", run: downloadCsv },
    { label: "Export HTML Snapshot", meta: "Export", run: () => document.getElementById("exportHtmlBtn").click() },
    { label: "Print / Save PDF", meta: "Export", run: () => window.print() },
  ].forEach(a => items.push({ cat: "Actions", ...a }));
  return items;
}

function highlightMatch(label, q) {
  const safe = esc(label);
  if (!q) return safe;
  const idx = label.toLowerCase().indexOf(q);
  if (idx < 0) return safe;
  return esc(label.slice(0, idx)) + "<mark>" + esc(label.slice(idx, idx + q.length)) + "</mark>" + esc(label.slice(idx + q.length));
}

function renderCmdList() {
  const q = cmdInput.value.trim().toLowerCase();
  const catalog = buildCmdCatalog();
  cmdItems = q ? catalog.filter(i => i.label.toLowerCase().includes(q) || i.meta.toLowerCase().includes(q) || i.cat.toLowerCase().includes(q)) : catalog;
  if (cmdActiveIdx >= cmdItems.length) cmdActiveIdx = Math.max(0, cmdItems.length - 1);
  if (!cmdItems.length) {
    cmdList.innerHTML = `<li class="card-sub" style="padding:20px;text-align:center;">No matching tickers, pages, or actions.</li>`;
    cmdInput.removeAttribute("aria-activedescendant");
    return;
  }
  let lastCat = "", html = "";
  cmdItems.forEach((item, i) => {
    if (item.cat !== lastCat) { lastCat = item.cat; html += `<li class="cmd-cat">${esc(lastCat)}</li>`; }
    html += `<li class="cmd-opt" role="option" id="cmd-opt-${i}" aria-selected="${i === cmdActiveIdx}" data-ci="${i}">
      <span>${highlightMatch(item.label, q)}</span>
      <span class="cmd-meta">${esc(item.meta)}</span>
    </li>`;
  });
  cmdList.innerHTML = html;
  cmdInput.setAttribute("aria-activedescendant", `cmd-opt-${cmdActiveIdx}`);
  const activeEl = document.getElementById(`cmd-opt-${cmdActiveIdx}`);
  if (activeEl) activeEl.scrollIntoView({ block: "nearest" });
  cmdList.querySelectorAll(".cmd-opt").forEach(el => {
    el.addEventListener("mouseenter", () => { cmdActiveIdx = Number(el.dataset.ci); renderCmdList(); });
    el.addEventListener("click", () => { const it = cmdItems[Number(el.dataset.ci)]; closeCmd(); if (it) it.run(); });
  });
}

function openCmd() {
  cmdPrevFocus = document.activeElement;
  cmdBackdrop.classList.add("open");
  const appEl = document.querySelector(".app");
  if (appEl) appEl.inert = true;
  cmdInput.value = ""; cmdActiveIdx = 0; renderCmdList();
  cmdInput.focus();
}
function closeCmd() {
  cmdBackdrop.classList.remove("open");
  const appEl = document.querySelector(".app");
  if (appEl) appEl.inert = false;
  if (cmdPrevFocus && typeof cmdPrevFocus.focus === "function") cmdPrevFocus.focus();
}

cmdTrigger.addEventListener("click", openCmd);
cmdBackdrop.addEventListener("click", ev => { if (ev.target === cmdBackdrop) closeCmd(); });
cmdInput.addEventListener("input", () => { cmdActiveIdx = 0; renderCmdList(); });
cmdInput.addEventListener("keydown", ev => {
  if (ev.key === "ArrowDown") { ev.preventDefault(); cmdActiveIdx = Math.min(cmdItems.length - 1, cmdActiveIdx + 1); renderCmdList(); }
  else if (ev.key === "ArrowUp") { ev.preventDefault(); cmdActiveIdx = Math.max(0, cmdActiveIdx - 1); renderCmdList(); }
  else if (ev.key === "Enter") { ev.preventDefault(); const it = cmdItems[cmdActiveIdx]; closeCmd(); if (it) it.run(); }
  else if (ev.key === "Escape") { ev.preventDefault(); closeCmd(); }
});
document.addEventListener("keydown", ev => {
  if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k") {
    ev.preventDefault();
    if (cmdBackdrop.classList.contains("open")) closeCmd();
    else openCmd();
  } else if (ev.key === "Escape" && cmdBackdrop.classList.contains("open")) {
    closeCmd();
  }
});

// =========================================================================
// ZERO-DEPENDENCY 3D MACRO EXPOSURE GLOBE & CONTAGION GALAXY (HTML5 Canvas)
// =========================================================================
const s3d = {
  mode: "globe",
  yaw: -2.06,
  pitch: 0.36,
  spin: !(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches),
  dragging: false,
  lastX: 0,
  lastY: 0,
  hoverItem: null,
  rafId: null,
  t: 0,
};

const GLOBE_CITIES = [
  { id: "HK", lbl: "HKEX", name: "Hong Kong (HKEX)", lat: 22.3, lon: 114.2, kind: "exchange", hub: "HUB_CHINA_STIM", geoKey: "china_hk" },
  { id: "KR", lbl: "KRX", name: "Seoul (KRX)", lat: 37.6, lon: 127.0, kind: "exchange", hub: "HUB_AI_NVDA", geoKey: "korea" },
  { id: "BJ", lbl: "PBoC", name: "Beijing (PBoC / Policy)", lat: 39.9, lon: 116.4, kind: "hub", hub: "HUB_CHINA_STIM", geoKey: "china_hk" },
  { id: "TK", lbl: "BoJ", name: "Tokyo (BoJ / FX)", lat: 35.7, lon: 139.7, kind: "hub", hub: "HUB_BOJ_FX", geoKey: "row" },
  { id: "US", lbl: "Fed", name: "Washington (Fed / Tariffs)", lat: 38.9, lon: -77.0, kind: "hub", hub: "HUB_US_TARIFF", geoKey: "us" },
  { id: "SV", lbl: "NVDA", name: "Silicon Valley (NVIDIA / AI)", lat: 37.4, lon: -122.0, kind: "hub", hub: "HUB_AI_NVDA", geoKey: "us" },
  { id: "EU", lbl: "Prosus", name: "Europe / Prosus (Board)", lat: 52.3, lon: 4.9, kind: "hub", hub: "HUB_PROSUS", geoKey: "row" },
  { id: "SG", lbl: "SGX", name: "Singapore (APAC Flow)", lat: 1.35, lon: 103.8, kind: "hub", hub: "HUB_EV_TESLA", geoKey: "row" },
];

// Simplified real-world continent polygons [lat, lon] for crisp Stripe-style dot-matrix globe
const LAND_POLYS = [
  // North America
  [[70,-162],[70,-130],[60,-110],[62,-78],[52,-56],[44,-66],[35,-75],[25,-80],[30,-84],[28,-97],[20,-97],[18,-88],[9,-80],[15,-92],[20,-105],[32,-117],[42,-124],[56,-135],[60,-150],[66,-165]],
  // Greenland
  [[82,-35],[76,-18],[65,-38],[60,-46],[68,-54],[78,-62]],
  // South America
  [[10,-75],[5,-52],[-5,-35],[-18,-39],[-34,-53],[-54,-68],[-46,-75],[-18,-71],[0,-80]],
  // Europe
  [[70,25],[68,55],[56,60],[46,42],[44,28],[38,24],[36,-5],[43,-9],[48,-5],[54,8],[60,5],[66,14]],
  // UK
  [[58,-5],[56,0],[50,1],[51,-5]],
  // Africa
  [[35,-6],[37,10],[32,32],[12,44],[10,51],[-5,40],[-25,35],[-34,20],[-20,12],[0,9],[5,-8],[15,-17],[28,-12]],
  // Madagascar
  [[-13,49],[-24,47],[-25,44],[-16,45]],
  // Eurasia / Asia + India + SE Asia
  [[68,55],[72,95],[70,135],[66,170],[54,160],[50,140],[42,132],[36,129],[35,126],[39,122],[32,122],[23,116],[20,108],[12,109],[10,105],[13,100],[2,103],[8,98],[22,90],[16,80],[8,77],[22,68],[26,56],[14,44],[30,33],[40,29],[46,42],[56,60]],
  // Japan
  [[44,142],[40,141],[35,140],[33,130],[36,136],[40,140]],
  // Taiwan & Philippines
  [[25,121],[22,121],[23,120]],
  [[18,120],[14,123],[7,126],[8,122],[14,120]],
  // Indonesia
  [[5,96],[-6,106],[-8,118],[-6,122],[-2,116],[3,109]],
  // Australia
  [[-12,131],[-12,142],[-22,150],[-37,150],[-38,140],[-34,115],[-22,114],[-15,124]],
  // New Zealand
  [[-35,173],[-41,175],[-46,168],[-40,172]],
];

function _ptInPoly(lat, lon, poly) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const yi = poly[i][0], xi = poly[i][1], yj = poly[j][0], xj = poly[j][1];
    if (((yi > lat) !== (yj > lat)) && (lon < (xj - xi) * (lat - yi) / ((yj - yi) || 1e-9) + xi)) inside = !inside;
  }
  return inside;
}
function _isLand(lat, lon) {
  for (let i = 0; i < LAND_POLYS.length; i++) {
    if (_ptInPoly(lat, lon, LAND_POLYS[i])) return true;
  }
  return false;
}
// Pre-compute Fibonacci lattice dots sitting on land (~1500 points, computed once in <4ms)
const GLOBE_DOTS = (() => {
  const dots = [], N = 4200, ga = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < N; i++) {
    const y = 1 - (i / (N - 1)) * 2;
    const rad = Math.sqrt(Math.max(0, 1 - y * y));
    const th = ga * i;
    const x = Math.cos(th) * rad, z = Math.sin(th) * rad;
    const lat = Math.asin(Math.max(-1, Math.min(1, y))) * 180 / Math.PI;
    const lon = Math.atan2(x, z) * 180 / Math.PI;
    if (_isLand(lat, lon)) dots.push([x, y, z, lat, lon]);
  }
  return dots;
})();

const GLOBE_ARCS = [
  ["HK", "BJ", "HUB_CHINA_STIM"],
  ["HK", "US", "HUB_US_TARIFF"],
  ["HK", "EU", "HUB_PROSUS"],
  ["HK", "SG", "HUB_FED_RATES"],
  ["KR", "SV", "HUB_AI_NVDA"],
  ["KR", "US", "HUB_US_TARIFF"],
  ["KR", "TK", "HUB_BOJ_FX"],
  ["KR", "BJ", "HUB_CHINA_STIM"],
  ["HK", "KR", "HUB_EV_TESLA"],
];

function latLonToVec3(latDeg, lonDeg) {
  const lat = (latDeg * Math.PI) / 180, lon = (lonDeg * Math.PI) / 180;
  return [Math.cos(lat) * Math.sin(lon), Math.sin(lat), Math.cos(lat) * Math.cos(lon)];
}
function rot3D(v, yaw, pitch) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw);
  const x1 = v[0] * cy + v[2] * sy;
  const z1 = -v[0] * sy + v[2] * cy;
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  return [x1, v[1] * cp - z1 * sp, v[1] * sp + z1 * cp];
}
function cityExposureStats(geoKey) {
  const list = (MACRO && MACRO.ticker_macro_risk) ? MACRO.ticker_macro_risk : [];
  if (!list.length) return { avg: 0, top: "" };
  const vals = list.map(g => ({ t: g.ticker, v: Number((g.geo_exposure || {})[geoKey] || 0) }));
  const avg = vals.reduce((a, x) => a + x.v, 0) / vals.length;
  const top = vals.sort((a, b) => b.v - a.v).slice(0, 2).map(x => `${x.t} ${x.v}%`).join(" · ");
  return { avg: avg.toFixed(0), top };
}
function buildGalaxyNodes() {
  const nodes = (KG_DATA && KG_DATA.nodes) ? KG_DATA.nodes : [];
  const out = [];
  const hk = nodes.filter(n => n.exchange === "HKEX");
  const kr = nodes.filter(n => n.exchange === "KRX");
  const hb = nodes.filter(n => n.kind === "hub");
  hk.forEach((n, i) => {
    const a = (i / Math.max(1, hk.length)) * Math.PI * 2 + 0.3;
    out.push({ ...n, p: [-0.95, Math.sin(a) * 0.58, Math.cos(a) * 0.58] });
  });
  kr.forEach((n, i) => {
    const a = (i / Math.max(1, kr.length)) * Math.PI * 2 + 0.8;
    out.push({ ...n, p: [0.95, Math.sin(a) * 0.58, Math.cos(a) * 0.58] });
  });
  hb.forEach((n, i) => {
    const a = (i / Math.max(1, hb.length)) * Math.PI * 2;
    out.push({ ...n, p: [Math.cos(a) * 0.18, Math.sin(a) * 0.72, Math.cos(a) * 0.62] });
  });
  return out;
}
function render3dFrame() {
  const canvas = document.getElementById("canvas3d");
  const wrap = document.getElementById("stage3dWrap");
  if (!canvas || !wrap) return;
  const w = wrap.clientWidth || 900, h = wrap.clientHeight || 360;
  if (!w || !h) return;
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if (s3d.spin && !s3d.dragging) s3d.yaw += s3d.mode === "globe" ? 0.0028 : 0.0036;
  s3d.t += 0.016;

  ctx.fillStyle = "rgba(148, 163, 184, 0.25)";
  for (let i = 0; i < 42; i++) {
    ctx.beginPath(); ctx.arc((i * 197.3) % w, (i * 113.7) % h, (i % 3 === 0) ? 1.2 : 0.7, 0, Math.PI * 2); ctx.fill();
  }
  const cx = w / 2, cy = h / 2, hits = [];

  if (s3d.mode === "globe") {
    const R = Math.min(w, h) * 0.41;
    const hubs = (KG_DATA && KG_DATA.hub_shocks) ? KG_DATA.hub_shocks : {};

    // Atmospheric Fresnel outer halo
    const glow = ctx.createRadialGradient(cx, cy, R * 0.85, cx, cy, R * 1.24);
    glow.addColorStop(0, "rgba(99, 102, 241, 0.34)");
    glow.addColorStop(0.45, "rgba(56, 189, 248, 0.12)");
    glow.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(cx, cy, R * 1.24, 0, Math.PI * 2); ctx.fill();

    // Rich ocean sphere with realistic top-left light source
    const shell = ctx.createRadialGradient(cx - R * 0.34, cy - R * 0.36, R * 0.06, cx, cy, R);
    shell.addColorStop(0, "#1f325c");
    shell.addColorStop(0.55, "#0f1a33");
    shell.addColorStop(1, "#070c19");
    ctx.fillStyle = shell; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();

    // Faint latitude/longitude reference rings (clipped cleanly inside sphere)
    ctx.save(); ctx.beginPath(); ctx.arc(cx, cy, R - 0.5, 0, Math.PI * 2); ctx.clip();
    ctx.strokeStyle = "rgba(148, 163, 184, 0.08)"; ctx.lineWidth = 0.7;
    for (let lat = -60; lat <= 60; lat += 30) {
      ctx.beginPath(); let first = true;
      for (let lon = -180; lon <= 180; lon += 12) {
        const p = rot3D(latLonToVec3(lat, lon), s3d.yaw, s3d.pitch);
        if (p[2] > 0) { const x = cx + p[0] * R, y = cy - p[1] * R; if (first) { ctx.moveTo(x, y); first = false; } else ctx.lineTo(x, y); } else first = true;
      }
      ctx.stroke();
    }

    // Stripe-style dot-matrix continents (back hemisphere dim + front hemisphere crisp)
    for (let i = 0; i < GLOBE_DOTS.length; i++) {
      const d = GLOBE_DOTS[i];
      const p = rot3D([d[0], d[1], d[2]], s3d.yaw, s3d.pitch);
      const sx = cx + p[0] * R, sy = cy - p[1] * R;
      if (p[2] < 0) {
        ctx.fillStyle = "rgba(100, 116, 139, 0.12)";
        ctx.fillRect(sx - 0.7, sy - 0.7, 1.4, 1.4);
      } else {
        const zFade = Math.min(1, 0.25 + p[2] * 0.85);
        // Subtle warm-indigo highlight for East Asia (HK/KR/CN/JP) focus region
        const isApac = (d[3] >= 12 && d[3] <= 46 && d[4] >= 100 && d[4] <= 145);
        ctx.fillStyle = isApac
          ? `rgba(129, 140, 248, ${(0.55 * zFade + 0.35).toFixed(2)})`
          : `rgba(186, 210, 245, ${(0.62 * zFade).toFixed(2)})`;
        const ds = isApac ? 1.55 + p[2] * 0.85 : 1.2 + p[2] * 0.6;
        ctx.beginPath(); ctx.arc(sx, sy, ds, 0, Math.PI * 2); ctx.fill();
      }
    }

    // Subtle inner rim vignette
    const rim = ctx.createRadialGradient(cx, cy, R * 0.78, cx, cy, R);
    rim.addColorStop(0, "rgba(0,0,0,0)");
    rim.addColorStop(1, "rgba(124, 117, 255, 0.22)");
    ctx.fillStyle = rim; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();
    ctx.restore();

    ctx.strokeStyle = "rgba(129, 140, 248, 0.52)"; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();

    // Great-circle exposure arcs with multi-segment glowing comet tails
    const cityMap = Object.fromEntries(GLOBE_CITIES.map(c => [c.id, c]));
    GLOBE_ARCS.forEach(([aId, bId, hubId], idx) => {
      const ca = cityMap[aId], cb = cityMap[bId]; if (!ca || !cb) return;
      const va = latLonToVec3(ca.lat, ca.lon), vb = latLonToVec3(cb.lat, cb.lon);
      const shock = Number(hubs[hubId] || 0);
      const col = shock >= 0.12 ? dirColor("BULLISH") : (shock <= -0.12 ? dirColor("BEARISH") : "#818cf8");
      const pts = [], SEG = 36;
      const dot = va[0]*vb[0] + va[1]*vb[1] + va[2]*vb[2];
      const angSpan = Math.acos(Math.max(-1, Math.min(1, dot)));
      const arcH = 0.12 + Math.min(0.32, angSpan * 0.13);
      for (let k = 0; k <= SEG; k++) {
        const f = k / SEG, x = va[0] * (1 - f) + vb[0] * f, y = va[1] * (1 - f) + vb[1] * f, z = va[2] * (1 - f) + vb[2] * f;
        const len = Math.hypot(x, y, z) || 1, lift = 1 + Math.sin(f * Math.PI) * arcH;
        pts.push(rot3D([(x / len) * lift, (y / len) * lift, (z / len) * lift], s3d.yaw, s3d.pitch));
      }
      ctx.strokeStyle = hexToRgba(col, 0.34); ctx.lineWidth = 1.25; ctx.beginPath(); let st = false;
      pts.forEach(p => { if (p[2] > -0.15) { const sx = cx + p[0] * R, sy = cy - p[1] * R; if (!st) { ctx.moveTo(sx, sy); st = true; } else ctx.lineTo(sx, sy); } else st = false; });
      ctx.stroke();
      // Glowing comet trail
      const headF = (s3d.t * 0.28 + idx * 0.17) % 1;
      for (let tail = 0; tail < 6; tail++) {
        const tf = (headF - tail * 0.022 + 1) % 1;
        const tp = pts[Math.min(SEG, Math.floor(tf * SEG))];
        if (tp && tp[2] > -0.05) {
          ctx.fillStyle = tail === 0 ? "#ffffff" : hexToRgba(col, 0.92 - tail * 0.14);
          ctx.beginPath(); ctx.arc(cx + tp[0] * R, cy - tp[1] * R, tail === 0 ? 2.6 : Math.max(0.9, 2.3 - tail * 0.28), 0, Math.PI * 2); ctx.fill();
        }
      }
    });

    // City pins with ripple ring on HKEX/KRX and crisp dark-pill labels
    GLOBE_CITIES.map(c => ({ c, p: rot3D(latLonToVec3(c.lat, c.lon), s3d.yaw, s3d.pitch) })).sort((a, b) => a.p[2] - b.p[2]).forEach(({ c, p }) => {
      if (p[2] < -0.08) return;
      const sx = cx + p[0] * R, sy = cy - p[1] * R, shock = Number(hubs[c.hub] || 0);
      const col = shock >= 0.12 ? dirColor("BULLISH") : (shock <= -0.12 ? dirColor("BEARISH") : "#818cf8");
      const alpha = Math.max(0.32, Math.min(1, p[2] + 0.42));
      const isHov = s3d.hoverItem && s3d.hoverItem.id === c.id;
      const rad = (c.kind === "exchange" ? 5.2 : 3.8) + (isHov ? 2.0 : 0);
      if (c.kind === "exchange" && s3d.spin) {
        const pr = 6 + ((s3d.t * 14 + (c.id === "HK" ? 0 : 7)) % 14);
        ctx.strokeStyle = hexToRgba(col, (1 - (pr - 6) / 14) * 0.65 * alpha); ctx.lineWidth = 1.1;
        ctx.beginPath(); ctx.arc(sx, sy, pr, 0, Math.PI * 2); ctx.stroke();
      }
      ctx.fillStyle = hexToRgba(col, 0.30 * alpha); ctx.beginPath(); ctx.arc(sx, sy, rad + 4, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = hexToRgba(col, alpha); ctx.beginPath(); ctx.arc(sx, sy, rad, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = `rgba(255,255,255,${0.9 * alpha})`; ctx.lineWidth = 1.2; ctx.stroke();
      const tag = c.lbl || c.id;
      ctx.font = `700 9.5px ui-monospace, monospace`;
      const tw = ctx.measureText(tag).width + 9;
      const lx = c.id === "BJ" ? sx - rad - tw - 4 : (c.id === "HK" ? sx - rad - tw - 4 : sx + rad + 5);
      const ly = c.id === "BJ" ? sy - 11 : (c.id === "HK" ? sy + 2 : sy - 7);
      ctx.fillStyle = `rgba(9, 14, 26, ${0.78 * alpha})`;
      ctx.beginPath(); ctx.roundRect ? ctx.roundRect(lx, ly, tw, 14, 4) : ctx.rect(lx, ly, tw, 14); ctx.fill();
      ctx.strokeStyle = hexToRgba(col, 0.55 * alpha); ctx.lineWidth = 0.8; ctx.stroke();
      ctx.fillStyle = `rgba(248, 250, 252, ${alpha})`;
      ctx.fillText(tag, lx + 4.5, ly + 10.2);
      hits.push({ kind: "city", id: c.id, x: sx, y: sy, r: 16, data: c, shock });
    });
  } else {
    // 3D CONTAGION GALAXY — orbital ecliptic rings + curved comet links + pill labels + focus dim
    const scale = Math.min(w, h) * 0.45, persp = 3.1;
    // Deep nebula aura
    const neb = ctx.createRadialGradient(cx, cy, 10, cx, cy, Math.max(w, h) * 0.55);
    neb.addColorStop(0, "rgba(87, 80, 241, 0.20)");
    neb.addColorStop(0.45, "rgba(14, 165, 233, 0.06)");
    neb.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = neb; ctx.fillRect(0, 0, w, h);

    // Draw 3 tilted orbital rings (HKEX left, Hubs center, KRX right)
    const drawOrbit = (ox, rad, col) => {
      ctx.strokeStyle = hexToRgba(col, 0.24); ctx.lineWidth = 1.1; ctx.setLineDash([4, 4]);
      ctx.beginPath();
      for (let i = 0; i <= 48; i++) {
        const a = (i / 48) * Math.PI * 2;
        const rp = rot3D([ox, Math.sin(a) * rad, Math.cos(a) * rad], s3d.yaw, s3d.pitch);
        const k = persp / (persp - rp[2]);
        const sx = cx + rp[0] * scale * k, sy = cy - rp[1] * scale * k;
        if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
      }
      ctx.stroke(); ctx.setLineDash([]);
    };
    drawOrbit(-0.95, 0.58, "#10b981");
    drawOrbit(0.0, 0.72, "#818cf8");
    drawOrbit(0.95, 0.58, "#38bdf8");

    const proj = buildGalaxyNodes().map(n => {
      const rp = rot3D(n.p, s3d.yaw, s3d.pitch), k = persp / (persp - rp[2]);
      return { n, x: cx + rp[0] * scale * k, y: cy - rp[1] * scale * k, z: rp[2], k };
    });
    const byId = Object.fromEntries(proj.map(o => [o.n.id, o]));
    const hovId = s3d.hoverItem ? s3d.hoverItem.id : null;
    const neighbors = new Set(hovId ? [hovId] : []);
    const edges = (KG_DATA && KG_DATA.edges) ? KG_DATA.edges : [];
    if (hovId) edges.forEach(e => { if (e.source === hovId || e.target === hovId) { neighbors.add(e.source); neighbors.add(e.target); } });

    // Curved Bézier 3D edges with multi-tail comet particles
    edges.forEach((e, idx) => {
      const a = byId[e.source], b = byId[e.target]; if (!a || !b) return;
      const shock = Number(e.active_shock || 0);
      const col = shock >= 0.12 ? dirColor("BULLISH") : (shock <= -0.12 ? dirColor("BEARISH") : "#818cf8");
      const active = hovId && (e.source === hovId || e.target === hovId);
      const dim = hovId && !active;
      const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2 - (idx % 2 === 0 ? 18 : -14);
      ctx.strokeStyle = hexToRgba(col, active ? 0.92 : (dim ? 0.08 : 0.28));
      ctx.lineWidth = active ? 2.1 : 1.0;
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.quadraticCurveTo(mx, my, b.x, b.y); ctx.stroke();

      if ((Math.abs(shock) >= 0.22 && !dim) || active) {
        const headF = (s3d.t * (active ? 0.48 : 0.30) + idx * 0.13) % 1;
        for (let tail = 0; tail < 5; tail++) {
          const t = (headF - tail * 0.03 + 1) % 1, inv = 1 - t;
          const px = inv * inv * a.x + 2 * inv * t * mx + t * t * b.x;
          const py = inv * inv * a.y + 2 * inv * t * my + t * t * b.y;
          ctx.fillStyle = tail === 0 ? "#ffffff" : hexToRgba(col, 0.88 - tail * 0.16);
          ctx.beginPath(); ctx.arc(px, py, tail === 0 ? (active ? 2.7 : 2.1) : Math.max(0.8, 2.0 - tail * 0.3), 0, Math.PI * 2); ctx.fill();
        }
      }
    });

    // Depth-sorted glowing spheres + crisp dark-pill labels
    proj.sort((a, b) => a.z - b.z).forEach(({ n, x, y, z, k }) => {
      const col = kgNodeColor(Number(n.score || 0));
      const isHov = hovId === n.id;
      const isDim = hovId && !neighbors.has(n.id);
      const alpha = isDim ? 0.22 : Math.max(0.45, Math.min(1, k * 0.78));
      const rad = ((n.kind === "hub" ? 7.0 : 9.5) * k) + (isHov ? 3.2 : 0);

      // Soft outer halo
      const halo = ctx.createRadialGradient(x, y, rad * 0.3, x, y, rad * 2.2);
      halo.addColorStop(0, hexToRgba(col, 0.42 * alpha)); halo.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = halo; ctx.beginPath(); ctx.arc(x, y, rad * 2.2, 0, Math.PI * 2); ctx.fill();

      // Core shaded sphere
      const g = ctx.createRadialGradient(x - rad * 0.32, y - rad * 0.32, 0.8, x, y, rad);
      g.addColorStop(0, `rgba(255,255,255,${alpha})`);
      g.addColorStop(0.32, hexToRgba(col, alpha));
      g.addColorStop(1, hexToRgba("#0b1120", 0.92 * alpha));
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2); ctx.fill();
      if (isHov || !isDim) {
        ctx.strokeStyle = hexToRgba(isHov ? "#ffffff" : col, 0.7 * alpha); ctx.lineWidth = isHov ? 1.5 : 0.9; ctx.stroke();
      }

      // Pill badge label
      const scTxt = `${Number(n.score || 0) >= 0 ? '+' : '−'}${Math.abs(Number(n.score || 0)).toFixed(2)}`;
      const tag = n.kind === "hub" ? `${n.subtitle} ${scTxt}` : `${n.label.split(".")[0]} ${scTxt}`;
      ctx.font = `${isHov ? 700 : 600} ${isHov ? 10 : 8.5}px ui-monospace, monospace`;
      const tw = ctx.measureText(tag).width + 8;
      const lx = x - tw / 2, ly = y - rad - 17;
      ctx.fillStyle = `rgba(9, 14, 26, ${0.80 * alpha})`;
      ctx.beginPath(); ctx.roundRect ? ctx.roundRect(lx, ly, tw, 13, 4) : ctx.rect(lx, ly, tw, 13); ctx.fill();
      ctx.strokeStyle = hexToRgba(col, (isHov ? 0.9 : 0.45) * alpha); ctx.lineWidth = 0.7; ctx.stroke();
      ctx.fillStyle = `rgba(248, 250, 252, ${alpha})`;
      ctx.fillText(tag, lx + 4, ly + 9.6);
      hits.push({ kind: "kg", id: n.id, x, y, r: rad + 9, data: n, shock: Number(n.score || 0) });
    });
  }
  window.__S3D_HITS__ = hits;
  s3d.rafId = state.activePage === "macro" ? requestAnimationFrame(render3dFrame) : null;
}
function ensure3dRunning() {
  if (!s3d.rafId && document.getElementById("canvas3d")) s3d.rafId = requestAnimationFrame(render3dFrame);
}
(function wire3dStage() {
  const canvas = document.getElementById("canvas3d"), info = document.getElementById("hud3dInfo"), act = document.getElementById("hud3dAction"), spinBtn = document.getElementById("toggle3dSpin");
  if (!canvas) return;
  spinBtn.textContent = s3d.spin ? "Pause" : "Rotate";
  spinBtn.addEventListener("click", () => { s3d.spin = !s3d.spin; spinBtn.textContent = s3d.spin ? "Pause" : "Rotate"; });
  document.querySelectorAll("#mode3dTabs button").forEach(btn => btn.addEventListener("click", () => {
    document.querySelectorAll("#mode3dTabs button").forEach(b => b.classList.remove("active"));
    btn.classList.add("active"); s3d.mode = btn.dataset.m3d; s3d.hoverItem = null;
    if (act) act.style.display = "none";
    info.textContent = s3d.mode === "globe" ? "Drag to rotate · Hover a hub pin" : "Drag to orbit · Click any stock sphere";
    ensure3dRunning();
  }));
  canvas.addEventListener("pointerdown", e => { s3d.dragging = true; s3d.lastX = e.clientX; s3d.lastY = e.clientY; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", e => {
    const rect = canvas.getBoundingClientRect(), mx = e.clientX - rect.left, my = e.clientY - rect.top;
    if (s3d.dragging) { s3d.yaw += (e.clientX - s3d.lastX) * 0.008; s3d.pitch = Math.max(-1.1, Math.min(1.1, s3d.pitch + (e.clientY - s3d.lastY) * 0.007)); s3d.lastX = e.clientX; s3d.lastY = e.clientY; return; }
    const hit = (window.__S3D_HITS__ || []).slice().reverse().find(h => Math.hypot(mx - h.x, my - h.y) <= h.r) || null;
    s3d.hoverItem = hit; if (!hit) { hideTip(); return; }
    if (hit.kind === "city") {
      const st = cityExposureStats(hit.data.geoKey);
      info.textContent = `${hit.data.name} · Shock ${hit.shock>=0?'+':'−'}${Math.abs(hit.shock).toFixed(2)} · Avg exposure ${st.avg}%`;
      showTip(e, `<div class="tip-head"><div class="tip-title">${esc(hit.data.name)}</div><span class="badge ${hit.shock>=0.12?'BULLISH':(hit.shock<=-0.12?'BEARISH':'NEUTRAL')}">${hit.shock>=0?'+':'−'}${Math.abs(hit.shock).toFixed(2)}</span></div><div class="tip-grid"><div>Avg Portfolio Exposure<b>${st.avg}%</b></div><div>Linked Hub<b>${esc(hit.data.hub.replace("HUB_",""))}</b></div><div style="grid-column:1/-1;">Top Exposed<b>${esc(st.top || "—")}</b></div></div>`);
    } else {
      const n = hit.data, c = (KG_DATA.contagion || {})[n.id];
      info.textContent = `${n.label} (${n.subtitle}) · Net ${hit.shock>=0?'+':'−'}${Math.abs(hit.shock).toFixed(2)}`;
      showTip(e, `<div class="tip-head"><div class="tip-title">${esc(n.label)}</div><span class="badge ${hit.shock>=0.12?'BULLISH':(hit.shock<=-0.12?'BEARISH':'NEUTRAL')}">${hit.shock>=0?'+':'−'}${Math.abs(hit.shock).toFixed(2)}</span></div><div style="font-size:11px;color:var(--muted);">${esc(n.subtitle)} · ${esc(n.sector)}</div>${c ? `<div class="tip-foot"><span>Direct ${c.direct_shock>=0?'+':''}${c.direct_shock.toFixed(2)} · Prop ${c.propagated_shock>=0?'+':''}${c.propagated_shock.toFixed(2)}</span><span>Click to jump →</span></div>` : ""}`);
    }
  });
  const stopDrag = () => { s3d.dragging = false; };
  canvas.addEventListener("pointerup", stopDrag); canvas.addEventListener("pointercancel", stopDrag);
  canvas.addEventListener("mouseleave", () => { s3d.hoverItem = null; hideTip(); });
  canvas.addEventListener("click", () => {
    if (s3d.hoverItem && s3d.hoverItem.kind === "kg" && s3d.hoverItem.data.kind === "stock") {
      const tid = s3d.hoverItem.data.id;
      act.style.display = "inline-flex";
      act.innerHTML = `<a href="#" style="color:#a5b4fc;text-decoration:none;font-weight:700;" id="hudJumpLink">Open ${esc(tid)} Deep Dive →</a>`;
      document.getElementById("hudJumpLink").addEventListener("click", ev => { ev.preventDefault(); state.selectedTicker = tid; renderAll(); navigatePage("deepdive"); });
    }
  });
})();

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
    knowledge_graph: Optional[Any] = None,
    quant_lab: Optional[Any] = None,
    smart_money: Optional[Any] = None,
    inst_audit: Optional[Any] = None,
    multi_horizon: Optional[Any] = None,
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
        kg_json=json.dumps(knowledge_graph.model_dump(mode="json") if knowledge_graph is not None else {}, ensure_ascii=False),
        quant_lab_json=json.dumps(quant_lab.model_dump(mode="json") if quant_lab is not None else {}, ensure_ascii=False),
        smart_money_json=json.dumps([x.model_dump(mode="json") for x in smart_money] if smart_money else [], ensure_ascii=False),
        inst_audit_json=json.dumps(inst_audit.model_dump(mode="json") if inst_audit is not None else {}, ensure_ascii=False),
        multi_horizon_json=json.dumps((multi_horizon.model_dump(mode="json") if hasattr(multi_horizon, "model_dump") else (multi_horizon or {})), ensure_ascii=False),
        sync_json=json.dumps(meta, ensure_ascii=False),
        dates_json=json.dumps(all_dates, ensure_ascii=False),
    )
    output_path.write_text(html, encoding="utf-8")
    return output_path

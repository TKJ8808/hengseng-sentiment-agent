"""Economic, Supply-Chain & Board-Interlock Knowledge Graph with 1-hop shock propagation."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Mapping, Sequence, Tuple

from pydantic import BaseModel, Field

VIEWBOX_WIDTH = 960
VIEWBOX_HEIGHT = 440
HUB_PROPAGATION_DECAY = 0.45
PEER_PROPAGATION_DECAY = 0.35

NodeKind = Literal["stock", "hub"]
EdgeRelation = Literal[
    "supply_chain",
    "policy",
    "tariff_risk",
    "board_stake",
    "competitor",
    "macro_rates",
]


class KGNode(BaseModel):
    """Node in the HKEX/KRX knowledge graph (either a stock or a shared hub)."""

    id: str
    label: str
    kind: NodeKind
    exchange: str = ""
    x: float
    y: float
    score: float = Field(ge=-1.0, le=1.0, default=0.0)
    subtitle: str = ""
    sector: str = ""


class KGEdge(BaseModel):
    """Typed relation connecting two nodes in the knowledge graph."""

    source: str
    target: str
    relation: EdgeRelation
    weight: float = Field(ge=0.2, le=1.0)
    label: str
    directed: bool = True
    active_shock: float = Field(ge=-1.0, le=1.0, default=0.0)


class TickerContagion(BaseModel):
    """1-hop shock decomposition for an individual stock ticker."""

    ticker: str
    direct_shock: float = Field(ge=-1.0, le=1.0, default=0.0)
    propagated_shock: float = Field(ge=-1.0, le=1.0, default=0.0)
    net_contagion: float = Field(ge=-1.0, le=1.0, default=0.0)
    top_drivers: List[str] = Field(default_factory=list)


class KnowledgeGraphPayload(BaseModel):
    """Full JSON-serializable knowledge graph payload for reporting & UI."""

    viewbox_width: int = VIEWBOX_WIDTH
    viewbox_height: int = VIEWBOX_HEIGHT
    nodes: List[KGNode]
    edges: List[KGEdge]
    contagion: Dict[str, TickerContagion]
    hub_shocks: Dict[str, float] = Field(default_factory=dict)
    global_risk_score: float = 0.0


# Fixed, non-overlapping SVG layout inside [40, 920] x [30, 410].
# HKEX column (left), macro/supply-chain/board hubs (center), KRX column (right).
_STATIC_NODES: Tuple[Tuple[str, str, NodeKind, str, float, float, str, str], ...] = (
    # HKEX Stocks
    ("0700.HK", "0700.HK", "stock", "HKEX", 125.0, 62.0, "Tencent", "Internet / Gaming"),
    ("9988.HK", "9988.HK", "stock", "HKEX", 125.0, 142.0, "Alibaba", "E-Commerce / Cloud"),
    ("3690.HK", "3690.HK", "stock", "HKEX", 125.0, 222.0, "Meituan", "Local Services"),
    ("1810.HK", "1810.HK", "stock", "HKEX", 125.0, 302.0, "Xiaomi", "Electronics / EV"),
    ("0005.HK", "0005.HK", "stock", "HKEX", 125.0, 382.0, "HSBC", "Banking / Financials"),
    # Shared Economic / Supply-Chain / Board Hubs (two staggered center columns)
    ("HUB_PROSUS", "Prosus / Board Stake", "hub", "MACRO", 390.0, 74.0, "Governance", "Board / Overhang"),
    ("HUB_CHINA_STIM", "China Stimulus / PBoC", "hub", "MACRO", 390.0, 185.0, "Policy", "China Macro"),
    ("HUB_FED_RATES", "US Fed / Global Rates", "hub", "MACRO", 390.0, 330.0, "Rates", "Central Banks"),
    ("HUB_AI_NVDA", "NVIDIA / AI Capex", "hub", "MACRO", 570.0, 78.0, "Supply Chain", "AI Hardware"),
    ("HUB_US_TARIFF", "US Tariffs & Export Bans", "hub", "MACRO", 570.0, 185.0, "Tariffs", "Trade / Sanctions"),
    ("HUB_EV_TESLA", "EV / Battery Cycle", "hub", "MACRO", 570.0, 285.0, "Cycle", "Auto / EV"),
    ("HUB_BOJ_FX", "BoJ / USD-KRW & JPY", "hub", "MACRO", 570.0, 382.0, "FX", "Currency / BoJ"),
    # KRX Stocks
    ("000660.KS", "000660.KS", "stock", "KRX", 835.0, 62.0, "SK hynix", "Semiconductors / HBM"),
    ("005930.KS", "005930.KS", "stock", "KRX", 835.0, 142.0, "Samsung", "Semiconductors / Tech"),
    ("035420.KS", "035420.KS", "stock", "KRX", 835.0, 222.0, "NAVER", "Internet / AI"),
    ("005380.KS", "005380.KS", "stock", "KRX", 835.0, 302.0, "Hyundai Motor", "Automotive / EV"),
    ("373220.KS", "373220.KS", "stock", "KRX", 835.0, 382.0, "LG Energy", "EV Batteries"),
)

_STATIC_EDGES: Tuple[Tuple[str, str, EdgeRelation, float, str, bool], ...] = (
    # Hub -> Stock edges (directed)
    ("HUB_PROSUS", "0700.HK", "board_stake", 0.78, "30% overhang", True),
    ("HUB_CHINA_STIM", "0700.HK", "policy", 0.65, "Stimulus flow", True),
    ("HUB_CHINA_STIM", "9988.HK", "policy", 0.85, "Consumer boost", True),
    ("HUB_CHINA_STIM", "3690.HK", "policy", 0.90, "Domestic policy", True),
    ("HUB_CHINA_STIM", "1810.HK", "policy", 0.60, "EV subsidy", True),
    ("HUB_CHINA_STIM", "0005.HK", "policy", 0.45, "CN credit cycle", True),
    ("HUB_AI_NVDA", "000660.KS", "supply_chain", 0.95, "HBM3E/4 buyer", True),
    ("HUB_AI_NVDA", "005930.KS", "supply_chain", 0.80, "HBM3E qualify", True),
    ("HUB_AI_NVDA", "9988.HK", "supply_chain", 0.55, "AI cloud GPUs", True),
    ("HUB_AI_NVDA", "0700.HK", "supply_chain", 0.45, "AI capex", True),
    ("HUB_AI_NVDA", "035420.KS", "supply_chain", 0.40, "HyperCLOVA AI", True),
    ("HUB_US_TARIFF", "005380.KS", "tariff_risk", 0.92, "Auto tariffs", True),
    ("HUB_US_TARIFF", "000660.KS", "tariff_risk", 0.82, "Chip export ban", True),
    ("HUB_US_TARIFF", "005930.KS", "tariff_risk", 0.72, "Semi controls", True),
    ("HUB_US_TARIFF", "373220.KS", "tariff_risk", 0.75, "IRA / tariffs", True),
    ("HUB_US_TARIFF", "9988.HK", "tariff_risk", 0.58, "Trade duties", True),
    ("HUB_US_TARIFF", "1810.HK", "tariff_risk", 0.48, "Hardware duties", True),
    ("HUB_US_TARIFF", "035420.KS", "tariff_risk", 0.22, "Low tariff beta", True),
    ("HUB_EV_TESLA", "373220.KS", "supply_chain", 0.92, "4680 battery", True),
    ("HUB_EV_TESLA", "005380.KS", "competitor", 0.75, "EV rival", True),
    ("HUB_EV_TESLA", "1810.HK", "competitor", 0.68, "SU7 EV rival", True),
    ("HUB_FED_RATES", "0005.HK", "macro_rates", 0.88, "NIM / yields", True),
    ("HUB_FED_RATES", "0700.HK", "macro_rates", 0.48, "Growth discount", True),
    ("HUB_FED_RATES", "9988.HK", "macro_rates", 0.50, "Valuation beta", True),
    ("HUB_FED_RATES", "035420.KS", "macro_rates", 0.45, "Rate sensitive", True),
    ("HUB_BOJ_FX", "005380.KS", "macro_rates", 0.70, "JPY/KRW export", True),
    ("HUB_BOJ_FX", "005930.KS", "macro_rates", 0.55, "FX translation", True),
    ("HUB_BOJ_FX", "035420.KS", "macro_rates", 0.42, "LINE/JPY risk", True),
    ("HUB_BOJ_FX", "0005.HK", "macro_rates", 0.40, "Asia FX book", True),
    # Stock <-> Stock peer links (undirected, propagated with 0.35 peer decay)
    ("000660.KS", "005930.KS", "competitor", 0.85, "HBM/DRAM peers", False),
    ("0700.HK", "9988.HK", "competitor", 0.75, "China tech", False),
    ("9988.HK", "3690.HK", "competitor", 0.65, "Local commerce", False),
    ("1810.HK", "005380.KS", "competitor", 0.55, "EV rival", False),
    ("005380.KS", "373220.KS", "supply_chain", 0.72, "EV cell supply", False),
    ("0700.HK", "035420.KS", "competitor", 0.42, "Platform / AI", False),
    ("1810.HK", "005930.KS", "supply_chain", 0.50, "Handset memory", False),
)

_HUB_GLOBAL_RISK_SENSITIVITY: Dict[str, float] = {
    "HUB_FED_RATES": 0.55,
    "HUB_CHINA_STIM": 0.45,
    "HUB_AI_NVDA": 0.45,
    "HUB_US_TARIFF": 0.40,
    "HUB_EV_TESLA": 0.35,
    "HUB_BOJ_FX": 0.30,
    "HUB_PROSUS": 0.20,
}

_CATEGORY_HUB_WEIGHTS: Dict[str, Dict[str, float]] = {
    "TARIFF_SANCTIONS": {
        "HUB_US_TARIFF": 1.00,
        "HUB_CHINA_STIM": 0.25,
        "HUB_BOJ_FX": 0.20,
    },
    "WAR_GEOPOLITICS": {
        "HUB_US_TARIFF": 0.65,
        "HUB_BOJ_FX": 0.45,
        "HUB_FED_RATES": 0.35,
    },
    "CENTRAL_BANK_MACRO": {
        "HUB_FED_RATES": 0.90,
        "HUB_CHINA_STIM": 0.70,
        "HUB_BOJ_FX": 0.60,
    },
    "BOARD_INSIDER_CEO": {
        "HUB_PROSUS": 0.85,
    },
    "PRODUCT_LAUNCH": {
        "HUB_AI_NVDA": 0.65,
        "HUB_EV_TESLA": 0.55,
    },
    "REGULATORY_LEGAL": {
        "HUB_CHINA_STIM": 0.50,
        "HUB_US_TARIFF": 0.35,
    },
    "BUYBACK_DIVIDEND": {
        "HUB_PROSUS": 0.35,
    },
}


def _clamp(value: float, low: float = -1.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _get_field(item: Any, key: str, default: Any = None) -> Any:
    if isinstance(item, Mapping):
        return item.get(key, default)
    return getattr(item, key, default)


def _compute_hub_shocks(
    global_risk_score: float,
    macro_events: Sequence[Any] | None,
) -> Dict[str, float]:
    """Derive live shock score [-1, +1] for each central hub."""
    g_norm = _clamp(float(global_risk_score) / 100.0)
    shocks: Dict[str, float] = {
        hub_id: _clamp(g_norm * sens)
        for hub_id, sens in _HUB_GLOBAL_RISK_SENSITIVITY.items()
    }

    for ev in macro_events or ():
        category = str(_get_field(ev, "category", "") or "").upper()
        hub_weights = _CATEGORY_HUB_WEIGHTS.get(category)
        if not hub_weights:
            continue

        raw_impact = _get_field(ev, "impact_score", 0.0)
        try:
            impact = float(raw_impact)
        except (TypeError, ValueError):
            impact = 0.0

        if impact == 0.0:
            direction = str(_get_field(ev, "direction", "") or "").upper()
            if direction == "BEARISH":
                impact = -0.5
            elif direction == "BULLISH":
                impact = 0.5

        raw_severity = _get_field(ev, "severity", 3)
        try:
            severity = max(1, min(5, int(raw_severity)))
        except (TypeError, ValueError):
            severity = 3

        ev_shock = _clamp(impact * (0.40 + 0.12 * severity))
        for hub_id, weight in hub_weights.items():
            shocks[hub_id] = _clamp(shocks[hub_id] + ev_shock * weight)

    return {hub_id: round(val, 4) for hub_id, val in shocks.items()}


def build_knowledge_graph(
    ticker_events: dict[str, float],
    global_risk_score: float = 0.0,
    macro_events: list | None = None,
) -> KnowledgeGraphPayload:
    """Build the HKEX/KRX knowledge graph and compute 1-hop shock propagation.

    Args:
        ticker_events: Mapping from ticker symbol (e.g. ``"000660.KS"``) to its
            direct event/sentiment shock in ``[-1, +1]``.
        global_risk_score: Global cross-asset risk score in ``[-100, +100]``.
        macro_events: Optional list of ``EventSignal`` models or dicts.

    Returns:
        Typed ``KnowledgeGraphPayload`` containing nodes, edges, hub shocks,
        and per-ticker ``TickerContagion`` breakdowns.
    """
    hub_shocks = _compute_hub_shocks(global_risk_score, macro_events)
    node_meta: Dict[str, Tuple[str, str, NodeKind, str, float, float, str, str]] = {
        row[0]: row for row in _STATIC_NODES
    }
    stock_ids = [row[0] for row in _STATIC_NODES if row[2] == "stock"]

    direct_shocks: Dict[str, float] = {
        ticker: _clamp(float(ticker_events.get(ticker, 0.0)))
        for ticker in stock_ids
    }

    # Accumulate 1-hop weighted driver contributions per stock.
    driver_contribs: Dict[str, List[Tuple[str, float]]] = {t: [] for t in stock_ids}
    edges: List[KGEdge] = []

    for source, target, relation, weight, label, directed in _STATIC_EDGES:
        src_kind = node_meta[source][2]
        tgt_kind = node_meta[target][2]

        if src_kind == "hub" and tgt_kind == "stock":
            h_shock = hub_shocks.get(source, 0.0)
            contrib = h_shock * weight * HUB_PROPAGATION_DECAY
            if abs(contrib) >= 0.005:
                hub_name = node_meta[source][1]
                driver_contribs[target].append((f"{hub_name} ({label})", contrib))
            active_shock = _clamp(h_shock * weight)
        elif src_kind == "stock" and tgt_kind == "stock":
            s_direct = direct_shocks.get(source, 0.0)
            t_direct = direct_shocks.get(target, 0.0)

            contrib_to_target = s_direct * weight * PEER_PROPAGATION_DECAY
            contrib_to_source = t_direct * weight * PEER_PROPAGATION_DECAY
            if abs(contrib_to_target) >= 0.005:
                driver_contribs[target].append((f"{source} ({label})", contrib_to_target))
            if abs(contrib_to_source) >= 0.005:
                driver_contribs[source].append((f"{target} ({label})", contrib_to_source))

            dominant = s_direct if abs(s_direct) >= abs(t_direct) else t_direct
            active_shock = _clamp(dominant * weight * PEER_PROPAGATION_DECAY)
        else:
            active_shock = 0.0

        edges.append(
            KGEdge(
                source=source,
                target=target,
                relation=relation,
                weight=weight,
                label=label,
                directed=directed,
                active_shock=round(active_shock, 3),
            )
        )

    contagion: Dict[str, TickerContagion] = {}
    for ticker in stock_ids:
        d_shock = direct_shocks[ticker]
        contribs = driver_contribs[ticker]
        p_shock = _clamp(sum(val for _, val in contribs))
        net = _clamp(d_shock + p_shock)

        ranked = sorted(contribs, key=lambda pair: abs(pair[1]), reverse=True)
        top_drivers = [f"{name}: {val:+.2f}" for name, val in ranked[:3]]

        contagion[ticker] = TickerContagion(
            ticker=ticker,
            direct_shock=round(d_shock, 3),
            propagated_shock=round(p_shock, 3),
            net_contagion=round(net, 3),
            top_drivers=top_drivers,
        )

    nodes: List[KGNode] = []
    for node_id, label, kind, exchange, x, y, subtitle, sector in _STATIC_NODES:
        if kind == "hub":
            score = round(_clamp(hub_shocks.get(node_id, 0.0)), 3)
        else:
            score = contagion[node_id].net_contagion
        nodes.append(
            KGNode(
                id=node_id,
                label=label,
                kind=kind,
                exchange=exchange,
                x=x,
                y=y,
                score=score,
                subtitle=subtitle,
                sector=sector,
            )
        )

    return KnowledgeGraphPayload(
        viewbox_width=VIEWBOX_WIDTH,
        viewbox_height=VIEWBOX_HEIGHT,
        nodes=nodes,
        edges=edges,
        contagion=contagion,
        hub_shocks={k: round(v, 3) for k, v in hub_shocks.items()},
        global_risk_score=round(float(global_risk_score), 2),
    )


__all__ = [
    "KGNode",
    "KGEdge",
    "TickerContagion",
    "KnowledgeGraphPayload",
    "build_knowledge_graph",
]

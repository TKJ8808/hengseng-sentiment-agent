"""Unit tests for the HKEX/KRX Economic, Supply-Chain & Board-Interlock Knowledge Graph."""

from __future__ import annotations

import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sentiment_agent.agents.knowledge_graph import (
    KGEdge,
    KGNode,
    KnowledgeGraphPayload,
    TickerContagion,
    build_knowledge_graph,
)
from sentiment_agent.models import EventSignal

EXPECTED_TICKERS = {
    "0700.HK",
    "9988.HK",
    "3690.HK",
    "1810.HK",
    "0005.HK",
    "005930.KS",
    "000660.KS",
    "035420.KS",
    "005380.KS",
    "373220.KS",
}

EXPECTED_HUBS = {
    "HUB_AI_NVDA",
    "HUB_CHINA_STIM",
    "HUB_US_TARIFF",
    "HUB_PROSUS",
    "HUB_EV_TESLA",
    "HUB_FED_RATES",
    "HUB_BOJ_FX",
}

VALID_RELATIONS = {
    "supply_chain",
    "policy",
    "tariff_risk",
    "board_stake",
    "competitor",
    "macro_rates",
}


class TestKnowledgeGraph(unittest.TestCase):
    def test_schema_nodes_hubs_and_bounds(self) -> None:
        payload = build_knowledge_graph(ticker_events={})
        self.assertIsInstance(payload, KnowledgeGraphPayload)

        node_ids = {n.id for n in payload.nodes}
        stock_nodes = [n for n in payload.nodes if n.kind == "stock"]
        hub_nodes = [n for n in payload.nodes if n.kind == "hub"]

        self.assertEqual({n.id for n in stock_nodes}, EXPECTED_TICKERS)
        self.assertEqual({n.id for n in hub_nodes}, EXPECTED_HUBS)
        self.assertEqual(set(payload.contagion.keys()), EXPECTED_TICKERS)

        for node in payload.nodes:
            self.assertIsInstance(node, KGNode)
            self.assertGreaterEqual(node.x, 40.0)
            self.assertLessEqual(node.x, 920.0)
            self.assertGreaterEqual(node.y, 30.0)
            self.assertLessEqual(node.y, 410.0)
            self.assertGreaterEqual(node.score, -1.0)
            self.assertLessEqual(node.score, 1.0)

        # Ensure no two nodes overlap on the exact same spot
        for i, n1 in enumerate(payload.nodes):
            for n2 in payload.nodes[i + 1 :]:
                dist_sq = (n1.x - n2.x) ** 2 + (n1.y - n2.y) ** 2
                self.assertGreater(dist_sq, 60.0**2, f"Nodes too close: {n1.id} & {n2.id}")

        # Edge integrity and relation/weight validation
        self.assertGreater(len(payload.edges), 20)
        for edge in payload.edges:
            self.assertIsInstance(edge, KGEdge)
            self.assertIn(edge.source, node_ids)
            self.assertIn(edge.target, node_ids)
            self.assertIn(edge.relation, VALID_RELATIONS)
            self.assertGreaterEqual(edge.weight, 0.2)
            self.assertLessEqual(edge.weight, 1.0)
            self.assertTrue(edge.label.strip())

        # Key stock-to-stock peer links exist
        pairs = {frozenset((e.source, e.target)) for e in payload.edges}
        self.assertIn(frozenset(("000660.KS", "005930.KS")), pairs)
        self.assertIn(frozenset(("0700.HK", "9988.HK")), pairs)
        self.assertIn(frozenset(("1810.HK", "005380.KS")), pairs)

    def test_peer_contagion_sk_hynix_to_samsung(self) -> None:
        payload = build_knowledge_graph(
            ticker_events={"000660.KS": -0.8},
            global_risk_score=0.0,
            macro_events=[],
        )
        hynix = payload.contagion["000660.KS"]
        samsung = payload.contagion["005930.KS"]
        hsbc = payload.contagion["0005.HK"]

        self.assertIsInstance(samsung, TickerContagion)
        self.assertAlmostEqual(hynix.direct_shock, -0.8, places=3)
        self.assertAlmostEqual(samsung.direct_shock, 0.0, places=3)
        # 1-hop peer decay: -0.8 * 0.85 * 0.35 = -0.238
        self.assertAlmostEqual(samsung.propagated_shock, -0.238, places=3)
        self.assertLess(samsung.net_contagion, -0.2)
        self.assertTrue(any("000660.KS" in drv for drv in samsung.top_drivers))
        self.assertEqual(hsbc.propagated_shock, 0.0)

        samsung_node = next(n for n in payload.nodes if n.id == "005930.KS")
        self.assertAlmostEqual(samsung_node.score, samsung.net_contagion, places=3)

    def test_tariff_macro_hits_auto_and_hbm_more_than_naver(self) -> None:
        now = datetime(2026, 12, 24, 6, 0, tzinfo=timezone.utc)
        tariff_event = EventSignal(
            event_id="ev-tariff-1",
            category="TARIFF_SANCTIONS",
            ticker="MACRO",
            source="tavily",
            timestamp_utc=now,
            title="New US tariffs on autos and semiconductor export bans",
            direction="BEARISH",
            impact_score=-0.85,
            severity=5,
        )
        payload = build_knowledge_graph(
            ticker_events={},
            global_risk_score=0.0,
            macro_events=[tariff_event],
        )

        hyundai = payload.contagion["005380.KS"]
        hynix = payload.contagion["000660.KS"]
        naver = payload.contagion["035420.KS"]

        self.assertLess(payload.hub_shocks["HUB_US_TARIFF"], -0.7)
        self.assertLess(hyundai.propagated_shock, naver.propagated_shock)
        self.assertLess(hynix.propagated_shock, naver.propagated_shock)
        self.assertLess(hyundai.net_contagion, -0.3)
        self.assertLess(hynix.net_contagion, -0.25)
        self.assertTrue(any("Tariffs" in d for d in hyundai.top_drivers))

    def test_dict_macro_events_and_global_risk_and_serialization(self) -> None:
        payload = build_knowledge_graph(
            ticker_events={"0700.HK": 0.4},
            global_risk_score=40.0,
            macro_events=[
                {
                    "category": "BOARD_INSIDER_CEO",
                    "impact_score": -0.7,
                    "severity": 4,
                    "direction": "BEARISH",
                },
                {
                    "category": "PRODUCT_LAUNCH",
                    "impact_score": 0.6,
                    "severity": 4,
                    "direction": "BULLISH",
                },
            ],
        )
        self.assertLess(payload.hub_shocks["HUB_PROSUS"], 0.0)
        self.assertGreater(payload.hub_shocks["HUB_AI_NVDA"], 0.0)
        self.assertGreater(payload.contagion["000660.KS"].net_contagion, 0.15)
        # Ensure JSON round-trip works cleanly for dashboard embedding
        dumped = payload.model_dump()
        self.assertEqual(dumped["viewbox_width"], 960)
        self.assertEqual(dumped["viewbox_height"], 440)


if __name__ == "__main__":
    unittest.main()

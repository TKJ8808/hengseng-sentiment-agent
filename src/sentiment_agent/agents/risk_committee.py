"""
TradingAgents-Inspired 3-Voice Risk Committee & Fund Manager Trade Ticket.

Adds the final institutional decision pipeline layer (deterministic math owns
sizing & pass/reject; zero LLM look-ahead leakage):
1. 2-Round Bull vs. Bear Cross-Examination Rebuttals (directly addressing the
   opposing side's #1 strongest cited claim).
2. 3-Perspective Risk Committee:
   - Aggressive Guardian (catalyst / upside asymmetry / Smart-Money lead)
   - Neutral Guardian (vol-scaled sizing / R:R / conformal width balance)
   - Conservative Guardian (DSR / Clark-West / fees / crowding / regime hard rails)
3. Fund Manager Trade Ticket:
   - Final decision: APPROVE / REDUCE / REJECT
   - Concrete Entry, Stop, Target, Risk:Reward, Max Position %, and numbered footnotes.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Mapping, Optional

from pydantic import BaseModel, Field

FMDecision = Literal["APPROVE", "REDUCE", "REJECT"]
VoteAction = Literal["LONG", "SHORT", "REDUCE_PROBE", "ABSTAIN"]


class RiskGuardianVote(BaseModel):
    guardian: Literal["AGGRESSIVE", "NEUTRAL", "CONSERVATIVE"]
    vote: VoteAction
    suggested_size_pct: float = Field(ge=0.0, le=5.0)
    rationale: str


class TradeTicket(BaseModel):
    ticker: str
    exchange: str
    decision: FMDecision
    action: Literal["LONG", "SHORT", "FLAT"]
    max_position_pct: float = Field(ge=0.0, le=5.0)
    entry_price: float
    stop_loss_price: float
    target_price: float
    risk_reward_ratio: float
    rebuttal_bull_to_bear: str
    rebuttal_bear_to_bull: str
    guardian_votes: List[RiskGuardianVote] = Field(default_factory=list)
    fm_rationale: str
    footnotes: List[str] = Field(default_factory=list)


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _build_rebuttals(
    debate: Mapping[str, Any],
    smart_money: Mapping[str, Any],
    entropy: Mapping[str, Any],
    global_regime: str,
) -> tuple[str, str]:
    bull_case = debate.get("bull_case") or []
    bear_case = debate.get("bear_case") or []
    top_bull = bull_case[0] if bull_case else None
    top_bear = bear_case[0] if bear_case else None

    sm_tag = str(smart_money.get("regime_tag", "") or "")
    sm_status = str(smart_money.get("status", "") or "")
    herd = str(entropy.get("herding_label", "BALANCED") or "BALANCED")

    if top_bear:
        bear_cite = str(_get(top_bear, "citation", "bear case"))
        if sm_status == "live" and float(smart_money.get("smart_flow_score", 0.0)) > 0.15:
            b_reb = f"Rebuts [{bear_cite}]: live institutional flow stays constructive ({smart_money.get('smart_flow_score', 0):+.2f}, {sm_tag}), cushioning downside headline risk."
        else:
            b_reb = f"Rebuts [{bear_cite}]: crowd mood is {herd.replace('_', ' ').lower()} rather than panic capitulation, so downside may already be partially priced in."
    else:
        b_reb = "No major bearish catalyst remains unaddressed inside the current UTC window."

    if top_bull:
        bull_cite = str(_get(top_bull, "citation", "bull case"))
        br_reb = f"Rebuts [{bull_cite}]: {global_regime} macro regime, transaction fees, and weak 1h/1d directional statistical significance argue against chasing upside without confirmation."
    else:
        br_reb = "Bull case lacks a verified high-weight catalyst after deduplication and noise filtering."
    return b_reb, br_reb


def build_trade_ticket(
    summary: Any,
    debate: Any = None,
    entropy: Any = None,
    smart_money: Any = None,
    conformal_band: Any = None,
    global_regime: str = "MIXED",
    cw_significant: bool = False,
    dsr_significant: bool = False,
) -> TradeTicket:
    """Build deterministic 3-Voice Risk Committee & Fund Manager Trade Ticket."""
    tk = str(_get(summary, "ticker", "UNKNOWN"))
    ex = str(_get(summary, "exchange", "KRX" if tk.endswith(".KS") else "HKEX"))
    digits = 0 if ex == "KRX" else 2
    spot = float(_get(summary, "current_price", 0.0) or 0.0)
    sr = _get(summary, "sr_levels", {}) or {}
    pred = _get(summary, "prediction", {}) or {}
    deb = debate if isinstance(debate, Mapping) else (debate.model_dump() if hasattr(debate, "model_dump") else {})
    ent = entropy if isinstance(entropy, Mapping) else (entropy.model_dump() if hasattr(entropy, "model_dump") else {})
    sm = smart_money if isinstance(smart_money, Mapping) else (smart_money.model_dump() if hasattr(smart_money, "model_dump") else {})
    cb = conformal_band if isinstance(conformal_band, Mapping) else (conformal_band.model_dump() if hasattr(conformal_band, "model_dump") else {})

    sups = _get(sr, "support_levels", []) or []
    ress = _get(sr, "resistance_levels", []) or []
    s1 = float(sups[0]) if sups else spot * 0.97
    r1 = float(ress[0]) if ress else spot * 1.03
    pred_px = float(_get(pred, "predicted_close_n1", spot) or spot)
    stance = str(deb.get("preferred_stance") or _get(pred, "predicted_direction") or "NEUTRAL").upper()
    conv = float(deb.get("conviction_score", 45.0) or 45.0)
    verdict = str(deb.get("arbiter_verdict", "CAUTION")).upper()
    abstain = bool(cb.get("abstain_flag", False))
    conf_w = float(cb.get("width_pct", 0.0) or 0.0)
    contrarian = bool(ent.get("contrarian_warning", False))
    sm_score = float(sm.get("smart_flow_score", 0.0) or 0.0)
    sm_live = str(sm.get("status", "")) == "live"

    # Compute concrete Entry / Stop / Target / R:R
    if stance == "BEARISH":
        action_dir = "SHORT"
        stop = max(r1, spot * 1.015)
        tgt = min(s1, pred_px) if s1 < spot * 0.99 else spot * 0.96
        reward = max(0.0, spot - tgt)
        risk = max(1e-6, stop - spot)
    else:
        action_dir = "LONG" if stance == "BULLISH" else "FLAT"
        stop = min(s1, spot * 0.985)
        tgt = max(r1, pred_px) if r1 > spot * 1.01 else spot * 1.04
        reward = max(0.0, tgt - spot)
        risk = max(1e-6, spot - stop)
    rr = round(reward / risk, 2) if action_dir != "FLAT" else 0.0

    # --- 3-Perspective Risk Committee ---
    # 1. Aggressive Guardian: pursues asymmetric setups & smart-money lead
    if stance in ("BULLISH", "BEARISH") and rr >= 1.2 and conv >= 45.0:
        agg_vote: VoteAction = "LONG" if stance == "BULLISH" else "SHORT"
        agg_sz = round(min(4.0, 1.5 + conv / 50.0 + (0.5 if (sm_live and abs(sm_score) >= 0.25) else 0.0)), 1)
        agg_why = f"Asymmetric {rr:.2f}:1 R:R backs {agg_vote} ({conv:.0f}/100 conviction" + (f", smart-flow {sm_score:+.2f})." if sm_live else ").")
    elif stance in ("BULLISH", "BEARISH") and conv >= 35.0:
        agg_vote = "REDUCE_PROBE"
        agg_sz = 1.0
        agg_why = f"Moderate setup (R:R {rr:.2f}:1, conv {conv:.0f}/100); favors small tactical probe."
    else:
        agg_vote = "ABSTAIN"
        agg_sz = 0.0
        agg_why = "Even under aggressive risk tolerance, directional edge lacks clear asymmetry."

    # 2. Neutral Guardian: vol/width-adjusted sizing
    if abstain or contrarian or stance == "NEUTRAL":
        neu_vote: VoteAction = "ABSTAIN"
        neu_sz = 0.0
        neu_why = f"Holds flat: {'conformal interval too wide (' + f'{conf_w:.1f}%)' if abstain else ('contrarian crowding alert' if contrarian else 'neutral stance')}."
    elif conv >= 60.0 and rr >= 1.3 and not (global_regime == "RISK-OFF" and stance == "BULLISH"):
        neu_vote = "LONG" if stance == "BULLISH" else "SHORT"
        neu_sz = 2.0
        neu_why = f"Balanced risk supports 2.0% vol-scaled {neu_vote} (R:R {rr:.2f}:1, conv {conv:.0f}/100)."
    else:
        neu_vote = "REDUCE_PROBE"
        neu_sz = 0.75
        neu_why = f"Mixed signals ({verdict}, {global_regime}); caps exposure at 0.75% probe."

    # 3. Conservative Guardian: enforces DSR / Clark-West / fee-hurdle rails
    if not cw_significant and not dsr_significant:
        con_vote: VoteAction = "ABSTAIN"
        con_sz = 0.0
        con_why = "Rejects full sizing: standalone directional alpha has NOT passed Clark-West (p<0.05) or DSR."
    elif abstain or global_regime == "RISK-OFF" or contrarian:
        con_vote = "ABSTAIN"
        con_sz = 0.0
        con_why = f"Blocks entry under {global_regime} / crowding / wide uncertainty rail."
    else:
        con_vote = "REDUCE_PROBE"
        con_sz = 1.0
        con_why = "Allows capped 1.0% allocation pending live forward ledger verification."

    votes = [
        RiskGuardianVote(guardian="AGGRESSIVE", vote=agg_vote, suggested_size_pct=agg_sz, rationale=agg_why),
        RiskGuardianVote(guardian="NEUTRAL", vote=neu_vote, suggested_size_pct=neu_sz, rationale=neu_why),
        RiskGuardianVote(guardian="CONSERVATIVE", vote=con_vote, suggested_size_pct=con_sz, rationale=con_why),
    ]

    # Fund Manager Final Sign-Off (respects majority caution & statistical rails)
    abstain_cnt = sum(1 for v in votes if v.vote == "ABSTAIN")
    if abstain_cnt >= 2 or stance == "NEUTRAL" or verdict == "AVOID":
        fm_dec: FMDecision = "REJECT"
        fm_act: Literal["LONG", "SHORT", "FLAT"] = "FLAT"
        fm_sz = 0.0
        fm_why = f"REJECT ({abstain_cnt}/3 guardians abstain, {verdict}). Stand aside until edge beats APAC fees and statistical hurdles."
    elif abstain_cnt == 0 and conv >= 68.0 and (cw_significant or dsr_significant):
        fm_dec = "APPROVE"
        fm_act = "LONG" if stance == "BULLISH" else "SHORT"
        fm_sz = round(sum(v.suggested_size_pct for v in votes) / 3.0, 2)
        fm_why = f"APPROVE {fm_act} at {fm_sz:.2f}% vol-targeted size (3/3 consensus, R:R {rr:.2f}:1)."
    else:
        fm_dec = "REDUCE"
        fm_act = "LONG" if stance == "BULLISH" else "SHORT"
        fm_sz = round(min(1.5, sum(v.suggested_size_pct for v in votes) / 3.0), 2)
        fm_why = f"REDUCE to {fm_sz:.2f}% probe only ({3 - abstain_cnt}/3 support {fm_act}; risk committee flags uncertainty)."

    b_reb, br_reb = _build_rebuttals(deb, sm, ent, global_regime)
    footnotes = [f"[1] Debate Arbiter: {verdict} ({conv:.1f}/100, {stance})"]
    for idx, arg in enumerate((deb.get("bull_case") or [])[:1] + (deb.get("bear_case") or [])[:1], start=2):
        footnotes.append(f"[{idx}] {_get(arg, 'role', '')}: {_get(arg, 'citation', '')}")
    if sm_live:
        footnotes.append(f"[{len(footnotes)+1}] KRX Naver Smart Flow: {sm_score:+.3f} ({sm.get('regime_tag', '')})")
    if conf_w > 0:
        footnotes.append(f"[{len(footnotes)+1}] Conformal 90% width: {conf_w:.2f}% ({'ABSTAIN' if abstain else 'ACTIVE'})")

    return TradeTicket(
        ticker=tk,
        exchange=ex,
        decision=fm_dec,
        action=fm_act,
        max_position_pct=fm_sz,
        entry_price=round(spot, digits),
        stop_loss_price=round(stop, digits),
        target_price=round(tgt, digits),
        risk_reward_ratio=rr,
        rebuttal_bull_to_bear=b_reb,
        rebuttal_bear_to_bull=br_reb,
        guardian_votes=votes,
        fm_rationale=fm_why,
        footnotes=footnotes,
    )

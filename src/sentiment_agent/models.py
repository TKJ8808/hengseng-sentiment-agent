"""Core Pydantic data models for ingestion, extraction, modeling, and reporting."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


DirectionLabel = Literal["BULLISH", "BEARISH", "NEUTRAL"]
PositionLabel = Literal["LONG", "SHORT", "HOLD", "FLAT", "UNKNOWN"]


class SocialPost(BaseModel):
    post_id: str
    exchange: str
    ticker: str
    source: str  # lihkg, aastocks, naver_finance, daum_finance, telegram
    actor_id: str
    timestamp_utc: datetime
    text: str
    author: str = "anonymous"
    author_followers: int = 0
    likes: int = 0
    reposts: int = 0
    views: int = 0
    replies: int = 0
    url: str = ""
    language: str = "unknown"
    is_synthetic: bool = False
    # Enriched during cleaning
    is_duplicate: bool = False
    spam_score: float = 0.0
    engagement_weight: float = 1.0


class NewsItem(BaseModel):
    news_id: str
    exchange: str
    ticker: str
    provider: str  # exa, tavily, synthetic_exa
    timestamp_utc: datetime
    title: str
    snippet: str
    url: str = ""
    source_domain: str = ""
    relevance_score: float = 0.5
    is_synthetic: bool = False


class PriceBar(BaseModel):
    ticker: str
    exchange: str
    timestamp_utc: datetime  # Bar close time in UTC (strict reference for leakage prevention)
    open: float
    high: float
    low: float
    close: float
    volume: float
    interval: str = "1h"


class PostExtraction(BaseModel):
    item_id: str
    item_type: Literal["social", "news"]
    source: str
    timestamp_utc: datetime
    sentiment_score: float = Field(ge=-1.0, le=1.0)
    direction: DirectionLabel
    position: PositionLabel = "UNKNOWN"
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    mentioned_prices: List[float] = Field(default_factory=list)
    catalysts: List[str] = Field(default_factory=list)
    extractor: str = "lexicon-multilingual-v1"


class SupportResistance(BaseModel):
    support_levels: List[float] = Field(default_factory=list)
    resistance_levels: List[float] = Field(default_factory=list)
    pivot: float = 0.0
    r1: float = 0.0
    s1: float = 0.0
    r2: float = 0.0
    s2: float = 0.0
    crowd_target_low: Optional[float] = None
    crowd_target_high: Optional[float] = None
    crowd_target_median: Optional[float] = None
    atr_14: float = 0.0
    rsi_14: float = 50.0


class BootstrapTestResult(BaseModel):
    n_bootstrap: int = 1000
    block_size: int = 6
    obs_dir_acc_pct: float = 50.0
    dir_acc_ci95_low: float = 50.0
    dir_acc_ci95_high: float = 50.0
    p_value_dir_acc: float = 1.0
    mean_bar_ret_ci95_low_pct: float = 0.0
    mean_bar_ret_ci95_high_pct: float = 0.0
    p_value_return: float = 1.0
    verdict: str = "NOT SIGNIFICANT"


class BacktestSummary(BaseModel):
    model_name: str = "Tech + Sentiment (Ensemble)"
    signal_threshold_bps: float = 5.0
    hkex_fee_bps: float = 18.0
    krx_fee_bps: float = 22.0
    n_bars: int = 0
    trade_count: int = 0
    win_rate_pct: float = 0.0
    gross_return_pct: float = 0.0
    net_return_pct: float = 0.0
    buy_hold_return_pct: float = 0.0
    total_fees_pct: float = 0.0
    sharpe_gross: float = 0.0
    sharpe_net: float = 0.0
    max_drawdown_pct: float = 0.0
    equity_curve: List[Dict[str, float | str]] = Field(default_factory=list)
    fee_sensitivity: List[Dict[str, float | int]] = Field(default_factory=list)
    bootstrap: Optional[BootstrapTestResult] = None


class CrossAssetQuote(BaseModel):
    symbol: str
    name: str
    group: str  # safe_haven, rates_fx, equity_index, commodity
    last_price: float
    change_1d_pct: float
    change_10d_pct: float
    risk_signal: Literal["RISK-ON", "RISK-OFF", "NEUTRAL"]
    equity_impact: float  # -1..+1 contribution to HK/KR equities
    sparkline: List[float] = Field(default_factory=list)
    note: str = ""


class EventSignal(BaseModel):
    event_id: str
    category: str  # BOARD_INSIDER_CEO, PRODUCT_LAUNCH, LAYOFFS_RESTRUCTURE, WAR_GEOPOLITICS, TARIFF_SANCTIONS, CENTRAL_BANK_MACRO, REGULATORY_LEGAL, EARNINGS_GUIDANCE, BUYBACK_DIVIDEND
    ticker: str  # "MACRO" for global events or specific ticker
    source: str
    timestamp_utc: datetime
    title: str
    direction: DirectionLabel
    impact_score: float = Field(ge=-1.0, le=1.0)
    severity: int = Field(ge=1, le=5)
    url: str = ""


class TickerMacroRisk(BaseModel):
    ticker: str
    asset_name: str
    exchange: str
    geo_exposure: Dict[str, float] = Field(default_factory=dict)
    event_shock_score: float = 0.0
    event_count: int = 0
    macro_fit_score: float = 0.0  # -100..+100 directional context
    key_risk_tag: str = "Balanced"


class MacroContext(BaseModel):
    global_risk_score: float = 0.0  # -100 (extreme risk-off) .. +100 (extreme risk-on)
    regime: Literal["RISK-ON", "MIXED", "RISK-OFF"] = "MIXED"
    regime_summary: str = ""
    cross_assets: List[CrossAssetQuote] = Field(default_factory=list)
    events: List[EventSignal] = Field(default_factory=list)
    ticker_macro_risk: List[TickerMacroRisk] = Field(default_factory=list)
    is_live: bool = False


class ModelMetrics(BaseModel):
    model_name: str
    n_oos_samples: int
    mae: float
    rmse: float
    mape_pct: float
    directional_accuracy_pct: float
    spearman_ic: float
    mean_abs_return_pct: float = 0.0
    strategy_hit_return_pct: float = 0.0


class TickerPrediction(BaseModel):
    ticker: str
    exchange: str
    current_price: float
    predicted_close_n1: float
    predicted_return_pct: float
    lower_90_pct_price: float
    upper_90_pct_price: float
    predicted_direction: DirectionLabel
    prediction_horizon_label: str = "Next Trading Day (n+1)"
    model_used: str
    confidence_note: str
    top_feature_drivers: List[str] = Field(default_factory=list)


class SMCZone(BaseModel):
    zone_type: Literal["OB", "FVG"]
    direction: Literal["BULLISH", "BEARISH"]
    low: float
    high: float
    timestamp_utc: datetime
    mitigated: bool = False
    fill_pct: float = 0.0
    strength: float = 0.0


class StructureEvent(BaseModel):
    event_type: Literal["BOS", "CHoCH"]
    direction: Literal["BULLISH", "BEARISH"]
    price: float
    timestamp_utc: datetime
    vol_confirmed: bool = False
    volume_ratio: float = 1.0


class SMCAnalysis(BaseModel):
    structure_bias: Literal["BULLISH", "BEARISH", "RANGING"] = "RANGING"
    range_low: float = 0.0
    range_high: float = 0.0
    equilibrium: float = 0.0
    price_zone: Literal["PREMIUM", "EQUILIBRIUM", "DISCOUNT"] = "EQUILIBRIUM"
    range_position_pct: float = 50.0
    order_blocks: List[SMCZone] = Field(default_factory=list)
    fair_value_gaps: List[SMCZone] = Field(default_factory=list)
    structure_events: List[StructureEvent] = Field(default_factory=list)
    eqh_liquidity: List[float] = Field(default_factory=list)
    eql_liquidity: List[float] = Field(default_factory=list)
    nearest_bull_ob: Optional[SMCZone] = None
    nearest_bear_ob: Optional[SMCZone] = None


class TickerSummary(BaseModel):
    ticker: str
    local_code: str
    asset_name: str
    local_name: str
    exchange: str
    currency: str
    sector: str
    current_price: float
    change_10d_pct: float
    social_mentions: int
    unique_posts: int
    spam_filtered_count: int
    news_count: int
    source_breakdown: Dict[str, int]
    weighted_sentiment: float  # -1..+1 engagement-weighted social sentiment
    raw_sentiment: float
    news_sentiment: float
    combined_sentiment: float
    sentiment_velocity: float  # Recent 48h vs prior window
    retail_news_divergence: float  # Retail minus news sentiment (contrarian signal)
    buzz_zscore: float
    direction: DirectionLabel
    dominant_position: PositionLabel
    position_breakdown: Dict[str, int]
    bull_bear_ratio: float
    euphoria_panic_index: float  # 0 (extreme panic) .. 100 (extreme euphoria)
    sr_levels: SupportResistance
    smc: Optional[SMCAnalysis] = None
    prediction: TickerPrediction
    sample_bullish_post: str = ""
    sample_bearish_post: str = ""
    sample_news_headline: str = ""
    top_catalysts: List[str] = Field(default_factory=list)
    data_mode: str = "demo"

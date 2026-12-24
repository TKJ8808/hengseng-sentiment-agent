"""Typed configuration and environment settings loader."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Tuple

import yaml
from pydantic import BaseModel, Field


def load_dotenv_file(env_path: Path | str | None = None) -> None:
    """Minimal .env loader (avoids hard dependency on python-dotenv)."""
    path = Path(env_path) if env_path is not None else Path(".env")
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


class ActorConfig(BaseModel):
    actor_id: str
    description: str
    max_items_per_ticker: int = 60
    max_items_per_channel: int = 80


class AssetConfig(BaseModel):
    ticker: str
    local_code: str
    name: str
    local_name: str
    sector: str
    cashtags: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    base_price_hint: float = 100.0
    # Approximate public annual-report revenue exposure (%) for country/tariff risk context
    geo_exposure: Dict[str, float] = Field(default_factory=dict)


class ExchangeConfig(BaseModel):
    display_name: str
    timezone: str
    currency: str
    sessions: List[Tuple[str, str]]
    primary_sources: List[str]
    optional_sources: List[str] = Field(default_factory=list)
    telegram_channels: List[str] = Field(default_factory=list)
    assets: List[AssetConfig]


class ProjectMeta(BaseModel):
    name: str
    lookback_days: int = 10
    bar_interval: str = "1h"
    daily_forecast_horizon: int = 1
    min_sources_per_exchange: int = 2
    random_seed: int = 42


class UniverseConfig(BaseModel):
    project: ProjectMeta
    actors: Dict[str, ActorConfig]
    exchanges: Dict[str, ExchangeConfig]

    def all_assets(self) -> List[Tuple[str, ExchangeConfig, AssetConfig]]:
        out: List[Tuple[str, ExchangeConfig, AssetConfig]] = []
        for ex_code, ex_cfg in self.exchanges.items():
            for asset in ex_cfg.assets:
                out.append((ex_code, ex_cfg, asset))
        return out


class RuntimeSettings(BaseModel):
    apify_token: str = ""
    exa_api_key: str = ""
    tavily_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    lookback_days: int = 10
    bar_interval: str = "1h"
    cache_dir: Path = Path("data/cache")
    output_dir: Path = Path("reports")

    @classmethod
    def from_env(cls, env_path: Path | None = None) -> "RuntimeSettings":
        load_dotenv_file(env_path)
        return cls(
            apify_token=os.getenv("APIFY_TOKEN", "").strip(),
            exa_api_key=os.getenv("EXA_API_KEY", "").strip(),
            tavily_api_key=os.getenv("TAVILY_API_KEY", "").strip(),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
            openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip(),
            lookback_days=int(os.getenv("LOOKBACK_DAYS", "10")),
            bar_interval=os.getenv("BAR_INTERVAL", "1h").strip(),
            cache_dir=Path(os.getenv("CACHE_DIR", "data/cache")),
            output_dir=Path(os.getenv("OUTPUT_DIR", "reports")),
        )

    @property
    def has_live_scraping(self) -> bool:
        return bool(self.apify_token and not self.apify_token.startswith("your_"))

    @property
    def has_exa(self) -> bool:
        return bool(self.exa_api_key and not self.exa_api_key.startswith("your_"))

    @property
    def has_tavily(self) -> bool:
        return bool(self.tavily_api_key and not self.tavily_api_key.startswith("your_"))

    @property
    def has_llm(self) -> bool:
        return bool(self.gemini_api_key or self.openai_api_key)


def load_universe(config_path: Path | str = "config/universe.yaml") -> UniverseConfig:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Universe config not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    cfg = UniverseConfig.model_validate(data)
    for ex_code, ex_cfg in cfg.exchanges.items():
        if len(set(ex_cfg.primary_sources)) < cfg.project.min_sources_per_exchange:
            raise ValueError(
                f"Exchange {ex_code} has {len(set(ex_cfg.primary_sources))} primary sources; "
                f"minimum required is {cfg.project.min_sources_per_exchange}."
            )
    return cfg

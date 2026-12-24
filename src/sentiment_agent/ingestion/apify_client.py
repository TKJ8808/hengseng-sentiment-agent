"""Apify Actor runner with disk caching, REST fallback, and actor-ID manifest tracking."""

from __future__ import annotations

import hashlib
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class ApifyRunner:
    """Runs Apify Actors using `apify-client` if installed, else direct REST v2 API."""

    def __init__(self, token: str, cache_dir: Path = Path("data/cache"), timeout_sec: int = 180):
        self.token = token
        self.cache_dir = cache_dir / "apify"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.timeout_sec = timeout_sec
        self.actor_runs: List[Dict[str, Any]] = []
        self._sdk_client = None
        try:
            from apify_client import ApifyClient  # type: ignore

            self._sdk_client = ApifyClient(token)
        except Exception:
            self._sdk_client = None

    @staticmethod
    def _api_actor_id(actor_id: str) -> str:
        # Apify REST API expects "~" instead of "/" in actor slugs
        return actor_id.replace("/", "~")

    def _cache_path(self, actor_id: str, run_input: Dict[str, Any]) -> Path:
        digest = hashlib.sha256(
            json.dumps({"actor": actor_id, "input": run_input}, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()[:16]
        safe_actor = actor_id.replace("/", "_").replace("~", "_")
        return self.cache_dir / f"{safe_actor}_{digest}.json"

    def run_actor(
        self,
        actor_id: str,
        run_input: Dict[str, Any],
        source_label: str,
        ticker: str,
        use_cache: bool = True,
    ) -> List[Dict[str, Any]]:
        cache_file = self._cache_path(actor_id, run_input)
        if use_cache and cache_file.exists():
            logger.info("Loaded cached Apify dataset for %s (%s)", ticker, source_label)
            items = json.loads(cache_file.read_text(encoding="utf-8"))
            self.actor_runs.append(
                {
                    "actor_id": actor_id,
                    "source": source_label,
                    "ticker": ticker,
                    "items_fetched": len(items),
                    "cached": True,
                }
            )
            return items

        items: List[Dict[str, Any]] = []
        if self._sdk_client is not None:
            run = self._sdk_client.actor(actor_id).call(run_input=run_input)
            dataset_id = run.get("defaultDatasetId") if isinstance(run, dict) else None
            if dataset_id:
                items = list(self._sdk_client.dataset(dataset_id).iterate_items())
        else:
            api_slug = self._api_actor_id(actor_id)
            url = (
                f"https://api.apify.com/v2/acts/{urllib.parse.quote(api_slug, safe='~')}"
                f"/run-sync-get-dataset-items?token={urllib.parse.quote(self.token)}&format=json"
            )
            payload = json.dumps(run_input).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=payload,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                    items = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="ignore")[:500]
                raise RuntimeError(f"Apify actor {actor_id} failed ({exc.code}): {body}") from exc

        cache_file.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
        self.actor_runs.append(
            {
                "actor_id": actor_id,
                "source": source_label,
                "ticker": ticker,
                "items_fetched": len(items),
                "cached": False,
            }
        )
        return items

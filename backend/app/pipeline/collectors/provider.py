"""Fábrica de colectores de Riot: uno por región, con su propio límite de peticiones (RNF-02)."""

import threading

import httpx

from app.core.config import Settings
from app.pipeline.collectors.base import MissingCredentialsError
from app.pipeline.collectors.riot_collector import RiotCollector
from app.pipeline.rate_limiter import RoutingRateLimiters


class RiotCollectorProvider:
    def __init__(self, settings: Settings, client: httpx.Client | None = None):
        self._settings = settings
        self._client = client or httpx.Client(timeout=10.0)
        self._limiters = RoutingRateLimiters(settings.riot_rate_limits)
        self._collectors: dict[str, RiotCollector] = {}
        self._lock = threading.Lock()

    def for_routing(self, routing: str) -> RiotCollector:
        key = self._settings.riot_api_key
        if key is None:
            raise MissingCredentialsError("Falta configurar SAAPRE_RIOT_API_KEY.")
        with self._lock:
            if routing not in self._collectors:
                self._collectors[routing] = RiotCollector(
                    key.get_secret_value(),
                    routing=routing,
                    limiter=self._limiters.for_route(routing),
                    client=self._client,
                    max_retries=self._settings.http_max_retries,
                )
            return self._collectors[routing]

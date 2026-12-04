"""DataCollector: clase abstracta con control de límite y reintentos (RNF-02)."""

import logging
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any, Protocol

import httpx

from app.pipeline.rate_limiter import TokenBucket

logger = logging.getLogger("saapre.collectors")

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_RETRY_AFTER_SECONDS = 130.0  # un poco más que la ventana larga de Riot (120 s)


class Limiter(Protocol):
    def acquire(self) -> None: ...


class MissingCredentialsError(RuntimeError):
    """No se configuró la clave de la API externa."""


class ExternalAPIError(Exception):
    """Fallo de la API externa. Nunca incluye la clave en el mensaje."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class PlayerNotFoundError(ExternalAPIError):
    """La API externa no conoce al jugador o la partida (404)."""


class InvalidCredentialsError(ExternalAPIError):
    """Clave rechazada (401/403). Con claves de desarrollo suele ser que venció (24 h)."""


class RateLimitedError(ExternalAPIError):
    """Se agotaron los reintentos por límite de tasa (429)."""


class DataCollector(ABC):
    def __init__(
        self,
        api_key: str | None,
        requests_per_second: float | None = None,
        max_retries: int = 3,
        limiter: Limiter | None = None,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._api_key = api_key  # nunca se registra en logs
        if limiter is None:
            if requests_per_second is None:
                raise ValueError("Indica `limiter` o `requests_per_second`.")
            limiter = TokenBucket(requests_per_second)
        self._limiter = limiter
        self._max_retries = max_retries
        self._client = client or httpx.Client(timeout=10.0)
        self._sleep = sleep

    @property
    @abstractmethod
    def base_url(self) -> str: ...

    @property
    @abstractmethod
    def auth_header(self) -> str: ...

    @abstractmethod
    def fetch_matches(self, external_player_id: str, limit: int = 20) -> list[dict[str, Any]]:
        """Devuelve las partidas del jugador con su versión de parche (RF-01 / RF-02)."""

    @staticmethod
    def _retry_wait(response: httpx.Response | None, attempt: int) -> float:
        if response is not None:
            try:
                return min(float(response.headers["Retry-After"]), MAX_RETRY_AFTER_SECONDS)
            except (KeyError, ValueError):
                pass
        return float(2**attempt)

    def _get_json(self, path: str, params: dict[str, Any] | None = None, base_url: str | None = None) -> Any:
        if not self._api_key:
            raise MissingCredentialsError("Falta la clave de la API externa (variables SAAPRE_*_API_KEY).")
        url = f"{base_url or self.base_url}{path}"
        headers = {self.auth_header: self._api_key}
        last_status: int | None = None
        for attempt in range(self._max_retries + 1):
            self._limiter.acquire()
            response: httpx.Response | None = None
            try:
                response = self._client.get(url, params=params, headers=headers)
            except httpx.TransportError as exc:
                logger.warning("Error de red con la API externa (%s); reintento %s", type(exc).__name__, attempt + 1)
            if response is not None:
                last_status = response.status_code
                if response.status_code == 404:
                    raise PlayerNotFoundError("La API externa no encontró el recurso solicitado.", 404)
                if response.status_code in (401, 403):
                    raise InvalidCredentialsError(
                        "La API externa rechazó la clave (¿venció o no tiene permiso?).", response.status_code
                    )
                if response.status_code not in RETRYABLE_STATUS:
                    if response.status_code >= 400:
                        raise ExternalAPIError(
                            f"La API externa respondió {response.status_code}.", response.status_code
                        )
                    return response.json()
            if attempt == self._max_retries:
                break
            wait = self._retry_wait(response, attempt)
            logger.warning("API externa: estado %s; reintento %s en %.1f s", last_status, attempt + 1, wait)
            self._sleep(wait)
        if last_status == 429:
            raise RateLimitedError("La API externa sigue limitando las peticiones; intenta más tarde.", 429)
        raise ExternalAPIError("La API externa no respondió tras los reintentos permitidos.", last_status)

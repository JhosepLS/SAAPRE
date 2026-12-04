"""Control de la tasa de peticiones hacia las APIs externas (RNF-02)."""

import threading
import time
from collections import deque
from collections.abc import Callable, Sequence


class TokenBucket:
    """Cubeta de fichas: permite ráfagas de hasta `capacity` y luego `rate` por segundo."""

    def __init__(
        self,
        rate_per_second: float,
        capacity: int | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if rate_per_second <= 0:
            raise ValueError("rate_per_second debe ser positivo")
        self.rate = rate_per_second
        self.capacity = capacity or max(1, int(rate_per_second))
        self._clock = clock
        self._sleep = sleep
        self._tokens = float(self.capacity)
        self._last = clock()

    def _refill(self) -> None:
        now = self._clock()
        self._tokens = min(self.capacity, self._tokens + (now - self._last) * self.rate)
        self._last = now

    def acquire(self) -> None:
        """Espera hasta disponer de una ficha."""
        self._refill()
        if self._tokens < 1:
            self._sleep((1 - self._tokens) / self.rate)
            self._refill()
        self._tokens -= 1


class MultiWindowRateLimiter:
    """Ventanas deslizantes simultáneas, por ejemplo 20 peticiones por segundo y 100 por 2 minutos.

    Es el esquema de la clave de desarrollo de Riot: se debe respetar cada ventana a la vez.
    `acquire()` bloquea hasta que ninguna ventana se exceda. Es seguro entre hilos y no duerme
    con el cerrojo tomado, de modo que otros hilos pueden seguir consultando su turno.
    """

    def __init__(
        self,
        limits: Sequence[tuple[int, float]],
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if not limits or any(count < 1 or window <= 0 for count, window in limits):
            raise ValueError("Cada límite requiere al menos 1 petición y una ventana positiva.")
        self.limits = tuple(limits)
        self._clock = clock
        self._sleep = sleep
        self._events: list[deque[float]] = [deque() for _ in self.limits]
        self._lock = threading.Lock()

    def _wait_needed(self, now: float) -> float:
        wait = 0.0
        for (count, window), events in zip(self.limits, self._events, strict=True):
            while events and now - events[0] >= window:
                events.popleft()
            if len(events) >= count:
                wait = max(wait, window - (now - events[0]))
        return wait

    def acquire(self) -> None:
        while True:
            with self._lock:
                now = self._clock()
                wait = self._wait_needed(now)
                if wait <= 0:
                    for events in self._events:
                        events.append(now)
                    return
            self._sleep(wait)


class RoutingRateLimiters:
    """Un limitador independiente por valor de enrutamiento (americas, europe, asia, sea).

    Riot aplica los límites por región, así que cada una tiene su propio contador.
    """

    def __init__(self, limits: Sequence[tuple[int, float]], **kwargs):
        self._limits = tuple(limits)
        self._kwargs = kwargs
        self._by_route: dict[str, MultiWindowRateLimiter] = {}
        self._lock = threading.Lock()

    def for_route(self, route: str) -> MultiWindowRateLimiter:
        with self._lock:
            if route not in self._by_route:
                self._by_route[route] = MultiWindowRateLimiter(self._limits, **self._kwargs)
            return self._by_route[route]

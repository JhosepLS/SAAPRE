"""RNF-02: límites de Riot (20 peticiones/s y 100 cada 2 minutos, por región)."""

import threading

import pytest

from app.core.config import Settings
from app.pipeline.rate_limiter import MultiWindowRateLimiter, RoutingRateLimiters

pytestmark = pytest.mark.unit


class FakeClock:
    def __init__(self):
        self.t = 0.0
        self.sleeps: list[float] = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def limiter(limits, clock):
    return MultiWindowRateLimiter(limits, clock=clock.now, sleep=clock.sleep)


def test_ventana_corta_20_por_segundo():
    clock = FakeClock()
    rl = limiter([(20, 1.0), (100, 120.0)], clock)
    for _ in range(20):
        rl.acquire()
    assert clock.sleeps == []  # las primeras 20 pasan sin esperar
    rl.acquire()
    assert clock.sleeps == [pytest.approx(1.0)]  # la 21.ª espera a que se libere la ventana de 1 s


def test_ventana_larga_100_en_2_minutos():
    clock = FakeClock()
    rl = limiter([(20, 1.0), (100, 120.0)], clock)
    stamps = []
    for _ in range(101):
        rl.acquire()
        stamps.append(clock.t)
    # La petición 101 no puede ocurrir antes de que pasen 120 s desde la primera.
    assert stamps[100] - stamps[0] >= 120.0 - 1e-9
    # Y en ninguna ventana de 120 s hubo más de 100 peticiones.
    for i in range(len(stamps)):
        assert sum(1 for t in stamps if stamps[i] <= t < stamps[i] + 120.0) <= 100


def test_nunca_mas_de_20_en_un_segundo():
    clock = FakeClock()
    rl = limiter([(20, 1.0), (100, 120.0)], clock)
    stamps = []
    for _ in range(60):
        rl.acquire()
        stamps.append(clock.t)
    for i in range(len(stamps)):
        assert sum(1 for t in stamps if stamps[i] <= t < stamps[i] + 1.0) <= 20


def test_limites_invalidos():
    with pytest.raises(ValueError):
        MultiWindowRateLimiter([])
    with pytest.raises(ValueError):
        MultiWindowRateLimiter([(0, 1.0)])


def test_cada_region_tiene_su_propio_contador():
    clock = FakeClock()
    limiters = RoutingRateLimiters([(2, 1.0)], clock=clock.now, sleep=clock.sleep)
    americas, europe = limiters.for_route("americas"), limiters.for_route("europe")
    assert americas is limiters.for_route("americas") and americas is not europe
    americas.acquire()
    americas.acquire()
    europe.acquire()
    europe.acquire()
    assert clock.sleeps == []  # europa no se ve afectada por el consumo de américa
    americas.acquire()
    assert clock.sleeps  # américa sí debe esperar


def test_seguro_entre_hilos():
    rl = MultiWindowRateLimiter([(50, 60.0)])
    done = []

    def work():
        for _ in range(10):
            rl.acquire()
        done.append(1)

    threads = [threading.Thread(target=work) for _ in range(5)]
    [t.start() for t in threads]
    [t.join(timeout=5) for t in threads]
    assert len(done) == 5  # 50 peticiones exactas caben en la ventana; nadie se bloquea


def test_configuracion_aplica_margen():
    s = Settings(env="test", _env_file=None)
    assert s.riot_rate_limits == [(18, 1.0), (90, 120.0)]
    full = Settings(env="test", riot_rate_margin=1.0, _env_file=None)
    assert full.riot_rate_limits == [(20, 1.0), (100, 120.0)]
    with pytest.raises(ValueError):
        Settings(env="test", riot_rate_margin=0.0, _env_file=None)

"""Persistencia de partidas: idempotencia, parches y orden cronológico."""

from datetime import date

import numpy as np
import pytest

from app.domain.models import Player
from app.persistence.repository import patch_sort_key
from tests.fakes import metric_row, synth_stats

pytestmark = pytest.mark.unit


def make_rows(n, patch="14.19", seed=0):
    stats, _ = synth_stats(np.random.default_rng(seed), n)
    return [metric_row(i, s, patch) for i, s in enumerate(stats)]


@pytest.fixture
def player(repo):
    return repo.add_player(Player(external_id="p1", game="LOL", nickname="Jugador#LAN1", region="americas"))


def test_guarda_partidas_y_metricas(repo, player):
    assert repo.save_matches(player, make_rows(10)) == 10
    rows = repo.metric_rows("LOL", player.player_id)
    assert len(rows) == 10
    assert rows == sorted(rows, key=lambda r: r["played_at"])
    assert rows[0]["patch_tag"] == "14.19" and isinstance(rows[0]["win"], bool)


def test_es_idempotente(repo, player):
    rows = make_rows(6)
    assert repo.save_matches(player, rows) == 6
    assert repo.save_matches(player, rows) == 0
    assert len(repo.metric_rows("LOL")) == 6


def test_dos_jugadores_comparten_la_misma_partida(repo, player):
    other = repo.add_player(Player(external_id="p2", game="LOL", nickname="Otro#LAN2"))
    rows = make_rows(3)
    repo.save_matches(player, rows)
    assert repo.save_matches(other, rows) == 3  # nuevas métricas, la partida ya existía
    assert len(repo.metric_rows("LOL", other.player_id)) == 3
    assert len({r["match_id"] for r in repo.metric_rows("LOL")}) == 3


def test_parche_toma_la_fecha_mas_antigua(repo, player):
    repo.save_matches(player, make_rows(2, "14.20"))
    patch = repo.get_patch_by_tag("LOL", "14.20")
    assert patch.released_at == date(2026, 9, 1)


def test_parches_se_ordenan_numericamente(repo, player):
    for tag in ("14.19", "14.9", "14.20"):
        repo.get_or_create_patch("LOL", tag, date(2026, 9, 1))
    assert [p.version_tag for p in repo.list_patches("LOL")] == ["14.9", "14.19", "14.20"]
    assert patch_sort_key("14.9") < patch_sort_key("14.19")


def test_consultas_por_jugador_y_juego(repo, player):
    repo.save_matches(player, make_rows(4))
    assert repo.metric_rows("CS2") == []
    assert repo.metric_rows("LOL", player_id=9999) == []
    assert repo.get_player_by_id(player.player_id).nickname == "Jugador#LAN1"
    assert repo.get_player_by_id(424242) is None

"""RF-12: recomendaciones por reglas."""

import pytest

from app.services.analysis_service import aggregate
from app.services.recommendation import PatchStats, build_recommendations

pytestmark = pytest.mark.unit


def stats(**over):
    base = dict(
        patch_id=2,
        patch_tag="14.20",
        matches=10,
        kda=3.0,
        winrate=0.55,
        performance_score=0.5,
        damage_per_min=600.0,
        deaths_per_min=0.15,
    )
    base.update(over)
    return PatchStats(**base)


def types(recs):
    return {r.rec_type for r in recs}


def test_pocas_partidas_pide_mas_datos():
    recs = build_recommendations(stats(matches=2))
    assert types(recs) == {"more_data"}


def test_desempeno_estable_mantiene():
    assert types(build_recommendations(stats(), stats(patch_id=1, patch_tag="14.19"))) == {"maintain"}


def test_detecta_muertes_y_kda_bajos():
    recs = build_recommendations(stats(deaths_per_min=0.4, kda=1.5))
    assert {"survival", "kda"} <= types(recs)


def test_detecta_caida_tras_el_parche():
    prev = stats(patch_id=1, patch_tag="14.19", damage_per_min=800.0, performance_score=0.7)
    recs = build_recommendations(stats(damage_per_min=500.0, performance_score=0.4), prev)
    texts = " ".join(r.description for r in recs)
    assert "patch_adaptation" in types(recs) and "14.19" in texts and "14.20" in texts


def test_no_compara_con_parche_con_pocas_partidas():
    prev = stats(patch_id=1, patch_tag="14.19", matches=1, damage_per_min=2000.0)
    assert "patch_adaptation" not in types(build_recommendations(stats(), prev))


def test_winrate_bajo_y_probabilidad_baja():
    recs = build_recommendations(stats(winrate=0.3), None, win_probability=0.3)
    assert {"consistency", "form"} <= types(recs)


def test_son_objetos_de_valor_no_persistidos():
    rec = build_recommendations(stats(kda=1.0))[0]
    assert rec.to_dict()["patch_id"] == 2
    with pytest.raises(AttributeError):
        rec.rec_type = "otro"  # inmutable


def test_agregacion_por_parche():
    rows = [
        dict(kills=10, deaths=2, assists=10, duration_sec=1800, damage_dealt=18000, performance_score=0.6, win=True),
        dict(kills=0, deaths=8, assists=2, duration_sec=1800, damage_dealt=6000, performance_score=0.2, win=False),
    ]
    s = aggregate(1, "14.19", rows)
    assert s.kda == 2.2 and s.winrate == 0.5 and s.performance_score == 0.4
    assert s.damage_per_min == 400.0 and s.deaths_per_min == pytest.approx(10 / 60, abs=1e-4)

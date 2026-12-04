"""Recommendation: objeto de valor; se calcula en cada consulta y no se persiste (RF-12).

Las reglas comparan al jugador consigo mismo (parche vigente vs. parche anterior) y con
umbrales generales. Son una línea base transparente; los umbrales son constantes ajustables.
"""

from dataclasses import asdict, dataclass

MIN_MATCHES = 3  # con menos partidas en el parche no se emiten consejos de desempeño
HIGH_DEATHS_PER_MIN = 0.30  # ≈ 9 muertes en una partida de 30 minutos
LOW_KDA = 2.0
LOW_WINRATE = 0.45
LOW_WIN_PROBABILITY = 0.45
DROP_THRESHOLD = 0.15  # caída relativa que se considera relevante tras un parche


@dataclass(frozen=True)
class Recommendation:
    rec_type: str
    description: str
    patch_id: int

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class PatchStats:
    patch_id: int
    patch_tag: str
    matches: int
    kda: float
    winrate: float
    performance_score: float
    damage_per_min: float
    deaths_per_min: float


def _relative_drop(previous: float, current: float) -> float:
    return 0.0 if previous <= 0 else (previous - current) / previous


def build_recommendations(
    current: PatchStats, previous: PatchStats | None = None, win_probability: float | None = None
) -> list[Recommendation]:
    pid, tag = current.patch_id, current.patch_tag
    if current.matches < MIN_MATCHES:
        return [
            Recommendation(
                "more_data",
                f"Solo hay {current.matches} partida(s) del parche {tag}. Sincroniza o juega más para recibir recomendaciones fiables.",
                pid,
            )
        ]
    out: list[Recommendation] = []
    if current.deaths_per_min > HIGH_DEATHS_PER_MIN:
        out.append(
            Recommendation(
                "survival",
                f"Mueres {current.deaths_per_min:.2f} veces por minuto en el parche {tag}. Prioriza posicionamiento y evita peleas sin ventaja.",
                pid,
            )
        )
    if current.kda < LOW_KDA:
        out.append(
            Recommendation(
                "kda",
                f"Tu KDA es {current.kda:.2f} (< {LOW_KDA:.1f}). Busca participar en peleas ganables y reducir muertes evitables.",
                pid,
            )
        )
    if previous is not None and previous.matches >= MIN_MATCHES:
        drop = _relative_drop(previous.damage_per_min, current.damage_per_min)
        if drop > DROP_THRESHOLD:
            out.append(
                Recommendation(
                    "patch_adaptation",
                    f"Tu daño por minuto bajó {drop:.0%} del parche {previous.patch_tag} al {tag}. Revisa si tu build o runas siguen siendo óptimas.",
                    pid,
                )
            )
        score_drop = _relative_drop(previous.performance_score, current.performance_score)
        if score_drop > DROP_THRESHOLD:
            out.append(
                Recommendation(
                    "patch_adaptation",
                    f"Tu desempeño general cayó {score_drop:.0%} tras el parche {tag}; considera ajustar campeones o estilo de juego.",
                    pid,
                )
            )
    if current.winrate < LOW_WINRATE:
        out.append(
            Recommendation(
                "consistency",
                f"Tu tasa de victorias es {current.winrate:.0%} en el parche {tag}. Enfócate en jugar con campeones que dominas.",
                pid,
            )
        )
    if win_probability is not None and win_probability < LOW_WIN_PROBABILITY:
        out.append(
            Recommendation(
                "form",
                f"Según tus últimas partidas, la probabilidad estimada de ganar la próxima es {win_probability:.0%}. Un descanso breve o repasar tus repeticiones puede ayudar.",
                pid,
            )
        )
    if not out:
        out.append(
            Recommendation("maintain", f"Tu desempeño en el parche {tag} es estable. Mantén tu enfoque actual.", pid)
        )
    return out

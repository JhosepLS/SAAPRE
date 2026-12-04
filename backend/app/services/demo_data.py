"""Marca de los datos SINTÉTICOS de ensayo (scripts/seed_demo.py --synthetic).

Las cuentas sintéticas se reconocen por el prefijo de su nickname y por su identificador externo.
Nunca se mezclan en silencio con datos reales: los scripts se niegan a combinarlos y la API lo informa.
"""

SYNTHETIC_PREFIX = "DEMO-SINTETICO#"
SYNTHETIC_EXTERNAL_PREFIX = "synthetic-"
SYNTHETIC_MATCH_PREFIX = "SYN_"


def is_synthetic_nickname(nickname: str | None) -> bool:
    return bool(nickname) and nickname.startswith(SYNTHETIC_PREFIX)

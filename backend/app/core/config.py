"""Configuración del sistema (RNF-06, RNF-08).

Todos los secretos se leen de variables de entorno con prefijo SAAPRE_ o de un
archivo .env local que nunca se versiona. Los secretos se guardan como
SecretStr para que no aparezcan en logs ni en repr().
"""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", ".env"), env_prefix="SAAPRE_", extra="ignore", case_sensitive=False
    )

    env: Literal["development", "test", "production"] = "development"

    # Secretos: sin valores por defecto para evitar credenciales en el código.
    database_url: SecretStr | None = None
    migration_database_url: SecretStr | None = None  # rol saapre_migrator: solo para Alembic
    riot_api_key: SecretStr | None = None
    faceit_api_key: SecretStr | None = None
    admin_api_key: SecretStr | None = None

    # NoDecode: en .env se escribe separado por comas, no como JSON.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    rate_limit_per_minute: int = 60
    admin_rate_limit_per_minute: int = 10
    docs_enabled: bool | None = None  # None: activo salvo en producción

    # Ruta absoluta: la API y los scripts comparten los artefactos sin depender del directorio actual.
    models_dir: Path = BACKEND_DIR / "models"
    random_seed: int = 42

    # Límites de las APIs externas (RNF-02).
    # Riot (clave de desarrollo): 20 peticiones/s y 100 cada 2 minutos, por región.
    # Se usa un margen (90 %) para no rozar el límite con la latencia de red.
    riot_max_per_second: int = 20
    riot_max_per_2min: int = 100
    riot_rate_margin: float = 0.9
    faceit_requests_per_second: float = 5.0
    http_max_retries: int = 3

    # Recolección a demanda desde el dashboard
    sync_cooldown_seconds: int = 120
    sync_max_matches: int = 20

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value):
        if isinstance(value, str):
            return [v.strip() for v in value.split(",") if v.strip()]
        return value

    @field_validator("cors_origins")
    @classmethod
    def _no_wildcard(cls, value):
        if "*" in value:
            raise ValueError("CORS no admite '*'; indica los orígenes explícitos.")
        return value

    @model_validator(mode="after")
    def _production_requirements(self):
        if self.env == "production":
            missing = [name for name in ("database_url", "admin_api_key") if getattr(self, name) is None]
            if missing:
                raise ValueError(f"En producción son obligatorias: {', '.join(missing)}")
            if "sslmode=require" not in self.database_url.get_secret_value():
                raise ValueError("En producción la conexión a la base de datos exige sslmode=require.")
        return self

    @field_validator("riot_rate_margin")
    @classmethod
    def _margin_range(cls, value):
        if not 0.1 <= value <= 1.0:
            raise ValueError("riot_rate_margin debe estar entre 0.1 y 1.0")
        return value

    @property
    def riot_rate_limits(self) -> list[tuple[int, float]]:
        """Ventanas efectivas (peticiones, segundos) con el margen aplicado."""
        per_second = max(1, int(self.riot_max_per_second * self.riot_rate_margin))
        per_2min = max(1, int(self.riot_max_per_2min * self.riot_rate_margin))
        return [(per_second, 1.0), (per_2min, 120.0)]

    @property
    def docs_active(self) -> bool:
        if self.docs_enabled is not None:
            return self.docs_enabled
        return self.env != "production"


@lru_cache
def get_default_settings() -> Settings:
    return Settings()

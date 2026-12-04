import pytest
from pydantic import ValidationError

from app.core.config import Settings

pytestmark = pytest.mark.unit


def test_secretos_no_aparecen_en_repr():
    s = Settings(env="test", admin_api_key="super-secreto", _env_file=None)
    assert "super-secreto" not in repr(s)
    assert "super-secreto" not in str(s.model_dump())


def test_produccion_exige_secretos():
    with pytest.raises(ValidationError):
        Settings(env="production", _env_file=None)


def test_produccion_exige_ssl_en_base_de_datos():
    with pytest.raises(ValidationError):
        Settings(
            env="production",
            admin_api_key="x",
            database_url="postgresql+psycopg://u:p@host/db",
            _env_file=None,
        )
    ok = Settings(
        env="production",
        admin_api_key="x",
        database_url="postgresql+psycopg://u:p@host/db?sslmode=require",
        _env_file=None,
    )
    assert ok.docs_active is False


def test_cors_rechaza_comodin():
    with pytest.raises(ValidationError):
        Settings(env="test", cors_origins="*", _env_file=None)


def test_carga_el_archivo_env_con_cors_separado_por_comas(tmp_path):
    """Regresión: .env.example escribe los orígenes separados por coma, no como JSON."""
    env = tmp_path / ".env"
    env.write_text(
        "SAAPRE_ENV=development\n"
        "SAAPRE_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173\n"
        "SAAPRE_RIOT_API_KEY=RGAPI-prueba\n"
    )
    s = Settings(_env_file=env)
    assert s.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]
    assert s.riot_api_key.get_secret_value() == "RGAPI-prueba"
    assert "RGAPI-prueba" not in repr(s)


def test_env_example_se_puede_cargar():
    from pathlib import Path

    example = Path(__file__).resolve().parents[2] / ".env.example"
    assert Settings(_env_file=example).env == "development"

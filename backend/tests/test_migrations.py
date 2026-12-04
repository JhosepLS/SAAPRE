"""La migración inicial de Alembic debe producir exactamente el esquema de los modelos (Figura 14)."""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect

from app.domain.models import Base

pytestmark = pytest.mark.integration
BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def migrated(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    monkeypatch.setenv("SAAPRE_MIGRATION_DATABASE_URL", url)
    monkeypatch.chdir(BACKEND)
    config = Config(str(BACKEND / "alembic.ini"))
    command.upgrade(config, "head")
    return config, create_engine(url)


def test_migracion_crea_las_siete_tablas(migrated):
    _, engine = migrated
    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables == set(Base.metadata.tables)


def test_esquema_migrado_coincide_con_los_modelos(migrated):
    _, engine = migrated
    with engine.connect() as connection:
        diff = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert diff == []


def test_migracion_es_reversible(migrated):
    config, engine = migrated
    command.downgrade(config, "base")
    assert set(inspect(engine).get_table_names()) - {"alembic_version"} == set()

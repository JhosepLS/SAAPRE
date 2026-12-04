import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.domain.models import Base
from app.main import create_app
from app.persistence.repository import DataRepository
from app.pipeline.collectors.provider import RiotCollectorProvider
from tests.fakes import RIOT_KEY, FakeRiot

ADMIN_KEY = "clave-de-prueba-admin"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        env="test",
        admin_api_key=ADMIN_KEY,
        riot_api_key=RIOT_KEY,
        rate_limit_per_minute=100000,
        admin_rate_limit_per_minute=100000,
        riot_max_per_second=100000,  # sin esperas en pruebas
        riot_max_per_2min=1000000,
        sync_max_matches=100,
        models_dir=tmp_path / "models",
        _env_file=None,
    )


@pytest.fixture
def session_factory():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def db(session_factory):
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def repo(db) -> DataRepository:
    return DataRepository(db)


@pytest.fixture
def riot() -> FakeRiot:
    return FakeRiot()


@pytest.fixture
def app(settings, session_factory, riot):
    providers = RiotCollectorProvider(settings, client=riot.client())
    return create_app(settings, session_factory=session_factory, collectors=providers)


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture
def admin_headers() -> dict[str, str]:
    return {"X-API-Key": ADMIN_KEY}

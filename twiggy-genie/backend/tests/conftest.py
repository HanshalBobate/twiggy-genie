from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.main import app
from app.services.delivery import set_clock_for_tests


@pytest.fixture(autouse=True)
def _daytime_ist_clock():
    # Test-only clock injection: 06:30 UTC = 12:00 IST so 10:00-23:00 restaurants exercise
    # the real enabled open-hours check deterministically regardless of when pytest runs.
    set_clock_for_tests(lambda: datetime(2026, 12, 27, 6, 30, tzinfo=timezone.utc))
    yield
    set_clock_for_tests(None)


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_twiggy_genie.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    import app.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    with TestingSessionLocal() as session:
        yield session

    engine.dispose()


@pytest.fixture(scope="session")
def _session_client() -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def client(db_session: Session, _session_client: TestClient) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    yield _session_client
    app.dependency_overrides.clear()

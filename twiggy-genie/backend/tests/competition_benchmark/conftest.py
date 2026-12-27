"""Shared isolated fixtures for the Phase 26 competition benchmark suite.

CRITICAL: Every test runs against a disposable temporary SQLite database.
The live twiggy_genie.db is NEVER opened for writing by any fixture here.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

TESTS_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = TESTS_DIR.parent
PROJ_ROOT = BACKEND_DIR.parent
DATASET_DIR = PROJ_ROOT / "dataset" / "raw" / "extracted" / "twiggy_genie_v1"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.models  # noqa: E402, F401
import app.mcp.auth as mcp_auth_mod  # noqa: E402
import app.mcp.server as mcp_server_mod  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app as fastapi_app  # noqa: E402
from app.migrations import run_migrations  # noqa: E402
from app.services.dataset_importer import import_dataset  # noqa: E402
from app.services.delivery import set_clock_for_tests  # noqa: E402


@pytest.fixture(autouse=True)
def _ist_daytime_clock() -> Generator[None, None, None]:
    # 06:30 UTC == 12:00 IST (inside 10:00-23:00 opening window)
    set_clock_for_tests(lambda: datetime(2026, 12, 27, 6, 30, tzinfo=timezone.utc))
    yield
    set_clock_for_tests(None)


@pytest.fixture(scope="module")
def seeded_db_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    db_file = tmp_path_factory.mktemp("cb_seeded") / "seeded_benchmark.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _pragmas(conn, _rec) -> None:
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    Base.metadata.create_all(bind=engine)
    run_migrations(engine)
    SL = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    with SL() as db:
        import_dataset(db, DATASET_DIR / "restaurants.json", DATASET_DIR / "dishes.json")
    engine.dispose()
    return db_file


@pytest.fixture(scope="session")
def _bench_client() -> Generator[TestClient, None, None]:
    with TestClient(fastapi_app) as client:
        yield client


@pytest.fixture()
def isolated_env(tmp_path: Path, seeded_db_path: Path, _bench_client: TestClient) -> Generator[dict, None, None]:
    """Fresh copied DB per test with full 120-restaurant/3000-dish dataset & MCP wired to it."""
    import shutil

    db_file = tmp_path / "bench.db"
    shutil.copy2(seeded_db_path, db_file)

    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _pragmas(conn, _rec) -> None:
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    TestingSL = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    orig_auth_sl = mcp_auth_mod.SessionLocal
    orig_srv_sl = mcp_server_mod.SessionLocal
    mcp_auth_mod.SessionLocal = TestingSL
    mcp_server_mod.SessionLocal = TestingSL

    def _override_db() -> Generator[Session, None, None]:
        with TestingSL() as db:
            yield db

    fastapi_app.dependency_overrides[get_db] = _override_db
    yield {
        "client": _bench_client,
        "session_factory": TestingSL,
        "engine": engine,
        "db_path": db_file,
    }

    fastapi_app.dependency_overrides.clear()
    mcp_auth_mod.SessionLocal = orig_auth_sl
    mcp_server_mod.SessionLocal = orig_srv_sl
    engine.dispose()


def make_eval_token(
    client: TestClient,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str | None = "Bengaluru",
    budget: int | None = None,
) -> str:
    payload: dict = {"diet": diet, "allergens": allergens or []}
    if city is not None:
        payload["city"] = city
    if budget is not None:
        payload["budget"] = budget
    resp = client.post("/api/eval/token", json=payload)
    assert resp.status_code == 201, f"eval token failed: {resp.status_code} {resp.text}"
    return resp.json()["token"]


def mcp_initialize(client: TestClient, token: str, protocol_version: str = "2025-03-26", path: str = "/mcp"):
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    resp = client.post(
        path,
        follow_redirects=False,
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": protocol_version,
                "capabilities": {},
                "clientInfo": {"name": "phase26-benchmark", "version": "1.0.0"},
            },
        },
    )
    if resp.status_code == 200 and resp.headers.get("mcp-session-id"):
        headers_init = dict(headers)
        headers_init["Mcp-Session-Id"] = resp.headers["mcp-session-id"]
        client.post(
            path,
            follow_redirects=False,
            headers=headers_init,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
    return resp


def mcp_call_raw(
    client: TestClient,
    token: str,
    session_id: str,
    name: str,
    arguments: dict | None = None,
    path: str = "/mcp",
) -> dict:
    resp = client.post(
        path,
        follow_redirects=False,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "Mcp-Session-Id": session_id,
        },
        json={
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments or {}},
        },
    )
    assert resp.status_code == 200, f"MCP HTTP {resp.status_code}: {resp.text}"
    return resp.json()


def parse_mcp_tool_body(rpc_resp: dict) -> tuple[bool, dict]:
    if "error" in rpc_resp:
        return True, {"jsonrpc_error": rpc_resp["error"]}
    res = rpc_resp.get("result", {})
    is_err = bool(res.get("isError", False))
    content = res.get("content", [])
    if not content:
        return is_err, {}
    txt = content[0].get("text", "{}")
    try:
        return is_err, json.loads(txt)
    except json.JSONDecodeError:
        return is_err, {"raw": txt}

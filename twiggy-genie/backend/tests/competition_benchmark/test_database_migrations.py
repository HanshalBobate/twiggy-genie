"""Section 18 — Database Migrations, Config & Engineering Hygiene Tests (ENG001-ENG030)."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, event, inspect, text

from app.config import Settings
from app.database import Base
from app.migrations import run_migrations

from .conftest import PROJ_ROOT


class TestDatabaseAndEngineering:
    def test_ENG001_to_ENG006_fresh_migrations_idempotent_and_fk_on(self, tmp_path: Path):
        db_f = tmp_path / "mig.db"
        eng = create_engine(f"sqlite:///{db_f.as_posix()}")

        @event.listens_for(eng, "connect")
        def _fk(conn, _rec):
            cur = conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        import app.models  # noqa: F401
        Base.metadata.create_all(bind=eng)
        applied_1 = run_migrations(eng)
        applied_2 = run_migrations(eng)
        assert len(applied_1) == 6, f"Expected 6 migrations, got {applied_1}"
        assert applied_2 == [], f"Repeated migration was not idempotent: {applied_2}"

        insp = inspect(eng)
        tables = set(insp.get_table_names())
        for req in {"users", "user_profiles", "auth_tokens", "restaurants", "dishes", "carts", "cart_items", "orders", "order_items", "order_confirmations", "dish_inventory", "ai_traces", "ai_trace_events", "schema_migrations"}:
            assert req in tables
        with eng.connect() as conn:
            fk_on = conn.execute(text("PRAGMA foreign_keys")).scalar()
            assert fk_on == 1
        eng.dispose()

    def test_ENG010_ENG011_config_production_defaults_warning(self):
        """Production Settings must reject insecure DEBUG=True and default placeholder SECRET_KEY."""
        from pydantic import ValidationError
        import pytest

        with pytest.raises(ValidationError):
            Settings(app_env="production", _env_file=None)
        valid = Settings(
            app_env="production",
            debug=False,
            secret_key="S" * 40,
            _env_file=None,
        )
        assert valid.debug is False
        assert len(valid.secret_key) >= 32

    def test_ENG012_enforce_open_hours_default_true(self):
        s = Settings(_env_file=None)
        assert s.enforce_open_hours is True

    def test_ENG024_ENG025_dockerfile_and_compose_static(self):
        df = (PROJ_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
        dc = (PROJ_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        assert "entrypoint.py" in df
        assert "twiggy_genie_v1" in df
        assert "HEALTHCHECK" in df
        assert "twiggy_data:/app/data" in dc
        assert "DEBUG=false" in dc
        assert "APP_ENV=production" in dc

    def test_ENG023_no_hardcoded_user_home_paths_in_backend_app(self):
        app_dir = PROJ_ROOT / "backend" / "app"
        hits = []
        for py in app_dir.rglob("*.py"):
            txt = py.read_text(encoding="utf-8")
            if "C:\\Users" in txt or "/Users/" in txt or "OneDrive" in txt:
                hits.append(str(py))
        assert hits == [], f"Hardcoded local paths in app/: {hits}"

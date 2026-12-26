"""Safe, versioned SQLite migration runner for Twiggy Genie."""
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import text  # noqa: E402

from app.database import engine, init_db  # noqa: E402
from app.migrations import run_migrations  # noqa: E402


def main() -> None:
    init_db()
    applied = run_migrations(engine)
    with engine.connect() as conn:
        fk_errors = conn.execute(text("PRAGMA foreign_key_check")).fetchall()
        counts = {
            t: conn.execute(text(f"SELECT COUNT(*) FROM {t}")).fetchone()[0]
            for t in ["restaurants", "dishes", "users", "carts", "orders"]
        }
        versions = [
            r[0]
            for r in conn.execute(
                text("SELECT version FROM schema_migrations ORDER BY version")
            ).fetchall()
        ]
    print(
        json.dumps(
            {
                "applied_now": applied,
                "schema_versions": versions,
                "counts": counts,
                "foreign_key_errors": len(fk_errors),
            },
            indent=2,
        )
    )
    if fk_errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

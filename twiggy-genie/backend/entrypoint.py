"""Safe Docker startup initializer: runs migrations and seeds only if catalog is empty."""
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))

from sqlalchemy import func, select  # noqa: E402

from app.database import SessionLocal, init_db  # noqa: E402
from app.models.restaurant import Restaurant  # noqa: E402
from app.services.dataset_importer import import_dataset  # noqa: E402


def main() -> None:
    init_db()
    with SessionLocal() as db:
        rest_count = db.scalar(select(func.count()).select_from(Restaurant)) or 0
        if rest_count == 0:
            ds_dir = APP_DIR / "dataset" / "twiggy_genie_v1"
            if (ds_dir / "restaurants.json").exists() and (ds_dir / "dishes.json").exists():
                report = import_dataset(db, ds_dir / "restaurants.json", ds_dir / "dishes.json")
                print(
                    f"[entrypoint] Seeded dataset: "
                    f"{report.restaurants.imported} restaurants, {report.dishes.imported} dishes"
                )
            else:
                print("[entrypoint] WARNING: dataset files not found, skipping seed")
        else:
            print(f"[entrypoint] Persistent DB already seeded ({rest_count} restaurants); skipping seed")


if __name__ == "__main__":
    main()

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.database import SessionLocal, init_db
from app.services.dataset_importer import import_dataset


def main() -> None:
    dataset_dir = ROOT_DIR / "dataset" / "raw" / "extracted" / "twiggy_genie_v1"
    restaurants_file = dataset_dir / "restaurants.json"
    dishes_file = dataset_dir / "dishes.json"

    init_db()
    with SessionLocal() as db:
        report = import_dataset(db, restaurants_file, dishes_file)

    report_dict = report.to_dict()
    processed_dir = ROOT_DIR / "dataset" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)
    report_path = processed_dir / "import_report.json"
    report_path.write_text(json.dumps(report_dict, indent=2), encoding="utf-8")

    print(json.dumps(report_dict, indent=2))


if __name__ == "__main__":
    main()

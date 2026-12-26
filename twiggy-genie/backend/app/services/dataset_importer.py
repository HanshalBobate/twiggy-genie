import csv
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.restaurant import Dish, Restaurant

logger = logging.getLogger(__name__)


@dataclass
class EntityImportStats:
    imported: int = 0
    skipped: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)


@dataclass
class ImportReport:
    restaurants: EntityImportStats = field(default_factory=EntityImportStats)
    dishes: EntityImportStats = field(default_factory=EntityImportStats)

    def to_dict(self) -> dict[str, Any]:
        return {
            "restaurants": {
                "imported": self.restaurants.imported,
                "skipped": self.restaurants.skipped,
                "failed": self.restaurants.failed,
                "errors": self.restaurants.errors,
            },
            "dishes": {
                "imported": self.dishes.imported,
                "skipped": self.dishes.skipped,
                "failed": self.dishes.failed,
                "errors": self.dishes.errors,
            },
        }


def _parse_bool(value: Any, default: bool | None = None) -> bool | None:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
    raise ValueError(f"Invalid boolean value: {value!r}")


def _parse_optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _parse_optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _parse_allergens(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        return [item.strip() for item in value.split(";") if item.strip()]
    raise ValueError(f"Invalid allergens format: {value!r}")


def _load_records(file_path: Path) -> list[dict[str, Any]]:
    suffix = file_path.suffix.lower()
    if suffix == ".json":
        with file_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(f"Expected JSON array in {file_path}")
        return data
    if suffix == ".csv":
        with file_path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    raise ValueError(f"Unsupported file format: {file_path}")


def import_restaurants(db: Session, file_path: Path) -> EntityImportStats:
    stats = EntityImportStats()
    records = _load_records(file_path)
    existing_ids = set(db.scalars(select(Restaurant.id)).all())

    for idx, row in enumerate(records, start=1):
        try:
            rest_id = str(row.get("id") or "").strip()
            name = str(row.get("name") or "").strip()
            city = str(row.get("city") or "").strip()
            cuisine = str(row.get("cuisine") or "").strip()
            if not rest_id or not name or not city or not cuisine:
                raise ValueError("Missing required restaurant field (id, name, city, or cuisine)")

            if rest_id in existing_ids:
                stats.skipped += 1
                continue

            is_open = _parse_bool(row.get("is_open"), default=True)
            if is_open is None:
                is_open = True

            restaurant = Restaurant(
                id=rest_id,
                name=name,
                city=city,
                cuisine=cuisine,
                description=row.get("description") if row.get("description") not in ("", None) else None,
                lat=_parse_optional_float(row.get("lat")),
                lng=_parse_optional_float(row.get("lng")),
                rating=_parse_optional_float(row.get("rating")),
                open_hours=row.get("open_hours") if row.get("open_hours") not in ("", None) else None,
                is_open=is_open,
                price_band=_parse_optional_int(row.get("price_band")),
            )
            db.add(restaurant)
            existing_ids.add(rest_id)
            stats.imported += 1
        except Exception as exc:
            stats.failed += 1
            msg = f"Restaurant row {idx} ({row.get('id', 'unknown')}): {exc}"
            stats.errors.append(msg)
            logger.warning(msg)

    db.commit()
    return stats


def import_dishes(db: Session, file_path: Path) -> EntityImportStats:
    stats = EntityImportStats()
    records = _load_records(file_path)
    existing_dish_ids = set(db.scalars(select(Dish.id)).all())
    valid_restaurant_ids = set(db.scalars(select(Restaurant.id)).all())

    for idx, row in enumerate(records, start=1):
        try:
            dish_id = str(row.get("id") or "").strip()
            restaurant_id = str(row.get("restaurant_id") or "").strip()
            name = str(row.get("name") or "").strip()
            veg_type = str(row.get("veg_type") or "").strip()
            raw_price = row.get("price")

            if not dish_id or not restaurant_id or not name or not veg_type or raw_price in (None, ""):
                raise ValueError("Missing required dish field (id, restaurant_id, name, veg_type, or price)")

            if restaurant_id not in valid_restaurant_ids:
                raise ValueError(f"Unknown restaurant_id {restaurant_id!r}")

            if dish_id in existing_dish_ids:
                stats.skipped += 1
                continue

            price_paise = int(round(float(raw_price) * 100))
            if price_paise < 0:
                raise ValueError(f"Negative price: {raw_price}")

            jain_friendly = _parse_bool(row.get("jain_friendly"), default=False)
            if jain_friendly is None:
                jain_friendly = False

            dish = Dish(
                id=dish_id,
                restaurant_id=restaurant_id,
                name=name,
                veg_type=veg_type,
                jain_friendly=jain_friendly,
                spice_level=_parse_optional_int(row.get("spice_level")),
                allergens=_parse_allergens(row.get("allergens")),
                price_paise=price_paise,
                prep_minutes=_parse_optional_int(row.get("prep_minutes")),
                rating=_parse_optional_float(row.get("rating")),
            )
            db.add(dish)
            existing_dish_ids.add(dish_id)
            stats.imported += 1
        except Exception as exc:
            stats.failed += 1
            msg = f"Dish row {idx} ({row.get('id', 'unknown')}): {exc}"
            stats.errors.append(msg)
            logger.warning(msg)

    db.commit()
    return stats


def import_dataset(db: Session, restaurants_path: Path, dishes_path: Path) -> ImportReport:
    report = ImportReport()
    report.restaurants = import_restaurants(db, restaurants_path)
    report.dishes = import_dishes(db, dishes_path)
    return report

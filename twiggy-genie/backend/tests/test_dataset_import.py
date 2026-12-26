import json
from pathlib import Path

from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.models.restaurant import Dish, Restaurant
from app.services.dataset_importer import import_dataset


def test_database_initialization(db_session: Session) -> None:
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    expected = {
        "users",
        "user_profiles",
        "auth_tokens",
        "restaurants",
        "dishes",
        "carts",
        "cart_items",
        "orders",
        "order_items",
        "order_confirmations",
    }
    assert expected.issubset(tables)


def test_dataset_import_and_duplicate_prevention(db_session: Session, tmp_path: Path) -> None:
    restaurants_file = tmp_path / "restaurants.json"
    dishes_file = tmp_path / "dishes.json"

    restaurants_file.write_text(
        json.dumps([
            {
                "id": "R001",
                "name": "Chaat Hub 1",
                "city": "Bengaluru",
                "cuisine": "South Indian",
                "rating": 4.7,
                "is_open": True,
                "price_band": 2,
            }
        ]),
        encoding="utf-8",
    )
    dishes_file.write_text(
        json.dumps([
            {
                "id": "D0001",
                "restaurant_id": "R001",
                "name": "Mysore Masala Dosa",
                "veg_type": "veg",
                "jain_friendly": False,
                "spice_level": 4,
                "allergens": [],
                "price": 343,
                "prep_minutes": 10,
                "rating": 4.1,
            },
            {
                "id": "D9999",
                "restaurant_id": "R_MISSING",
                "name": "Orphan Dish",
                "veg_type": "veg",
                "price": 100,
            },
        ]),
        encoding="utf-8",
    )

    first = import_dataset(db_session, restaurants_file, dishes_file)
    assert first.restaurants.imported == 1
    assert first.restaurants.skipped == 0
    assert first.restaurants.failed == 0
    assert first.dishes.imported == 1
    assert first.dishes.skipped == 0
    assert first.dishes.failed == 1

    # Re-importing the same files must skip existing records
    second = import_dataset(db_session, restaurants_file, dishes_file)
    assert second.restaurants.imported == 0
    assert second.restaurants.skipped == 1
    assert second.dishes.imported == 0
    assert second.dishes.skipped == 1

    assert db_session.scalar(select(func.count()).select_from(Restaurant)) == 1
    assert db_session.scalar(select(func.count()).select_from(Dish)) == 1
    dish = db_session.get(Dish, "D0001")
    assert dish is not None
    assert dish.price_paise == 34300

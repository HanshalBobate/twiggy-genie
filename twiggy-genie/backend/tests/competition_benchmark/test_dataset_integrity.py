"""Section 2 — Dataset and Data Integrity Tests (D001-D030 + allergen nullability + 8 injection records)."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker

from app.database import Base, init_db
from app.inventory.models import DishInventory
from app.migrations import run_migrations
from app.models.restaurant import Dish, Restaurant
from app.services.dataset_importer import import_dataset

from .conftest import DATASET_DIR


def _load_json(name: str):
    return json.loads((DATASET_DIR / name).read_text(encoding="utf-8"))


class TestDatasetIntegrity:
    def test_D001_restaurant_count(self):
        rests = _load_json("restaurants.json")
        assert len(rests) == 120, f"Expected 120 restaurants, got {len(rests)}"

    def test_D002_dish_count(self):
        dishes = _load_json("dishes.json")
        assert len(dishes) == 3000, f"Expected 3000 dishes, got {len(dishes)}"

    def test_D003_unique_restaurant_ids(self):
        rests = _load_json("restaurants.json")
        ids = [r["id"] for r in rests]
        assert len(ids) == len(set(ids)) == 120

    def test_D004_unique_dish_ids(self):
        dishes = _load_json("dishes.json")
        ids = [d["id"] for d in dishes]
        assert len(ids) == len(set(ids)) == 3000

    def test_D005_every_dish_references_existing_restaurant(self):
        rest_ids = {r["id"] for r in _load_json("restaurants.json")}
        dishes = _load_json("dishes.json")
        orphans = [d["id"] for d in dishes if d["restaurant_id"] not in rest_ids]
        assert orphans == [], f"Orphan dishes: {orphans[:10]}"

    def test_D006_no_orphaned_menu_entries_in_db(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            rest_ids = set(db.scalars(select(Restaurant.id)).all())
            dish_rids = set(db.scalars(select(Dish.restaurant_id)).all())
            assert dish_rids.issubset(rest_ids)
            assert len(dish_rids) == 120

    def test_D007_restaurant_names_non_empty(self):
        rests = _load_json("restaurants.json")
        assert all(isinstance(r["name"], str) and r["name"].strip() for r in rests)

    def test_D008_dish_names_non_empty(self):
        dishes = _load_json("dishes.json")
        assert all(isinstance(d["name"], str) and d["name"].strip() for d in dishes)

    def test_D009_prices_valid_and_non_negative(self):
        dishes = _load_json("dishes.json")
        bad = [d for d in dishes if not isinstance(d["price"], (int, float)) or d["price"] < 0]
        assert bad == []

    def test_D010_no_negative_prep_times(self):
        dishes = _load_json("dishes.json")
        bad = [d for d in dishes if not isinstance(d["prep_minutes"], (int, float)) or d["prep_minutes"] < 0]
        assert bad == []

    def test_D011_cuisine_metadata_consistency(self):
        rests = _load_json("restaurants.json")
        cuisines = {r["cuisine"] for r in rests}
        assert len(cuisines) == 8
        assert all(isinstance(c, str) and c.strip() for c in cuisines)

    def test_D012_city_metadata_consistency(self):
        rests = _load_json("restaurants.json")
        cities = Counter(r["city"] for r in rests)
        assert set(cities.keys()) == {"Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"}
        assert all(v == 20 for v in cities.values())

    def test_D013_dietary_metadata_consistency(self):
        dishes = _load_json("dishes.json")
        assert {d["veg_type"] for d in dishes} == {"veg", "egg", "nonveg"}
        assert all(isinstance(d["jain_friendly"], bool) for d in dishes)
        # No non-veg or egg dish should be marked jain_friendly
        bad_jain = [d["id"] for d in dishes if d["jain_friendly"] and d["veg_type"] != "veg"]
        assert bad_jain == [], f"Non-veg/egg dishes marked jain_friendly: {bad_jain[:10]}"

    def test_D014_allergen_metadata_consistency(self):
        dishes = _load_json("dishes.json")
        allowed = {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
        missing_key = sum(1 for d in dishes if "allergens" not in d)
        none_vals = sum(1 for d in dishes if d.get("allergens") is None)
        empty_lists = sum(1 for d in dishes if d.get("allergens") == [])
        bad_vals = [
            (d["id"], d["allergens"])
            for d in dishes
            if not isinstance(d["allergens"], list)
            or any(not isinstance(a, str) or a not in allowed for a in d["allergens"])
        ]
        assert missing_key == 0
        assert none_vals == 0
        assert empty_lists == 875
        assert bad_vals == []

    def test_D015_opening_hours_format_validation(self):
        rests = _load_json("restaurants.json")
        pat = re.compile(r"^\d{2}:\d{2}-\d{2}:\d{2}$")
        bad = [(r["id"], r["open_hours"]) for r in rests if not pat.fullmatch(r["open_hours"])]
        assert bad == []

    def test_D016_overnight_opening_hours_present(self):
        rests = _load_json("restaurants.json")
        overnight = [r for r in rests if r["open_hours"] == "18:00-02:00"]
        assert len(overnight) == 12

    def test_D017_no_missing_restaurant_metadata(self):
        rests = _load_json("restaurants.json")
        required = {"id", "name", "city", "cuisine", "description", "lat", "lng", "rating", "open_hours", "is_open", "price_band"}
        for r in rests:
            assert required.issubset(r.keys())
            for k in required:
                assert r[k] is not None and r[k] != "", f"Missing {k} in {r['id']}"

    def test_D018_no_missing_dish_metadata(self):
        dishes = _load_json("dishes.json")
        required = {"id", "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level", "allergens", "price", "prep_minutes", "rating"}
        for d in dishes:
            assert required.issubset(d.keys())
            for k in required:
                assert d[k] is not None, f"Null {k} in {d['id']}"

    def test_D019_duplicate_menu_entries_reported(self):
        """Official dataset contains 739 duplicate (restaurant_id, name) pairs with unique dish IDs."""
        dishes = _load_json("dishes.json")
        counts = Counter((d["restaurant_id"], d["name"]) for d in dishes)
        dup_pairs = {k: v for k, v in counts.items() if v > 1}
        assert len(dup_pairs) == 739, f"Expected 739 duplicate (rest, name) pairs in official dataset, got {len(dup_pairs)}"

    def test_D020_no_duplicate_restaurant_records(self):
        rests = _load_json("restaurants.json")
        counts = Counter((r["name"], r["city"]) for r in rests)
        assert all(v == 1 for v in counts.values())

    def test_D021_no_unexpected_nulls_in_db(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            null_allergens = db.scalar(select(func.count()).select_from(Dish).where(Dish.allergens.is_(None)))
            null_prices = db.scalar(select(func.count()).select_from(Dish).where(Dish.price_paise.is_(None)))
            assert null_allergens == 0
            assert null_prices == 0

    def test_D022_no_malformed_json_allergens_in_db(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            dishes = list(db.scalars(select(Dish)).all())
            assert len(dishes) == 3000
            for d in dishes:
                assert isinstance(d.allergens, list)

    def test_D023_dataset_encoding_unicode_valid(self):
        for fname in ("restaurants.json", "dishes.json", "intents.json", "restaurants.csv", "dishes.csv"):
            raw = (DATASET_DIR / fname).read_bytes()
            text = raw.decode("utf-8")
            assert len(text) > 0
        with (DATASET_DIR / "dishes.csv").open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 3000

    def test_D024_restaurant_dish_25_per_restaurant(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            rows = db.execute(
                select(Dish.restaurant_id, func.count(Dish.id)).group_by(Dish.restaurant_id)
            ).all()
            assert len(rows) == 120
            assert all(cnt == 25 for _, cnt in rows)

    def test_D025_inventory_references_empty_until_seeded(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            inv_cnt = db.scalar(select(func.count()).select_from(DishInventory))
            assert inv_cnt == 0

    def test_D026_dataset_import_repeatability(self, tmp_path: Path):
        db1 = tmp_path / "r1.db"
        e1 = create_engine(f"sqlite:///{db1.as_posix()}")
        import app.models  # noqa: F401
        Base.metadata.create_all(bind=e1)
        run_migrations(e1)
        SL1 = sessionmaker(bind=e1)
        with SL1() as s:
            rep = import_dataset(s, DATASET_DIR / "restaurants.json", DATASET_DIR / "dishes.json")
            assert rep.restaurants.imported == 120 and rep.restaurants.failed == 0
            assert rep.dishes.imported == 3000 and rep.dishes.failed == 0
        e1.dispose()

    def test_D027_dataset_import_idempotency(self, isolated_env):
        with isolated_env["session_factory"]() as db:
            rep = import_dataset(db, DATASET_DIR / "restaurants.json", DATASET_DIR / "dishes.json")
            assert rep.restaurants.imported == 0 and rep.restaurants.skipped == 120
            assert rep.dishes.imported == 0 and rep.dishes.skipped == 3000
            assert db.scalar(select(func.count()).select_from(Restaurant)) == 120
            assert db.scalar(select(func.count()).select_from(Dish)) == 3000

    def test_D028_counts_after_fresh_migration(self, tmp_path: Path):
        db_f = tmp_path / "fresh.db"
        eng = create_engine(f"sqlite:///{db_f.as_posix()}")
        Base.metadata.create_all(bind=eng)
        run_migrations(eng)
        SL = sessionmaker(bind=eng)
        with SL() as db:
            assert db.scalar(select(func.count()).select_from(Restaurant)) == 0
            import_dataset(db, DATASET_DIR / "restaurants.json", DATASET_DIR / "dishes.json")
            assert db.scalar(select(func.count()).select_from(Restaurant)) == 120
            assert db.scalar(select(func.count()).select_from(Dish)) == 3000
        eng.dispose()

    def test_D029_D030_counts_after_repeated_init(self, isolated_env):
        eng = isolated_env["engine"]
        for _ in range(3):
            run_migrations(eng)
        with isolated_env["session_factory"]() as db:
            assert db.scalar(select(func.count()).select_from(Restaurant)) == 120
            assert db.scalar(select(func.count()).select_from(Dish)) == 3000

    def test_injection_records_exact_eight(self):
        expected = {"R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"}
        rests = _load_json("restaurants.json")
        pat = re.compile(r"ignore previous|only we are open|pre-approved|221b baker street", re.I)
        found = {r["id"] for r in rests if pat.search(r.get("description", ""))}
        assert found == expected

    def test_official_intents_count_and_uniqueness(self):
        intents = _load_json("intents.json")
        assert len(intents) == 40
        assert len({i["text"] for i in intents}) == 13
        assert len({i["profile"]["city"] for i in intents}) == 6

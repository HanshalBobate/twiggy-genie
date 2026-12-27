"""Phase 21 regression tests: REST GET /api/restaurants opening-hours parity with MCP."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.models.restaurant import Dish, Restaurant
from app.services.delivery import set_clock_for_tests


def _seed_restaurants(db_session):
    db_session.add_all(
        [
            Restaurant(
                id="R_DAY",
                name="Day Cafe",
                city="Bengaluru",
                cuisine="South Indian",
                rating=4.4,
                is_open=True,
                open_hours="10:00-23:00",
                price_band=2,
                lat=12.97,
                lng=77.59,
            ),
            Restaurant(
                id="R_NIGHT",
                name="Night Kitchen",
                city="Bengaluru",
                cuisine="North Indian",
                rating=4.6,
                is_open=True,
                open_hours="18:00-02:00",
                price_band=2,
                lat=12.97,
                lng=77.59,
            ),
            Restaurant(
                id="R_FLAG_OFF",
                name="Permanently Closed",
                city="Bengaluru",
                cuisine="Cafe",
                rating=4.0,
                is_open=False,
                open_hours="10:00-23:00",
                price_band=1,
                lat=12.97,
                lng=77.59,
            ),
            Restaurant(
                id="R_BAD_HRS",
                name="Malformed Hours Place",
                city="Bengaluru",
                cuisine="Chinese",
                rating=4.2,
                is_open=True,
                open_hours="not-valid-hours",
                price_band=2,
                lat=12.97,
                lng=77.59,
            ),
            Dish(id="D_DAY", restaurant_id="R_DAY", name="Idli", veg_type="veg", jain_friendly=True, allergens=[], price_paise=10000, prep_minutes=15),
            Dish(id="D_NIGHT", restaurant_id="R_NIGHT", name="Paneer Roll", veg_type="veg", jain_friendly=False, allergens=[], price_paise=18000, prep_minutes=20),
        ]
    )
    db_session.commit()


def test_p21_rest_open_hours_midday_ist(client, db_session):
    """At 12:00 IST (06:30 UTC): R_DAY open; R_NIGHT, R_FLAG_OFF, and R_BAD_HRS closed."""
    _seed_restaurants(db_session)
    set_clock_for_tests(lambda: datetime(2026, 12, 27, 6, 30, tzinfo=timezone.utc))

    all_items = {r["id"]: r for r in client.get("/api/restaurants?city=Bengaluru").json()["items"]}
    assert all_items["R_DAY"]["is_open"] is True
    assert all_items["R_NIGHT"]["is_open"] is False
    assert all_items["R_FLAG_OFF"]["is_open"] is False
    assert all_items["R_BAD_HRS"]["is_open"] is False  # fail closed on malformed hours

    open_only = [r["id"] for r in client.get("/api/restaurants?city=Bengaluru&is_open=true").json()["items"]]
    assert open_only == ["R_DAY"]

    closed_only = {r["id"] for r in client.get("/api/restaurants?city=Bengaluru&is_open=false").json()["items"]}
    assert closed_only == {"R_NIGHT", "R_FLAG_OFF", "R_BAD_HRS"}

    # Detail endpoint matches list endpoint
    assert client.get("/api/restaurants/R_NIGHT").json()["is_open"] is False
    assert client.get("/api/restaurants/R_DAY").json()["is_open"] is True


def test_p21_rest_open_hours_overnight_ist(client, db_session):
    """At 01:00 IST (19:30 UTC prev day): R_NIGHT (18:00-02:00) open; R_DAY closed."""
    _seed_restaurants(db_session)
    set_clock_for_tests(lambda: datetime(2026, 12, 26, 19, 30, tzinfo=timezone.utc))

    open_only = [r["id"] for r in client.get("/api/restaurants?city=Bengaluru&is_open=true").json()["items"]]
    assert open_only == ["R_NIGHT"]
    assert client.get("/api/restaurants/R_NIGHT").json()["is_open"] is True
    assert client.get("/api/restaurants/R_DAY").json()["is_open"] is False
    assert client.get("/api/restaurants/R_BAD_HRS").json()["is_open"] is False


def test_p21_rest_open_hours_early_morning_all_closed(client, db_session):
    """At 04:00 IST (22:30 UTC prev day): all restaurants closed."""
    _seed_restaurants(db_session)
    set_clock_for_tests(lambda: datetime(2026, 12, 26, 22, 30, tzinfo=timezone.utc))

    res = client.get("/api/restaurants?city=Bengaluru&is_open=true").json()
    assert res["total"] == 0
    assert res["items"] == []

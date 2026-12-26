from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.restaurant import Dish, Restaurant


def _seed_sample_commerce_data(db: Session) -> None:
    r1 = Restaurant(
        id="R001",
        name="Chaat Hub 1",
        city="Bengaluru",
        cuisine="South Indian",
        rating=4.7,
        is_open=True,
        price_band=2,
    )
    r2 = Restaurant(
        id="R002",
        name="Dosa Express 2",
        city="Mumbai",
        cuisine="North Indian",
        rating=3.8,
        is_open=False,
        price_band=3,
    )
    d1 = Dish(
        id="D0001",
        restaurant_id="R001",
        name="Mysore Masala Dosa",
        veg_type="veg",
        jain_friendly=False,
        spice_level=4,
        allergens=[],
        price_paise=34300,
        prep_minutes=10,
        rating=4.1,
    )
    d2 = Dish(
        id="D0002",
        restaurant_id="R001",
        name="Chettinad Chicken",
        veg_type="nonveg",
        jain_friendly=False,
        spice_level=4,
        allergens=[],
        price_paise=28600,
        prep_minutes=18,
        rating=3.3,
    )
    db.add_all([r1, r2, d1, d2])
    db.commit()


def test_health_endpoint(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_restaurant_listing_and_filtering(client: TestClient, db_session: Session) -> None:
    _seed_sample_commerce_data(db_session)

    all_resp = client.get("/api/restaurants")
    assert all_resp.status_code == 200
    assert all_resp.json()["total"] == 2

    city_resp = client.get("/api/restaurants", params={"city": "Bengaluru"})
    assert city_resp.status_code == 200
    assert city_resp.json()["total"] == 1
    assert city_resp.json()["items"][0]["id"] == "R001"


def test_menu_retrieval_and_invalid_restaurant_id(client: TestClient, db_session: Session) -> None:
    _seed_sample_commerce_data(db_session)

    menu_resp = client.get("/api/restaurants/R001/menu", params={"veg_type": "veg"})
    assert menu_resp.status_code == 200
    data = menu_resp.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == "D0001"

    missing_resp = client.get("/api/restaurants/R999")
    assert missing_resp.status_code == 404

    missing_menu_resp = client.get("/api/restaurants/R999/menu")
    assert missing_menu_resp.status_code == 404

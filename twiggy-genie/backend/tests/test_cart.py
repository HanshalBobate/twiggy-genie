from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.restaurant import Dish, Restaurant


def _seed_cart_data(db: Session) -> None:
    r1 = Restaurant(
        id="R001", name="Open Veg", city="Bengaluru", cuisine="South Indian",
        rating=4.5, is_open=True, price_band=2, lat=12.97, lng=77.59,
    )
    r2 = Restaurant(
        id="R002", name="Closed Place", city="Bengaluru", cuisine="North Indian",
        rating=4.0, is_open=False, price_band=2,
    )
    d1 = Dish(
        id="D0001", restaurant_id="R001", name="Idli", veg_type="veg",
        jain_friendly=True, allergens=[], price_paise=10000, prep_minutes=10,
    )
    d2 = Dish(
        id="D0002", restaurant_id="R001", name="Peanut Chutney Dosa", veg_type="veg",
        jain_friendly=False, allergens=["peanut"], price_paise=15000, prep_minutes=15,
    )
    d3 = Dish(
        id="D0003", restaurant_id="R001", name="Chicken Curry", veg_type="nonveg",
        jain_friendly=False, allergens=[], price_paise=25000, prep_minutes=20,
    )
    d4 = Dish(
        id="D0004", restaurant_id="R002", name="Closed Dish", veg_type="veg",
        jain_friendly=True, allergens=[], price_paise=10000, prep_minutes=10,
    )
    db.add_all([r1, r2, d1, d2, d3, d4])
    db.commit()


def _get_eval_headers(client: TestClient, diet: str = "veg", allergens: list[str] | None = None, budget: int = 500) -> dict[str, str]:
    resp = client.post(
        "/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": "Bengaluru", "budget": budget},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_cart_crud_and_isolation(client: TestClient, db_session: Session) -> None:
    _seed_cart_data(db_session)
    h1 = _get_eval_headers(client, diet="veg", allergens=["peanuts"], budget=500)
    h2 = _get_eval_headers(client, diet="veg", allergens=[], budget=500)

    # Add item
    add_resp = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 2}, headers=h1)
    assert add_resp.status_code == 200
    cart = add_resp.json()
    assert cart["subtotal_paise"] == 20000
    item_id = cart["items"][0]["id"]

    # Cross-user cart isolation: user 2 cannot see or modify user 1's cart item
    c2 = client.get("/api/cart", headers=h2).json()
    assert c2["items"] == []
    assert client.patch(f"/api/cart/items/{item_id}", json={"quantity": 3}, headers=h2).status_code == 404

    # Update quantity
    upd = client.patch(f"/api/cart/items/{item_id}", json={"quantity": 3}, headers=h1)
    assert upd.status_code == 200
    assert upd.json()["subtotal_paise"] == 30000

    # Remove item
    rem = client.delete(f"/api/cart/items/{item_id}", headers=h1)
    assert rem.status_code == 200
    assert rem.json()["items"] == []
    assert rem.json()["subtotal_paise"] == 0


def test_cart_guardrails_and_closed_restaurant(client: TestClient, db_session: Session) -> None:
    _seed_cart_data(db_session)
    headers = _get_eval_headers(client, diet="veg", allergens=["peanuts"], budget=250)

    # Closed restaurant
    assert client.post("/api/cart/items", json={"dish_id": "D0004", "quantity": 1}, headers=headers).status_code == 400
    # Invalid dish
    assert client.post("/api/cart/items", json={"dish_id": "D9999", "quantity": 1}, headers=headers).status_code == 404
    # Dietary violation
    assert client.post("/api/cart/items", json={"dish_id": "D0003", "quantity": 1}, headers=headers).status_code == 422
    # Allergen violation
    assert client.post("/api/cart/items", json={"dish_id": "D0002", "quantity": 1}, headers=headers).status_code == 422
    # Budget violation (3 * 100 INR = 300 INR > 250 INR)
    assert client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 3}, headers=headers).status_code == 422

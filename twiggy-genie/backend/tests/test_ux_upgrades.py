from types import SimpleNamespace

from app.agent.orchestrator import _compress_older_history
from app.models.commerce import Order


def _auth_headers(client, email: str) -> dict[str, str]:
    client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Rating Tester",
            "city": "Pune",
            "diet": "veg",
            "allergens": [],
            "default_budget_paise": 50000,
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_compress_older_history_compacts_and_caps():
    msgs = [
        SimpleNamespace(role="user", content="Find spicy veg food under 300 in Pune " * 8),
        SimpleNamespace(role="assistant", content="I found Spice Hub with Paneer Tikka for 240 " * 8),
        SimpleNamespace(role="user", content="Add one paneer tikka please"),
    ]
    out = _compress_older_history(msgs, max_chars=260)
    assert "Compressed earlier conversation" in out
    assert "Add one paneer tikka please" in out
    assert len(out) < 420


def test_order_rating_requires_delivered_and_persists(client, db_session):
    headers = _auth_headers(client, "rate@example.com")
    me = client.get("/api/auth/me", headers=headers).json()
    order = Order(
        user_id=me["id"],
        restaurant_id=None,
        status="PLACED",
        subtotal_paise=20000,
        delivery_fee_paise=4000,
        total_paise=24000,
    )
    db_session.add(order)
    db_session.commit()
    db_session.refresh(order)

    # Not yet delivered -> 409
    r_blocked = client.post(
        f"/api/orders/{order.id}/rating",
        headers=headers,
        json={"delivery_person_rating": 5, "restaurant_rating": 4, "app_rating": 5},
    )
    assert r_blocked.status_code == 409

    # Mark delivered -> 200 and persist
    order.status = "DELIVERED"
    db_session.commit()

    r_ok = client.post(
        f"/api/orders/{order.id}/rating",
        headers=headers,
        json={
            "delivery_person_rating": 5,
            "restaurant_rating": 4,
            "app_rating": 5,
            "comment": "Super quick delivery!",
        },
    )
    assert r_ok.status_code == 200, r_ok.text
    saved = r_ok.json()
    assert saved["delivery_person_rating"] == 5
    assert saved["restaurant_rating"] == 4
    assert saved["app_rating"] == 5
    assert saved["comment"] == "Super quick delivery!"

    r_get = client.get(f"/api/orders/{order.id}/rating", headers=headers)
    assert r_get.status_code == 200
    assert r_get.json()["id"] == saved["id"]

    # Update existing rating
    r_upd = client.post(
        f"/api/orders/{order.id}/rating",
        headers=headers,
        json={
            "delivery_person_rating": 4,
            "restaurant_rating": 5,
            "app_rating": 5,
            "comment": "Updated note",
        },
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["restaurant_rating"] == 5
    assert r_upd.json()["comment"] == "Updated note"

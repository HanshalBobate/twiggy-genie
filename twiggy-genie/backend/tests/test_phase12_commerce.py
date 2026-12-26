import concurrent.futures
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker

from app.auth.security import hash_token
from app.database import Base, get_db
from app.inventory.models import DishInventory
from app.inventory.service import reserve_stock_atomic
from app.logistics.service import (
    assign_delivery_partner,
    compute_dynamic_eta,
    finalize_order_delivery,
    reject_order,
    seed_simulated_partners,
)
from app.main import app as fastapi_app
from app.migrations import run_migrations
from app.models.commerce import Order
from app.models.restaurant import Dish, Restaurant
from app.models.user import AuthToken, User
from app.services.order_simulator import advance_order_status, step_order_lifecycle


def _seed(db: Session, stock: int = 1) -> None:
    db.add(Restaurant(id="R001", name="Sim Rest", city="Bengaluru", cuisine="Veg", is_open=True, rating=4.5))
    db.add(Dish(id="D0001", restaurant_id="R001", name="Last Dosa", veg_type="veg", jain_friendly=True, allergens=[], price_paise=10000, prep_minutes=10))
    db.flush()
    db.add(DishInventory(restaurant_id="R001", dish_id="D0001", available_qty=stock, reserved_qty=0, sold_qty=0, low_stock_threshold=2, status="low_stock" if stock <= 2 else "available", is_simulated=True))
    db.commit()


def test_atomic_last_item_inventory_reservation_concurrency(tmp_path: Path) -> None:
    db_file = tmp_path / "inv_race.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})

    @event.listens_for(eng, "connect")
    def _fk(c, _):
        cur = c.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=5000")
        cur.close()

    import app.models  # noqa: F401
    Base.metadata.create_all(bind=eng)
    run_migrations(eng)
    SL = sessionmaker(autocommit=False, autoflush=False, bind=eng)

    with SL() as db:
        _seed(db, stock=1)

    def _try_reserve(_):
        with SL() as s:
            try:
                reserve_stock_atomic(s, "R001", "D0001", 1, auto_commit=True)
                return "ok"
            except HTTPException as exc:
                return f"err:{exc.status_code}"

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        results = list(ex.map(_try_reserve, range(10)))

    assert results.count("ok") == 1
    assert results.count("err:409") == 9
    with SL() as db:
        inv = db.scalar(select(DishInventory).where(DishInventory.dish_id == "D0001"))
        assert inv.available_qty == 0
        assert inv.reserved_qty == 1
    eng.dispose()


def test_idempotency_and_inventory_cancel_release(client: TestClient, db_session: Session) -> None:
    _seed(db_session, stock=2)
    tok1 = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000}).json()["token"]
    tok2 = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000}).json()["token"]
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h1)
    conf1 = client.post("/api/orders/preview", headers=h1).json()["confirmation_id"]

    # Same idempotency key twice returns same order
    r1 = client.post("/api/orders/place", json={"confirmation_id": conf1}, headers={**h1, "Idempotency-Key": "key-1"})
    r2 = client.post("/api/orders/place", json={"confirmation_id": conf1}, headers={**h1, "Idempotency-Key": "key-1"})
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]

    # Same idempotency key with DIFFERENT payload -> 409
    r_diff = client.post("/api/orders/place", json={"confirmation_id": "other-conf"}, headers={**h1, "Idempotency-Key": "key-1"})
    assert r_diff.status_code == 409

    # Different user can reuse the same idempotency key string safely
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h2)
    conf2 = client.post("/api/orders/preview", headers=h2).json()["confirmation_id"]
    r_u2 = client.post("/api/orders/place", json={"confirmation_id": conf2}, headers={**h2, "Idempotency-Key": "key-1"})
    assert r_u2.status_code == 201
    assert r_u2.json()["id"] != r1.json()["id"]

    # Cancel order 1 releases reserved inventory back to available
    inv_before = db_session.scalar(select(DishInventory).where(DishInventory.dish_id == "D0001"))
    assert inv_before.available_qty == 0 and inv_before.reserved_qty == 2
    assert client.post(f"/api/orders/{r1.json()['id']}/cancel", json={"reason": "test"}, headers=h1).status_code == 200
    db_session.refresh(inv_before)
    assert inv_before.available_qty == 1 and inv_before.reserved_qty == 1


def test_full_state_machine_delivery_commit_and_ops_admin(client: TestClient, db_session: Session) -> None:
    _seed(db_session, stock=5)
    seed_simulated_partners(db_session, count=2)

    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}

    # Non-admin blocked from operations API
    assert client.get("/api/admin/operations/overview", headers=h).status_code == 403

    uid = db_session.scalar(select(AuthToken.user_id).where(AuthToken.token_hash == hash_token(tok)))
    user = db_session.get(User, uid)
    user.is_admin = True
    db_session.commit()
    assert client.get("/api/admin/operations/overview", headers=h).status_code == 200

    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=h)
    conf = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    oid = client.post("/api/orders/place", json={"confirmation_id": conf}, headers=h).json()["id"]

    order = db_session.get(Order, oid)
    eta = compute_dynamic_eta(db_session, order, base_prep_minutes=12)
    assert eta["is_simulated"] is True and eta["eta_minutes"] >= 27

    step_order_lifecycle(db_session, order)  # ACCEPTED
    step_order_lifecycle(db_session, order)  # PREPARING
    step_order_lifecycle(db_session, order)  # READY_FOR_PICKUP
    assert order.status == "READY_FOR_PICKUP"
    partner = assign_delivery_partner(db_session, order)
    assert partner.status == "busy"
    step_order_lifecycle(db_session, order)  # OUT_FOR_DELIVERY
    step_order_lifecycle(db_session, order)  # DELIVERED
    finalize_order_delivery(db_session, order)

    db_session.refresh(partner)
    inv = db_session.scalar(select(DishInventory).where(DishInventory.dish_id == "D0001"))
    assert partner.status == "available"
    assert inv.sold_qty == 1 and inv.reserved_qty == 0

    # Illegal transition after DELIVERED
    with pytest.raises(HTTPException):
        advance_order_status(db_session, order, "PREPARING")


def test_reject_order_releases_stock(client: TestClient, db_session: Session) -> None:
    _seed(db_session, stock=2)
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 5000}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 2}, headers=h)
    conf = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    oid = client.post("/api/orders/place", json={"confirmation_id": conf}, headers=h).json()["id"]
    order = db_session.get(Order, oid)

    reject_order(db_session, order, reason="Kitchen closed")
    assert order.status == "REJECTED"
    inv = db_session.scalar(select(DishInventory).where(DishInventory.dish_id == "D0001"))
    assert inv.available_qty == 2 and inv.reserved_qty == 0

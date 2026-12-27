"""Unit tests for zero-token Fast-Path + local SQLite RAG router and contextual city matching."""
from __future__ import annotations

import asyncio

from app.agent.fast_path import try_fast_path
from app.models.restaurant import Dish, Restaurant
from app.recommendations.contextual import build_contextual_suggestions


class _StubMCPExecutor:
    def __init__(self, responses: dict[str, dict]):
        self.responses = responses
        self.calls: list[tuple[str, dict]] = []

    async def call_tool(self, name: str, args: dict, req_id: int = 1):
        self.calls.append((name, args))
        return self.responses.get(name, {})


def _seed_two_cities(db_session):
    for rid, name, city, dname in [
        ("R_NGP", "Nagpur Spice Hub", "Nagpur", "Saoji Paneer"),
        ("R_BLR", "Masala Kitchen 17", "Bengaluru", "Kadai Paneer (Special)"),
    ]:
        if db_session.get(Restaurant, rid) is None:
            db_session.add(
                Restaurant(
                    id=rid,
                    name=name,
                    city=city,
                    cuisine="North Indian",
                    rating=4.5,
                    price_band=2,
                    open_hours="00:00-23:59",
                    is_open=True,
                    lat=21.14 if city == "Nagpur" else 12.97,
                    lng=79.08 if city == "Nagpur" else 77.59,
                    description="Test",
                )
            )
            db_session.flush()
            db_session.add(
                Dish(
                    id=f"D_{rid}",
                    restaurant_id=rid,
                    name=dname,
                    veg_type="veg",
                    jain_friendly=False,
                    spice_level=3,
                    allergens=[],
                    price_paise=22000,
                    prep_minutes=20,
                )
            )
    db_session.commit()


def test_contextual_suggestions_stay_inside_user_city(client, db_session, monkeypatch):
    _seed_two_cities(db_session)
    monkeypatch.setattr(
        "app.recommendations.contextual.fetch_weather_for_location",
        lambda *_a, **_kw: {"available": False, "source": "mock", "condition": None, "temperature_c": None, "mood_note": None, "keywords": []},
    )
    r = client.post(
        "/api/auth/signup",
        json={
            "full_name": "Nagpur User",
            "email": "ngp-ctx@example.com",
            "password": "TestPassword123!",
            "diet": "veg",
            "city": "Nagpur",
            "allergens": [],
            "budget": 500,
        },
    )
    tok = r.json()["access_token"]
    resp = client.get("/api/recommendations/contextual?limit=5", headers={"Authorization": f"Bearer {tok}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["city_matched"] is True
    assert len(data["suggestions"]) == 1
    assert data["suggestions"][0]["city"] == "Nagpur"
    assert "in Nagpur" in data["suggestions"][0]["prompt"]


def test_fast_path_available_and_order_from_zero_tokens(db_session):
    _seed_two_cities(db_session)

    async def _run():
        ex = _StubMCPExecutor(
            {
                "search_restaurants": {
                    "restaurants": [
                        {
                            "id": "R_NGP",
                            "name": "Nagpur Spice Hub",
                            "cuisine": "North Indian",
                            "rating": 4.5,
                            "estimated_delivery_minutes": 25,
                            "is_open": True,
                            "has_vegetarian_options": True,
                            "is_vegetarian_only": False,
                        }
                    ]
                },
                "get_menu": {"dishes": [{"id": "D_R_NGP", "name": "Saoji Paneer"}]},
                "add_to_cart": {"subtotal_paise": 22000, "items": [{"dish_name": "Saoji Paneer"}]},
                "preview_order": {
                    "confirmation_id": "conf-123",
                    "subtotal_paise": 22000,
                    "delivery_fee_paise": 4000,
                    "total_paise": 26000,
                    "estimated_delivery_minutes": 25,
                },
            }
        )

        # 1. "What is available" resolves directly via search_restaurants
        r1 = await try_fast_path(
            db=db_session,
            executor=ex,
            user_message="What is available",
            profile_context={"city": "Nagpur", "diet": "veg"},
            constraints={},
            pending_confirmation_id=None,
        )
        assert r1 is not None
        assert "Nagpur Spice Hub" in r1.reply
        assert ex.calls[0][0] == "search_restaurants"

        # 2. "Order Saoji Paneer from Nagpur Spice Hub in Nagpur" resolves via local RAG + MCP
        r2 = await try_fast_path(
            db=db_session,
            executor=ex,
            user_message="Order Saoji Paneer from Nagpur Spice Hub in Nagpur",
            profile_context={"city": "Nagpur", "diet": "veg"},
            constraints={},
            pending_confirmation_id=None,
        )
        assert r2 is not None
        assert r2.cart_updated is True
        assert r2.new_confirmation_id == "conf-123"
        assert "₹260.00" in r2.reply

        # 3. Complex natural query returns None (falls back to Groq)
        r3 = await try_fast_path(
            db=db_session,
            executor=ex,
            user_message="I want something light for two friends that isn't too spicy",
            profile_context={"city": "Nagpur", "diet": "veg"},
            constraints={},
            pending_confirmation_id=None,
        )
        assert r3 is None

    asyncio.run(_run())

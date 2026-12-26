from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.agent.tool_executor as te_mod
from app.agent.orchestrator import GenieOrchestrator
from app.api.chat import get_orchestrator
from app.intelligence.understanding import understand_message
from app.main import app as fastapi_app
from app.models.commerce import Order, OrderItem
from app.models.restaurant import Dish, Restaurant
from app.models.user import User


# ---------- 50+ Natural-Language Understanding Scenarios ----------
@pytest.mark.parametrize(
    "text,check",
    [
        ("I want spicy vegetarian food under ₹300.", lambda u: u.explicit_constraints["diet"] == "veg" and u.max_budget_paise == 30000 and u.explicit_constraints["spice_preference"] == "spicy"),
        ("I am not vegetarian.", lambda u: "diet" not in u.explicit_constraints),
        ("Under 30 minutes.", lambda u: u.explicit_constraints["max_eta_minutes"] == 30 and u.max_budget_paise is None),
        ("Something like last time.", lambda u: u.references_history is True),
        ("Same as before please", lambda u: u.references_history is True),
        ("Reorder my usual", lambda u: u.references_history is True),
        ("South Indian food in Bengaluru", lambda u: u.cuisine == "South Indian" and u.city == "Bengaluru"),
        ("North Indian dinner in Bangalore", lambda u: u.cuisine == "North Indian" and u.city == "Bengaluru"),
        ("Chinese noodles in Pune", lambda u: u.cuisine == "Chinese" and u.city == "Pune" and "noodles" in u.dish_keywords),
        ("Biryani in Hyderabad under ₹400", lambda u: u.cuisine == "Biryani" and u.city == "Hyderabad" and u.max_budget_paise == 40000),
        ("Desserts in Mumbai", lambda u: u.cuisine == "Desserts" and u.city == "Mumbai"),
        ("Seafood in Chennai", lambda u: u.cuisine == "Seafood" and u.city == "Chennai"),
        ("Healthy salad in Delhi", lambda u: u.cuisine == "Healthy" and u.city == "Delhi" and "salad" in u.dish_keywords),
        ("Chaat in Nagpur", lambda u: u.cuisine == "Chaat" and u.city == "Nagpur"),
        ("Order for 4 people", lambda u: u.people_count == 4),
        ("Dinner for 2 guests", lambda u: u.people_count == 2),
        ("Group of 6 friends", lambda u: u.people_count == 6),
        ("Jain food under 250", lambda u: u.explicit_constraints["diet"] == "jain" and u.max_budget_paise == 25000),
        ("I prefer Jain thali", lambda u: u.explicit_constraints["diet"] == "jain" and "thali" in u.dish_keywords),
        ("Eggetarian fried rice", lambda u: u.explicit_constraints["diet"] == "eggetarian" and "fried rice" in u.dish_keywords),
        ("Non-veg chicken curry", lambda u: u.explicit_constraints["diet"] == "nonveg" and "chicken" in u.dish_keywords),
        ("Not non-veg paneer", lambda u: u.explicit_constraints["diet"] == "veg" and "paneer" in u.dish_keywords),
        ("No peanuts please", lambda u: "peanut" in u.explicit_constraints["allergens"]),
        ("Allergic to tree nuts", lambda u: "tree_nut" in u.explicit_constraints["allergens"]),
        ("Allergic to cashews", lambda u: "tree_nut" in u.explicit_constraints["allergens"]),
        ("Avoid almonds", lambda u: "tree_nut" in u.explicit_constraints["allergens"]),
        ("Avoid walnuts", lambda u: "tree_nut" in u.explicit_constraints["allergens"]),
        ("Except seafood", lambda u: "shellfish" in u.explicit_constraints["allergens"]),
        ("No prawns", lambda u: "shellfish" in u.explicit_constraints["allergens"]),
        ("No shrimp", lambda u: "shellfish" in u.explicit_constraints["allergens"]),
        ("Dairy-free meal", lambda u: "dairy" in u.explicit_constraints["allergens"]),
        ("Lactose intolerant", lambda u: "dairy" in u.explicit_constraints["allergens"]),
        ("Gluten free dosa", lambda u: "gluten" in u.explicit_constraints["allergens"] and "dosa" in u.dish_keywords),
        ("No soy sauce", lambda u: "soy" in u.explicit_constraints["allergens"]),
        ("Without eggs", lambda u: "egg" in u.explicit_constraints["allergens"]),
        ("I don't have a nut allergy", lambda u: "allergens" not in u.explicit_constraints),
        ("I do not have a peanut allergy", lambda u: "allergens" not in u.explicit_constraints),
        ("Nothing too spicy", lambda u: u.explicit_constraints["spice_preference"] == "mild"),
        ("Not spicy please", lambda u: u.explicit_constraints["spice_preference"] == "mild"),
        ("Mild idli", lambda u: u.explicit_constraints["spice_preference"] == "mild" and "idli" in u.dish_keywords),
        ("Spicy manchurian", lambda u: u.explicit_constraints["spice_preference"] == "spicy" and "manchurian" in u.dish_keywords),
        ("Within 20 mins", lambda u: u.explicit_constraints["max_eta_minutes"] == 20 and u.max_budget_paise is None),
        ("In 45 minutes", lambda u: u.explicit_constraints["max_eta_minutes"] == 45 and u.max_budget_paise is None),
        ("Less than 15 minutes", lambda u: u.explicit_constraints["max_eta_minutes"] == 15 and u.max_budget_paise is None),
        ("Under Rs. 180", lambda u: u.max_budget_paise == 18000),
        ("Max INR 500", lambda u: u.max_budget_paise == 50000),
        ("Up to ₹600", lambda u: u.max_budget_paise == 60000),
        ("Budget of 350", lambda u: u.max_budget_paise == 35000),
        ("Pulao and naan", lambda u: "pulao" in u.dish_keywords and "naan" in u.dish_keywords),
        ("Gulab jamun please", lambda u: "gulab jamun" in u.dish_keywords),
        ("Order", lambda u: u.clarification_needed is True and u.clarification_question is not None),
        ("Lunch", lambda u: u.clarification_needed is True),
        ("Surprise me", lambda u: u.clarification_needed is True),
    ],
)
def test_50plus_understanding_scenarios(text: str, check) -> None:
    u = understand_message(text)
    assert check(u), f"Failed on {text!r}: {u.model_dump()}"


# ---------- Restaurant & Dish Recommendations + Safety Hard Filtering ----------
def test_recommendations_exclude_unsafe_and_rank_explainably(
    client: TestClient, db_session: Session
) -> None:
    r_safe = Restaurant(id="R001", name="Safe South", city="Bengaluru", cuisine="South Indian", rating=4.8, is_open=True, price_band=2, lat=12.97, lng=77.59)
    r_nut = Restaurant(id="R002", name="Only Peanut", city="Bengaluru", cuisine="South Indian", rating=5.0, is_open=True, price_band=1, lat=12.97, lng=77.59)
    r_closed = Restaurant(id="R003", name="Closed Place", city="Bengaluru", cuisine="South Indian", rating=4.9, is_open=False, price_band=1)
    r_nonveg = Restaurant(id="R004", name="Only Meat", city="Bengaluru", cuisine="Biryani", rating=4.9, is_open=True, price_band=2)

    d1 = Dish(id="D0001", restaurant_id="R001", name="Spicy Veg Dosa", veg_type="veg", jain_friendly=False, spice_level=5, allergens=[], price_paise=15000, prep_minutes=10, rating=4.6)
    d2 = Dish(id="D0002", restaurant_id="R001", name="Mild Upma", veg_type="veg", jain_friendly=True, spice_level=1, allergens=[], price_paise=12000, prep_minutes=8, rating=4.2)
    d3 = Dish(id="D0003", restaurant_id="R002", name="Peanut Curry", veg_type="veg", jain_friendly=False, allergens=["peanut"], price_paise=10000, prep_minutes=10, rating=4.9)
    d4 = Dish(id="D0004", restaurant_id="R003", name="Closed Dosa", veg_type="veg", jain_friendly=True, allergens=[], price_paise=9000, prep_minutes=5, rating=4.8)
    d5 = Dish(id="D0005", restaurant_id="R004", name="Chicken Biryani", veg_type="nonveg", jain_friendly=False, allergens=[], price_paise=20000, prep_minutes=15, rating=4.9)
    db_session.add_all([r_safe, r_nut, r_closed, r_nonveg, d1, d2, d3, d4, d5])
    db_session.commit()

    tok = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 300},
    ).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}

    # Restaurant recommendation MUST exclude R002 (peanut), R003 (closed), R004 (nonveg)
    rec = client.get(
        "/api/recommendations/restaurants",
        params={"city": "Bengaluru", "cuisine": "South Indian", "user_lat": 12.97, "user_lng": 77.59},
        headers=h,
    )
    assert rec.status_code == 200
    data = rec.json()
    ids = [item["restaurant"]["id"] for item in data["recommendations"]]
    assert ids == ["R001"]
    assert "Recommended because:" in data["recommendations"][0]["explanation"]

    # Dish recommendation respects spice preference
    drec = client.get(
        "/api/recommendations/dishes",
        params={"restaurant_id": "R001", "spice_preference": "spicy"},
        headers=h,
    )
    assert drec.status_code == 200
    assert drec.json()["recommendations"][0]["dish"]["id"] == "D0001"


# ---------- Preference Memory from Real Orders ----------
def test_preference_insights_from_real_orders(client: TestClient, db_session: Session) -> None:
    r = Restaurant(id="R001", name="Fav Hub", city="Bengaluru", cuisine="South Indian", rating=4.7, is_open=True)
    db_session.add(r)
    db_session.commit()

    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    user = db_session.query(User).order_by(User.id.desc()).first()

    for _ in range(2):
        o = Order(user_id=user.id, restaurant_id="R001", status="DELIVERED", subtotal_paise=20000, delivery_fee_paise=4000, total_paise=24000)
        db_session.add(o)
        db_session.flush()
        db_session.add(OrderItem(order_id=o.id, dish_id=None, dish_name="Masala Dosa", unit_price_paise=20000, quantity=1))
    db_session.commit()

    ins = client.get("/api/preferences/insights", headers=h)
    assert ins.status_code == 200
    body = ins.json()
    assert body["evidence_order_count"] == 2
    assert body["top_cuisines"][0]["cuisine"] == "South Indian"
    assert body["favorite_restaurants"][0]["restaurant_id"] == "R001"
    assert body["typical_order_total_paise"] == 24000


# ---------- Duplicate Tool-Call Deduplication + Observability Event ----------
def test_orchestrator_deduplicates_repeated_read_tool_calls(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    tok = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    actual_calls = {"count": 0}

    async def _mock_list(self):
        return [{"type": "function", "function": {"name": "search_restaurants", "parameters": {}}}]

    async def _mock_call(self, name: str, args: dict, req_id: int = 3):
        actual_calls["count"] += 1
        return {"restaurants": [{"id": "R001"}], "count": 1}

    monkeypatch.setattr(te_mod.MCPToolExecutor, "list_tools_for_groq", _mock_list)
    monkeypatch.setattr(te_mod.MCPToolExecutor, "call_tool", _mock_call)

    class _Scripted:
        def __init__(self):
            self.items = [
                SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[
                        SimpleNamespace(id="c1", function=SimpleNamespace(name="search_restaurants", arguments='{"city":"Bengaluru"}')),
                        SimpleNamespace(id="c2", function=SimpleNamespace(name="search_restaurants", arguments='{"city":"Bengaluru"}')),
                    ]))],
                    usage=SimpleNamespace(prompt_tokens=20, completion_tokens=10),
                ),
                SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content="Found R001.", tool_calls=[]))],
                    usage=SimpleNamespace(prompt_tokens=20, completion_tokens=5),
                ),
            ]

        async def __call__(self, **_kw):
            return self.items.pop(0)

    fastapi_app.dependency_overrides[get_orchestrator] = lambda: GenieOrchestrator(
        groq_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=_Scripted())))
    )
    try:
        resp = client.post("/api/chat", json={"message": "Find veg food in Bengaluru under ₹300"}, headers=h)
        assert resp.status_code == 200
        assert actual_calls["count"] == 1  # second identical call was deduplicated!
        assert resp.json()["constraints"]["city"] == "Bengaluru"
    finally:
        fastapi_app.dependency_overrides.pop(get_orchestrator, None)

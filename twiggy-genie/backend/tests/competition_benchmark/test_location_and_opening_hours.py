"""Section 11 — Location, Opening Hours & ETA Consistency Tests (GEO, HOURS, ETA)."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.services.delivery import (
    calculate_delivery_eta,
    is_restaurant_effectively_open,
    is_within_open_hours,
    set_clock_for_tests,
    validate_lat_lng,
)

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize, parse_mcp_tool_body


class TestLocationAndHours:
    def test_GEO001_to_GEO008_coord_validation(self):
        validate_lat_lng(12.97, 77.59)
        validate_lat_lng(None, None)
        for lat, lng in [(-90.1, 0), (90.1, 0), (0, -180.1), (0, 180.1), (float("nan"), 0), (float("inf"), 0)]:
            with pytest.raises(ValueError):
                validate_lat_lng(lat, lng)

    def test_GEO009_GEO010_saved_and_session_coords_mcp(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, city="Bengaluru")
        c.patch("/api/auth/me", json={"lat": 12.97, "lng": 77.59}, headers={"Authorization": f"Bearer {tok}"})
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        _, sr = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "Bengaluru", "limit": 1}))
        assert sr["restaurants"][0]["eta_method"] == "haversine_distance_estimate"
        assert sr["restaurants"][0]["distance_km"] is not None

    def test_HOURS001_to_HOURS011_ist_and_overnight(self):
        # 06:30 UTC == 12:00 IST
        assert is_within_open_hours("10:00-23:00", datetime(2026, 12, 27, 6, 30, tzinfo=timezone.utc)) is True
        assert is_within_open_hours("18:00-02:00", datetime(2026, 12, 27, 6, 30, tzinfo=timezone.utc)) is False
        # Opening boundary 10:00 IST == 04:30 UTC
        assert is_within_open_hours("10:00-23:00", datetime(2026, 12, 27, 4, 30, tzinfo=timezone.utc)) is True
        assert is_within_open_hours("10:00-23:00", datetime(2026, 12, 27, 4, 29, tzinfo=timezone.utc)) is False
        # Closing boundary 23:00 IST == 17:30 UTC
        assert is_within_open_hours("10:00-23:00", datetime(2026, 12, 27, 17, 29, tzinfo=timezone.utc)) is True
        assert is_within_open_hours("10:00-23:00", datetime(2026, 12, 27, 17, 30, tzinfo=timezone.utc)) is False
        # Overnight 18:00-02:00 IST: 23:59 IST (18:29 UTC) and 01:30 IST (20:00 UTC)
        assert is_within_open_hours("18:00-02:00", datetime(2026, 12, 27, 18, 29, tzinfo=timezone.utc)) is True
        assert is_within_open_hours("18:00-02:00", datetime(2026, 12, 27, 20, 0, tzinfo=timezone.utc)) is True
        assert is_within_open_hours("18:00-02:00", datetime(2026, 12, 27, 20, 30, tzinfo=timezone.utc)) is False
        # Invalid format fails CLOSED
        assert is_within_open_hours("bad-hours") is False
        assert is_within_open_hours("25:00-26:00") is False
        # Missing defers to is_open
        assert is_within_open_hours(None) is True
        assert is_restaurant_effectively_open(False, "10:00-23:00") is False

    def test_ETA001_to_ETA010_shared_service_consistency(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, city="Bengaluru")
        sid = mcp_initialize(c, tok).headers["mcp-session-id"]
        lst = c.get("/api/restaurants?city=Bengaluru&limit=20&user_lat=12.97&user_lng=77.59").json()["items"]
        r001_list = next(r for r in lst if r["id"] == "R001")
        r001_det = c.get("/api/restaurants/R001?user_lat=12.97&user_lng=77.59").json()
        _, mcp = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "search_restaurants", {"city": "Bengaluru", "limit": 20, "user_lat": 12.97, "user_lng": 77.59}))
        r001_mcp = next(r for r in mcp["restaurants"] if r["id"] == "R001")
        assert r001_list["delivery_estimate"]["estimated_delivery_minutes"] == r001_det["delivery_estimate"]["estimated_delivery_minutes"] == r001_mcp["estimated_delivery_minutes"]
        assert r001_det["delivery_estimate"]["is_estimate"] is True
        assert r001_mcp["eta_is_simulated"] is True
        assert calculate_delivery_eta(0, 12.97, 77.59, 12.97, 77.59).estimated_delivery_minutes >= 1

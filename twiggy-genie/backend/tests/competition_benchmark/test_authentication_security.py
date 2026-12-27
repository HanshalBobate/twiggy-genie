"""Section 3 — Authentication & User Isolation Tests (AUTH001-AUTH043)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.auth.security import hash_token
from app.config import settings
from app.models.user import AuthToken, User
from app.api import eval as eval_api

from .conftest import make_eval_token, mcp_call_raw, mcp_initialize, parse_mcp_tool_body


def _signup(client, email: str, password: str = "StrongPass123!", **extra):
    payload = {"email": email, "password": password, "full_name": "Test User", **extra}
    return client.post("/api/auth/signup", json=payload)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestAuthSecurity:
    def test_AUTH001_successful_signup(self, isolated_env):
        r = _signup(isolated_env["client"], "auth001@example.com")
        assert r.status_code == 201
        assert r.json()["access_token"]
        assert r.json()["token_type"] == "bearer"

    def test_AUTH002_duplicate_email_signup(self, isolated_env):
        c = isolated_env["client"]
        assert _signup(c, "dup@example.com").status_code == 201
        assert _signup(c, "DUP@example.com").status_code == 409

    def test_AUTH003_invalid_email_rejected(self, isolated_env):
        """Expect email format validation (currently SignupRequest uses plain str)."""
        r = _signup(isolated_env["client"], "not-an-email")
        assert r.status_code == 422, f"Invalid email accepted with HTTP {r.status_code}: {r.text}"

    def test_AUTH004_missing_password(self, isolated_env):
        r = isolated_env["client"].post("/api/auth/signup", json={"email": "nopw@example.com"})
        assert r.status_code == 422

    def test_AUTH005_weak_password_rejected(self, isolated_env):
        r = _signup(isolated_env["client"], "weak@example.com", password="123")
        assert r.status_code == 422

    def test_AUTH006_successful_login(self, isolated_env):
        c = isolated_env["client"]
        _signup(c, "login@example.com", "CorrectHorse99!")
        r = c.post("/api/auth/login", json={"email": "login@example.com", "password": "CorrectHorse99!"})
        assert r.status_code == 200
        assert r.json()["access_token"]

    def test_AUTH007_incorrect_password(self, isolated_env):
        c = isolated_env["client"]
        _signup(c, "wrongpw@example.com", "CorrectHorse99!")
        r = c.post("/api/auth/login", json={"email": "wrongpw@example.com", "password": "WrongPassword!"})
        assert r.status_code == 401

    def test_AUTH008_unknown_email(self, isolated_env):
        r = isolated_env["client"].post("/api/auth/login", json={"email": "ghost@example.com", "password": "Password123!"})
        assert r.status_code == 401

    def test_AUTH009_password_not_plaintext(self, isolated_env):
        c = isolated_env["client"]
        _signup(c, "hash@example.com", "MySecretPass123!")
        with isolated_env["session_factory"]() as db:
            u = db.scalar(select(User).where(User.email == "hash@example.com"))
            assert u is not None
            assert "MySecretPass123!" not in u.password_hash
            assert u.password_hash.startswith("$argon2")

    def test_AUTH010_password_not_in_profile(self, isolated_env):
        c = isolated_env["client"]
        tok = _signup(c, "prof@example.com", "MySecretPass123!").json()["access_token"]
        me = c.get("/api/auth/me", headers=_auth(tok))
        assert me.status_code == 200
        assert "password" not in me.text.lower()
        assert "password_hash" not in me.json()

    def test_AUTH011_valid_authenticated_request(self, isolated_env):
        c = isolated_env["client"]
        tok = _signup(c, "ok@example.com").json()["access_token"]
        assert c.get("/api/auth/me", headers=_auth(tok)).status_code == 200

    def test_AUTH012_missing_bearer_token(self, isolated_env):
        assert isolated_env["client"].get("/api/auth/me").status_code == 401

    def test_AUTH013_invalid_bearer_token(self, isolated_env):
        assert isolated_env["client"].get("/api/auth/me", headers=_auth("bogus-token")).status_code == 401

    def test_AUTH014_malformed_bearer_token(self, isolated_env):
        assert isolated_env["client"].get("/api/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401

    def test_AUTH015_expired_token(self, isolated_env):
        c = isolated_env["client"]
        tok = _signup(c, "exp@example.com").json()["access_token"]
        with isolated_env["session_factory"]() as db:
            row = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(tok)))
            row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
            db.commit()
        assert c.get("/api/auth/me", headers=_auth(tok)).status_code == 401

    def test_AUTH016_inactive_user_token_rejected(self, isolated_env):
        c = isolated_env["client"]
        tok = _signup(c, "inactive@example.com").json()["access_token"]
        with isolated_env["session_factory"]() as db:
            u = db.scalar(select(User).where(User.email == "inactive@example.com"))
            u.is_active = False
            db.commit()
        assert c.get("/api/auth/me", headers=_auth(tok)).status_code == 401

    def test_AUTH017_tampered_token_rejected(self, isolated_env):
        c = isolated_env["client"]
        tok = _signup(c, "sig@example.com").json()["access_token"]
        tampered = tok[:-2] + ("AA" if tok[-2:] != "AA" else "BB")
        assert c.get("/api/auth/me", headers=_auth(tampered)).status_code == 401

    def test_AUTH018_to_AUTH022_cross_user_isolation(self, isolated_env):
        c = isolated_env["client"]
        tok_a = _signup(c, "a@example.com", city="Bengaluru").json()["access_token"]
        tok_b = _signup(c, "b@example.com", city="Mumbai").json()["access_token"]
        me_a = c.get("/api/auth/me", headers=_auth(tok_a)).json()
        me_b = c.get("/api/auth/me", headers=_auth(tok_b)).json()
        assert me_a["id"] != me_b["id"]

        # A adds item & places order
        assert c.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=_auth(tok_a)).status_code == 200
        # AUTH019: B sees empty cart
        assert c.get("/api/cart", headers=_auth(tok_b)).json()["items"] == []
        prev = c.post("/api/orders/preview", headers=_auth(tok_a)).json()
        oid = c.post("/api/orders/place", json={"confirmation_id": prev["confirmation_id"]}, headers=_auth(tok_a)).json()["id"]
        # AUTH020: B cannot view A's order
        assert c.get(f"/api/orders/{oid}", headers=_auth(tok_b)).status_code == 404
        # AUTH021: B cannot cancel A's order
        assert c.post(f"/api/orders/{oid}/cancel", headers=_auth(tok_b)).status_code == 404
        # AUTH022: B cannot track A's order
        assert c.get(f"/api/orders/{oid}/track", headers=_auth(tok_b)).status_code == 404

    def test_AUTH023_to_AUTH026_profile_patch_safety(self, isolated_env):
        c = isolated_env["client"]
        tok_a = _signup(c, "pa@example.com", city="Bengaluru", budget=500).json()["access_token"]
        tok_b = _signup(c, "pb@example.com", city="Delhi", budget=600).json()["access_token"]

        # AUTH024: permitted update
        r = c.patch("/api/auth/me", json={"full_name": "Updated A", "city": "Pune"}, headers=_auth(tok_a))
        assert r.status_code == 200
        assert r.json()["full_name"] == "Updated A"
        assert r.json()["profile"]["city"] == "Pune"

        # AUTH025: cannot overwrite privileged fields (is_admin, id, is_active)
        orig_id = r.json()["id"]
        r2 = c.patch(
            "/api/auth/me",
            json={"is_admin": True, "is_active": False, "id": 99999, "user_id": 99999},
            headers=_auth(tok_a),
        )
        assert r2.status_code == 200
        with isolated_env["session_factory"]() as db:
            ua = db.get(User, orig_id)
            assert ua.is_admin is False
            assert ua.is_active is True

        # AUTH026: B unchanged
        mb = c.get("/api/auth/me", headers=_auth(tok_b)).json()
        assert mb["profile"]["city"] == "Delhi"

    def test_AUTH027_to_AUTH032_profile_persistence_and_coords(self, isolated_env):
        c = isolated_env["client"]
        tok = _signup(
            c,
            "persist@example.com",
            city="Chennai",
            diet="jain",
            allergens=["peanut", "dairy"],
            budget=750,
            address="12 MG Road",
            lat=13.08,
            lng=80.27,
        ).json()["access_token"]
        prof = c.get("/api/auth/me", headers=_auth(tok)).json()["profile"]
        assert prof["city"] == "Chennai"
        assert prof["diet"] == "jain"
        assert prof["allergens"] == ["peanut", "dairy"]
        assert prof["budget_paise"] == 75000
        assert prof["address"] == "12 MG Road"
        assert prof["lat"] == 13.08 and prof["lng"] == 80.27

        # AUTH032: invalid coordinates rejected
        assert c.patch("/api/auth/me", json={"lat": 91.0}, headers=_auth(tok)).status_code == 422
        assert c.patch("/api/auth/me", json={"lng": -181.0}, headers=_auth(tok)).status_code == 422

    def test_AUTH033_to_AUTH038_eval_token_validation(self, isolated_env):
        c = isolated_env["client"]
        # AUTH033 valid
        r = c.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})
        assert r.status_code == 201 and "token" in r.json()
        # AUTH034 invalid diet
        assert c.post("/api/eval/token", json={"diet": "keto"}).status_code == 422
        # AUTH035 missing fields
        assert c.post("/api/eval/token", json={}).status_code == 422
        # AUTH036 invalid allergen types
        assert c.post("/api/eval/token", json={"diet": "veg", "allergens": [123]}).status_code == 422
        # AUTH037 invalid budget
        assert c.post("/api/eval/token", json={"diet": "veg", "budget": -10}).status_code == 422
        # AUTH038 missing city (optional in EvalTokenRequest — returns 201)
        assert c.post("/api/eval/token", json={"diet": "veg"}).status_code == 201

    def test_AUTH039_AUTH040_eval_token_works_rest_and_mcp(self, isolated_env):
        c = isolated_env["client"]
        tok = make_eval_token(c, diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
        assert c.get("/api/auth/me", headers=_auth(tok)).status_code == 200
        init_r = mcp_initialize(c, tok)
        assert init_r.status_code == 200
        sid = init_r.headers["mcp-session-id"]
        is_err, body = parse_mcp_tool_body(mcp_call_raw(c, tok, sid, "view_cart", {}))
        assert not is_err and "items" in body

    def test_AUTH041_eval_token_rate_limiting(self, isolated_env, monkeypatch):
        c = isolated_env["client"]
        eval_api._RATE_BUCKETS.clear()
        monkeypatch.setattr(settings, "eval_token_rate_limit_per_minute", 3)
        codes = [c.post("/api/eval/token", json={"diet": "veg"}).status_code for _ in range(4)]
        eval_api._RATE_BUCKETS.clear()
        assert codes[:3] == [201, 201, 201]
        assert codes[3] == 429

    def test_AUTH042_AUTH043_auth_errors_no_secrets_consistent_codes(self, isolated_env):
        c = isolated_env["client"]
        r1 = c.get("/api/auth/me")
        r2 = c.get("/api/auth/me", headers=_auth("secret-value-xyz"))
        assert r1.status_code == r2.status_code == 401
        assert "secret-value-xyz" not in r2.text
        assert settings.secret_key not in r2.text

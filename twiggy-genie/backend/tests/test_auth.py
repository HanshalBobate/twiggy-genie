from fastapi.testclient import TestClient


def test_signup_login_and_me(client: TestClient) -> None:
    signup_resp = client.post(
        "/api/auth/signup",
        json={
            "email": "alice@example.com",
            "password": "strongpassword123",
            "full_name": "Alice",
            "diet": "veg",
            "allergens": ["peanuts"],
            "city": "Bengaluru",
            "budget": 500,
        },
    )
    assert signup_resp.status_code == 201
    token = signup_resp.json()["access_token"]
    assert token

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["email"] == "alice@example.com"
    assert me_data["profile"]["diet"] == "veg"
    assert me_data["profile"]["allergens"] == ["peanuts"]
    assert me_data["profile"]["budget_paise"] == 50000

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "strongpassword123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["access_token"]


def test_invalid_credentials_and_missing_token(client: TestClient) -> None:
    resp = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "wrong"},
    )
    assert resp.status_code == 401

    me_resp = client.get("/api/auth/me")
    assert me_resp.status_code == 401

    bad_token_resp = client.get(
        "/api/auth/me", headers={"Authorization": "Bearer invalid-token"}
    )
    assert bad_token_resp.status_code == 401


def test_eval_token_endpoint_creates_fresh_users_and_tokens(client: TestClient) -> None:
    payload = {
        "diet": "veg",
        "allergens": ["peanuts"],
        "city": "Nagpur",
        "budget": 500,
    }
    resp1 = client.post("/api/eval/token", json=payload)
    resp2 = client.post("/api/eval/token", json=payload)

    assert resp1.status_code == 201
    assert resp2.status_code == 201

    token1 = resp1.json()["token"]
    token2 = resp2.json()["token"]
    assert token1 and token2
    assert token1 != token2

    me1 = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token1}"})
    me2 = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token2}"})
    assert me1.status_code == 200
    assert me2.status_code == 200
    assert me1.json()["id"] != me2.json()["id"]
    assert me1.json()["profile"]["city"] == "Nagpur"

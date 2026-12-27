from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from app.api.voice import MAX_AUDIO_BYTES
from app.config import Settings


def _signup_and_headers(client, email: str = "voice@example.com") -> dict[str, str]:
    resp = client.post(
        "/api/auth/signup",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Voice Tester",
            "city": "Pune",
            "diet": "veg",
            "allergens": [],
            "default_budget_paise": 50000,
        },
    )
    assert resp.status_code in (200, 201), resp.text
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert login.status_code == 200, login.text
    data = login.json()
    token = data.get("access_token") or data.get("token")
    return {"Authorization": f"Bearer {token}"}


def test_voice_transcribe_requires_auth(client):
    resp = client.post(
        "/api/voice/transcribe",
        files={"audio": ("clip.webm", b"fake-audio-bytes", "audio/webm")},
    )
    assert resp.status_code == 401


def test_voice_transcribe_rejects_empty_audio(client):
    headers = _signup_and_headers(client, "voice-empty@example.com")
    with patch.object(Settings, "get_groq_api_keys", return_value=["test-key-1"]):
        resp = client.post(
            "/api/voice/transcribe",
            headers=headers,
            files={"audio": ("clip.webm", b"", "audio/webm")},
        )
    assert resp.status_code == 400


def test_voice_transcribe_rejects_oversized_audio(client):
    headers = _signup_and_headers(client, "voice-big@example.com")
    with patch.object(Settings, "get_groq_api_keys", return_value=["test-key-1"]):
        resp = client.post(
            "/api/voice/transcribe",
            headers=headers,
            files={"audio": ("clip.webm", b"a" * (MAX_AUDIO_BYTES + 1), "audio/webm")},
        )
    assert resp.status_code == 413


def test_voice_transcribe_returns_text_via_groq_pool(client):
    headers = _signup_and_headers(client, "voice-ok@example.com")
    fake_pool = SimpleNamespace(
        create_audio_transcription=AsyncMock(
            return_value=(SimpleNamespace(text="Order paneer tikka under 300"), 1, 0)
        )
    )
    with (
        patch.object(Settings, "get_groq_api_keys", return_value=["test-key-1"]),
        patch("app.api.voice.get_global_groq_pool", return_value=fake_pool),
    ):
        resp = client.post(
            "/api/voice/transcribe",
            headers=headers,
            data={"language": "en"},
            files={"audio": ("voice.webm", b"RIFFfakewebm", "audio/webm")},
        )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["text"] == "Order paneer tikka under 300"
    assert data["language"] == "en"
    assert data["key_slot"] == 1
    assert data["failovers"] == 0
    fake_pool.create_audio_transcription.assert_awaited_once()

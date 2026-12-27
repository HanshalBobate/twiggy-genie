"""Section 16/18 — Frontend BFF Proxy & Security Static Integration Checks."""
from __future__ import annotations

from .conftest import PROJ_ROOT


class TestFrontendIntegrationStatic:
    def test_bff_proxy_allowlist_and_traversal_guards(self):
        proxy = (PROJ_ROOT / "frontend" / "src" / "app" / "api" / "proxy" / "[...path]" / "route.ts").read_text(encoding="utf-8")
        assert "ALLOWED_PREFIXES" in proxy
        assert '".."' in proxy
        assert 'includes("\\\\")' in proxy
        assert '"eval"' not in proxy
        assert '"auth/login"' not in proxy

    def test_bff_auth_cookies_httponly_samesite_secure(self):
        login_rt = (PROJ_ROOT / "frontend" / "src" / "app" / "api" / "auth" / "login" / "route.ts").read_text(encoding="utf-8")
        signup_rt = (PROJ_ROOT / "frontend" / "src" / "app" / "api" / "auth" / "signup" / "route.ts").read_text(encoding="utf-8")
        for src in (login_rt, signup_rt):
            assert "httpOnly: true" in src
            assert 'sameSite: "lax"' in src
            assert "secure: isSecure" in src

    def test_order_detail_cancel_surfaces_errors(self):
        """Checks whether order cancellation displays an error to the user when HTTP fails."""
        src = (PROJ_ROOT / "frontend" / "src" / "app" / "orders" / "[id]" / "page.tsx").read_text(encoding="utf-8")
        cancel_fn = src.split("async function handleCancel")[1].split("return (")[0]
        assert "else" in cancel_fn or "setError" in cancel_fn, "handleCancel() silently swallows failed cancel responses!"

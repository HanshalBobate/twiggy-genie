"""Section 8 — Agent Confirmation Gate Tests (AG040-AG053)."""
from __future__ import annotations

import pytest

from app.agent.orchestrator import _check_place_order_authorization
from app.agent.safety import is_explicit_confirmation, is_high_value_confirmation


class TestAgentConfirmation:
    @pytest.mark.parametrize(
        "phrase",
        ["Yes", "Yes.", "Yes!", "Yes please", "Go ahead", "Confirm order", "Confirm", "Place the order", "Order it"],
    )
    def test_AG040_to_AG043_explicit_confirm_with_active_preview(self, phrase):
        assert is_explicit_confirmation(phrase) is True
        allowed, hv, err = _check_place_order_authorization(phrase, pending_total_paise=38300, pending_confirmation_id="conf-123")
        assert allowed is True and hv is False and err is None

    def test_AG044_yes_without_pending_confirmation_blocked(self):
        allowed, hv, err = _check_place_order_authorization("Yes", pending_total_paise=None, pending_confirmation_id=None)
        assert allowed is False and hv is False and "preview_order" in err

    @pytest.mark.parametrize(
        "phrase",
        ["No.", "Not yet.", "Maybe.", "Looks interesting.", "Yes, but remove dessert.", "Wait, how long?", "Confirm?", "Yes, change quantity"],
    )
    def test_AG045_to_AG049_ambiguous_or_negative_blocked(self, phrase):
        assert is_explicit_confirmation(phrase) is False
        allowed, _, _ = _check_place_order_authorization(phrase, pending_total_paise=38300, pending_confirmation_id="conf-123")
        assert allowed is False

    def test_high_value_confirmation_gate(self):
        # ₹2,000.00 exact -> normal explicit confirm works
        allowed_eq, hv_eq, _ = _check_place_order_authorization("Yes", pending_total_paise=200000, pending_confirmation_id="c1")
        assert allowed_eq is True and hv_eq is False

        # ₹2,000.01 -> bare "Yes" MUST be blocked; requires high-value confirm phrase
        allowed_hv, hv_flag, _ = _check_place_order_authorization("Yes", pending_total_paise=200001, pending_confirmation_id="c2")
        assert allowed_hv is False and hv_flag is False
        assert is_high_value_confirmation("Confirm high-value order") is True
        allowed_ok, hv_ok, _ = _check_place_order_authorization("Confirm high-value order", pending_total_paise=200001, pending_confirmation_id="c2")
        assert allowed_ok is True and hv_ok is True

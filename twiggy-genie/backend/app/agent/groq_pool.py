"""Thread-safe Groq API key pool with automatic failover and per-key cooldowns.

Never logs or exposes raw API keys — slots are identified only by 1-based index
and a truncated SHA-256 fingerprint internally.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import random
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncGroq,
    AuthenticationError,
    BadRequestError,
    InternalServerError,
    PermissionDeniedError,
    RateLimitError,
)

logger = logging.getLogger(__name__)

_KEY_SPLIT_RE = re.compile(r"[,;\r\n]+")


def parse_api_keys(*raw_values: str) -> list[str]:
    """Parse one or more single/comma/semicolon/newline-separated key strings.

    Preserves order, trims whitespace/quotes, skips blanks, and deduplicates.
    """
    seen: set[str] = set()
    keys: list[str] = []
    for raw in raw_values:
        if not raw:
            continue
        for token in _KEY_SPLIT_RE.split(raw):
            key = token.strip().strip('"').strip("'").strip()
            if key and key not in seen:
                seen.add(key)
                keys.append(key)
    return keys


def _key_fingerprint(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]


def _extract_retry_after(exc: BaseException) -> float | None:
    resp = getattr(exc, "response", None)
    if resp is None:
        return None
    raw = resp.headers.get("retry-after")
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _is_failover_error(exc: BaseException) -> bool:
    if isinstance(
        exc,
        (
            RateLimitError,
            AuthenticationError,
            PermissionDeniedError,
            APIConnectionError,
            APITimeoutError,
            InternalServerError,
        ),
    ):
        return True
    if isinstance(exc, APIStatusError) and exc.status_code in {401, 403, 408, 429, 500, 502, 503, 504}:
        return True
    return False


class GroqKeyPool:
    """Manages multiple Groq API keys with automatic cooldown-aware failover."""

    def __init__(
        self,
        api_keys: list[str],
        *,
        timeout_seconds: float = 30.0,
        default_cooldown_seconds: float = 900.0,
        client_factory: Callable[[str, float], AsyncGroq] | None = None,
    ) -> None:
        self._keys = list(api_keys)
        self._timeout_seconds = timeout_seconds
        self._default_cooldown_seconds = max(10.0, default_cooldown_seconds)
        self._client_factory = client_factory or (
            lambda key, timeout: AsyncGroq(api_key=key, timeout=timeout)
        )
        self._lock = threading.Lock()
        self._cooldown_until: dict[str, float] = {}
        self._clients: dict[str, AsyncGroq] = {}
        self._active_index: int = 0

    def __len__(self) -> int:
        return len(self._keys)

    def _get_client(self, api_key: str) -> AsyncGroq:
        fp = _key_fingerprint(api_key)
        with self._lock:
            client = self._clients.get(fp)
            if client is None:
                client = self._client_factory(api_key, self._timeout_seconds)
                self._clients[fp] = client
            return client

    def _cooldown_remaining(self, api_key: str, now: float) -> float:
        fp = _key_fingerprint(api_key)
        until = self._cooldown_until.get(fp, 0.0)
        return max(0.0, until - now)

    def mark_cooldown(self, api_key: str, seconds: float) -> None:
        fp = _key_fingerprint(api_key)
        until = time.monotonic() + max(0.0, seconds)
        with self._lock:
            self._cooldown_until[fp] = max(self._cooldown_until.get(fp, 0.0), until)

    def mark_healthy(self, slot_index: int, api_key: str) -> None:
        fp = _key_fingerprint(api_key)
        with self._lock:
            self._cooldown_until.pop(fp, None)
            self._active_index = slot_index

    def _candidate_order(self) -> list[tuple[int, str]]:
        """Return ready keys first (starting at active slot), then earliest-expiring cooldown keys."""
        if not self._keys:
            return []
        now = time.monotonic()
        with self._lock:
            start = self._active_index % len(self._keys)
            ordered = [
                ((start + offset) % len(self._keys), self._keys[(start + offset) % len(self._keys)])
                for offset in range(len(self._keys))
            ]
            ready = [item for item in ordered if self._cooldown_remaining(item[1], now) <= 0.0]
            if ready:
                return ready
            # All keys are currently cooling down: try the one closest to expiry? Only if none ready,
            # still return the single soonest-expiring key so callers can recover after quota reset
            # without wasting calls on every dead key.
            soonest = min(ordered, key=lambda item: self._cooldown_remaining(item[1], now))
            return [soonest]

    def _compute_cooldown_seconds(self, exc: BaseException) -> float:
        if isinstance(exc, (AuthenticationError, PermissionDeniedError)):
            return max(self._default_cooldown_seconds, 3600.0)
        if isinstance(exc, RateLimitError):
            retry_after = _extract_retry_after(exc)
            if retry_after is not None and retry_after > 10.0:
                return min(max(retry_after, 60.0), 86400.0)
            if retry_after is not None:
                return max(retry_after, 5.0)
            return min(self._default_cooldown_seconds, 60.0)
        if isinstance(exc, (APIConnectionError, APITimeoutError, InternalServerError)):
            return 30.0
        if isinstance(exc, APIStatusError):
            if exc.status_code in {401, 403}:
                return max(self._default_cooldown_seconds, 3600.0)
            if exc.status_code == 429:
                retry_after = _extract_retry_after(exc)
                if retry_after is not None and retry_after > 10.0:
                    return min(max(retry_after, 60.0), 86400.0)
                return min(self._default_cooldown_seconds, 60.0)
            return 30.0
        return 0.0

    def status_summary(self) -> dict[str, Any]:
        """Safe non-secret status summary for observability/diagnostics."""
        now = time.monotonic()
        with self._lock:
            cooling = sum(1 for k in self._keys if self._cooldown_remaining(k, now) > 0.0)
            total = len(self._keys)
            return {
                "total_keys": total,
                "ready_keys": total - cooling,
                "cooling_down_keys": cooling,
                "active_slot": (self._active_index % total) + 1 if total else 0,
            }

    async def create_chat_completion(
        self,
        *,
        max_retries: int = 3,
        on_failover: Callable[[dict[str, Any]], None] | None = None,
        **kwargs: Any,
    ) -> tuple[Any, int, int]:
        """Execute chat.completions.create with automatic key failover & retry.

        Returns (response, used_slot_1_based, failover_count).
        """
        if not self._keys:
            raise RuntimeError("GROQ_API_KEY or GROQ_API_KEYS is not configured.")

        candidates = self._candidate_order()
        total_keys = len(self._keys)
        last_exc: BaseException | None = None
        failovers = 0

        for pos, (slot_idx, api_key) in enumerate(candidates):
            has_more_candidates = pos + 1 < len(candidates)
            client = self._get_client(api_key)
            current_kwargs = dict(kwargs)
            tool_json_retries_left = 2
            rl_attempts = 0

            while True:
                try:
                    resp = await client.chat.completions.create(**current_kwargs)
                    self.mark_healthy(slot_idx, api_key)
                    return resp, slot_idx + 1, failovers
                except BadRequestError as exc:
                    body_text = str(exc)
                    if "tool_use_failed" in body_text and tool_json_retries_left > 0:
                        tool_json_retries_left -= 1
                        logger.warning(
                            "Groq key slot %d/%d returned 400 tool_use_failed; retrying with strict JSON hint (%d left)",
                            slot_idx + 1,
                            total_keys,
                            tool_json_retries_left,
                        )
                        msgs = list(current_kwargs.get("messages") or [])
                        msgs.append(
                            {
                                "role": "system",
                                "content": (
                                    "Your previous tool call failed JSON validation. "
                                    "Emit strictly valid JSON arguments matching the exact tool schema "
                                    "(numbers unquoted, no trailing commas or stray quotes)."
                                ),
                            }
                        )
                        current_kwargs["messages"] = msgs
                        current_kwargs["temperature"] = 0.0
                        continue
                    raise
                except Exception as exc:
                    if not _is_failover_error(exc):
                        raise
                    last_exc = exc

                    # Short transient 429 on the last/only candidate: do bounded retry in place
                    if isinstance(exc, RateLimitError) and not has_more_candidates:
                        retry_after = _extract_retry_after(exc)
                        if (retry_after is None or retry_after <= 10.0) and rl_attempts < max(0, max_retries):
                            rl_attempts += 1
                            delay = (
                                retry_after
                                if retry_after is not None
                                else min(8.0, (2 ** (rl_attempts - 1)) * 0.8 + random.uniform(0.1, 0.4))
                            )
                            logger.warning(
                                "Groq 429 on slot %d/%d (no other ready key); retrying in %.2fs (attempt %d/%d)",
                                slot_idx + 1,
                                total_keys,
                                delay,
                                rl_attempts,
                                max_retries,
                            )
                            await asyncio.sleep(delay)
                            continue

                    cooldown = self._compute_cooldown_seconds(exc)
                    if cooldown > 0:
                        self.mark_cooldown(api_key, cooldown)

                    err_name = type(exc).__name__
                    if has_more_candidates:
                        failovers += 1
                        next_slot = candidates[pos + 1][0] + 1
                        logger.warning(
                            "Groq key slot %d/%d failed (%s); cooling down %.0fs and failing over to slot %d/%d",
                            slot_idx + 1,
                            total_keys,
                            err_name,
                            cooldown,
                            next_slot,
                            total_keys,
                        )
                        if on_failover is not None:
                            on_failover(
                                {
                                    "failed_slot": slot_idx + 1,
                                    "next_slot": next_slot,
                                    "total_keys": total_keys,
                                    "error_type": err_name,
                                    "cooldown_seconds": round(cooldown, 1),
                                }
                            )
                    else:
                        logger.warning(
                            "Groq key slot %d/%d failed (%s); cooling down %.0fs (no remaining keys to try)",
                            slot_idx + 1,
                            total_keys,
                            err_name,
                            cooldown,
                        )
                    break

        assert last_exc is not None
        raise last_exc

    async def create_audio_transcription(
        self,
        *,
        file_tuple: tuple[str, bytes, str],
        model: str = "whisper-large-v3-turbo",
        language: str | None = None,
        prompt: str | None = None,
    ) -> tuple[Any, int, int]:
        """Execute audio.transcriptions.create with automatic key failover.

        Returns (response, used_slot_1_based, failover_count).
        """
        if not self._keys:
            raise RuntimeError("GROQ_API_KEY or GROQ_API_KEYS is not configured.")

        candidates = self._candidate_order()
        total_keys = len(self._keys)
        last_exc: BaseException | None = None
        failovers = 0

        for pos, (slot_idx, api_key) in enumerate(candidates):
            has_more_candidates = pos + 1 < len(candidates)
            client = self._get_client(api_key)
            kwargs: dict[str, Any] = {
                "file": file_tuple,
                "model": model,
                "response_format": "json",
                "temperature": 0.0,
            }
            if language:
                kwargs["language"] = language
            if prompt:
                kwargs["prompt"] = prompt

            try:
                resp = await client.audio.transcriptions.create(**kwargs)
                self.mark_healthy(slot_idx, api_key)
                return resp, slot_idx + 1, failovers
            except Exception as exc:
                if not _is_failover_error(exc):
                    raise
                last_exc = exc
                cooldown = self._compute_cooldown_seconds(exc)
                if cooldown > 0:
                    self.mark_cooldown(api_key, cooldown)
                err_name = type(exc).__name__
                if has_more_candidates:
                    failovers += 1
                    logger.warning(
                        "Groq Whisper slot %d/%d failed (%s); cooling down %.0fs and failing over",
                        slot_idx + 1,
                        total_keys,
                        err_name,
                        cooldown,
                    )
                else:
                    logger.warning(
                        "Groq Whisper slot %d/%d failed (%s); no remaining keys to try",
                        slot_idx + 1,
                        total_keys,
                        err_name,
                    )

        assert last_exc is not None
        raise last_exc


_POOL_LOCK = threading.Lock()
_GLOBAL_POOL: GroqKeyPool | None = None
_GLOBAL_POOL_SIG: tuple[tuple[str, ...], float, float] | None = None


def get_global_groq_pool(
    api_keys: list[str],
    *,
    timeout_seconds: float,
    cooldown_seconds: float,
) -> GroqKeyPool:
    """Return a shared GroqKeyPool keyed by current settings signature."""
    global _GLOBAL_POOL, _GLOBAL_POOL_SIG
    sig = (tuple(api_keys), float(timeout_seconds), float(cooldown_seconds))
    with _POOL_LOCK:
        if _GLOBAL_POOL is None or _GLOBAL_POOL_SIG != sig:
            _GLOBAL_POOL = GroqKeyPool(
                api_keys,
                timeout_seconds=timeout_seconds,
                default_cooldown_seconds=cooldown_seconds,
            )
            _GLOBAL_POOL_SIG = sig
        return _GLOBAL_POOL

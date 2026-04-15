import asyncio
import logging
import os
import time

import google.generativeai as genai

logger = logging.getLogger(__name__)


class ApiKeyManager:
    _instance = None
    _lock = asyncio.Lock()

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(ApiKeyManager, cls).__new__(cls)
            cls._instance._init_manager()
        return cls._instance

    def _init_manager(self):
        self.keys = []

        # Load GEMINI_API_KEY
        val = os.getenv("GEMINI_API_KEY")
        if val:
            self.keys.append(val)

        # Load GEMINI_API_KEY_2 up to 100
        for i in range(2, 100):
            val = os.getenv(f"GEMINI_API_KEY_{i}")
            if val:
                self.keys.append(val)

        self.cooldown_period = 60.0  # seconds
        self.key_status = {key: 0.0 for key in self.keys}
        self.current_idx = 0
        self.active_key = None

        if not self.keys:
            logger.warning("No GEMINI_API_KEYs found in environment!")
        else:
            self.active_key = self.keys[self.current_idx]
            genai.configure(api_key=self.active_key)
            logger.info(
                f"Initialized ApiKeyManager with {len(self.keys)} keys. Active key starts with {self.active_key[:5]}..."
            )

    async def get_active_key(self) -> str:
        """Get the currently active API key, rotating if necessary."""
        if not self.keys:
            return ""

        async with self._lock:
            now = time.time()
            # If current active key is out of cooldown, keep using it
            if self.active_key and self.key_status.get(self.active_key, 0.0) <= now:
                return self.active_key

            return self._advance_key(now)

    async def mark_exhausted(self, key: str):
        """Mark a specific key as exhausted (rate-limited) and apply full cooldown."""
        if not self.keys:
            return

        async with self._lock:
            now = time.time()
            self.key_status[key] = now + self.cooldown_period
            logger.warning(
                f"API Key {key[:5]}... hit rate limit! Cooldown applied for {self.cooldown_period}s."
            )

            # If the exhausted key is still the active one, advance immediately
            if self.active_key == key:
                self._advance_key(now)

    def _advance_key(self, now: float) -> str:
        """Find the next available key that isn't in cooldown. Assumes lock is held."""
        for _ in range(len(self.keys)):
            self.current_idx = (self.current_idx + 1) % len(self.keys)
            candidate = self.keys[self.current_idx]
            if self.key_status[candidate] <= now:
                self.active_key = candidate
                genai.configure(api_key=candidate)
                logger.info(
                    f"Rotated to next valid API key starting with {candidate[:5]}..."
                )
                return candidate

        # If all keys are in cooldown, we just pick the next one round-robin
        self.current_idx = (self.current_idx + 1) % len(self.keys)
        candidate = self.keys[self.current_idx]
        self.active_key = candidate
        genai.configure(api_key=candidate)
        logger.warning(
            f"All API keys are in cooldown! Forcing next key {candidate[:5]}..."
        )
        return candidate

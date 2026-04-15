import asyncio

import pytest

from core.services.api_key_manager import ApiKeyManager


@pytest.fixture(autouse=True)
def reset_api_key_manager():
    # Reset singleton instance
    ApiKeyManager._instance = None
    yield
    ApiKeyManager._instance = None


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    for i in range(2, 100):
        monkeypatch.delenv(f"GEMINI_API_KEY_{i}", raising=False)


@pytest.mark.asyncio
async def test_init_no_keys():
    manager = ApiKeyManager()
    assert len(manager.keys) == 0
    assert manager.active_key is None

    key = await manager.get_active_key()
    assert key == ""

    await manager.mark_exhausted("key1")


@pytest.mark.asyncio
async def test_init_with_keys(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key1")
    monkeypatch.setenv("GEMINI_API_KEY_2", "key2")
    monkeypatch.setenv("GEMINI_API_KEY_3", "key3")

    manager = ApiKeyManager()
    assert len(manager.keys) == 3
    assert manager.keys == ["key1", "key2", "key3"]
    assert manager.active_key == "key1"

    key = await manager.get_active_key()
    assert key == "key1"


@pytest.mark.asyncio
async def test_rotation_on_exhaustion(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key1")
    monkeypatch.setenv("GEMINI_API_KEY_2", "key2")

    manager = ApiKeyManager()
    manager.cooldown_period = 0.5  # short cooldown for test

    # initially key1
    assert manager.active_key == "key1"

    # mark key1 exhausted
    await manager.mark_exhausted("key1")

    # getting key should now return key2
    key = await manager.get_active_key()
    assert key == "key2"

    # wait for cooldown
    await asyncio.sleep(0.6)

    # since key2 works, it stays key2
    key = await manager.get_active_key()
    assert key == "key2"

    # mark key2 exhausted, should rotate back to key1 since its cooldown is over
    await manager.mark_exhausted("key2")
    key = await manager.get_active_key()
    assert key == "key1"


@pytest.mark.asyncio
async def test_all_keys_exhausted(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key1")
    monkeypatch.setenv("GEMINI_API_KEY_2", "key2")

    manager = ApiKeyManager()
    manager.cooldown_period = 60.0

    await manager.mark_exhausted("key1")
    await manager.mark_exhausted("key2")

    # All keys exhausted, so it repeatedly forces next key
    key = await manager.get_active_key()
    assert key == "key2"

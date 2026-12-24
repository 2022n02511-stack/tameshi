import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(os.environ["SKILLTEST_WORKSPACE"])))

from cache_utils import TTLCache


class FakeClock:
    def __init__(self):
        self.current = 100.0

    def __call__(self):
        return self.current

    def advance(self, seconds):
        self.current += seconds


def make_cache(ttl=10):
    clock = FakeClock()
    return TTLCache(ttl_seconds=ttl, clock=clock), clock


def test_get_returns_stored_value():
    cache, _ = make_cache()
    cache.set("name", "Alex")

    assert cache.get("name") == "Alex"


def test_missing_key_returns_default():
    cache, _ = make_cache()

    assert cache.get("missing") is None
    assert cache.get("missing", "fallback") == "fallback"


def test_cached_none_is_not_treated_as_missing():
    cache, _ = make_cache()
    cache.set("result", None)

    assert cache.get("result", "fallback") is None


def test_value_is_available_before_expiration():
    cache, clock = make_cache(ttl=10)
    cache.set("key", "value")

    clock.advance(9)

    assert cache.get("key") == "value"


def test_value_expires_at_exact_boundary():
    cache, clock = make_cache(ttl=10)
    cache.set("key", "value")

    clock.advance(10)

    assert cache.get("key", "expired") == "expired"


def test_expired_entry_is_removed():
    cache, clock = make_cache(ttl=10)
    cache.set("key", "value")

    clock.advance(11)
    cache.get("key")

    assert "key" not in cache.entries


def test_setting_existing_key_restarts_expiration():
    cache, clock = make_cache(ttl=10)
    cache.set("key", "old")

    clock.advance(8)
    cache.set("key", "new")

    clock.advance(5)

    assert cache.get("key") == "new"


def test_delete_existing_key_returns_true():
    cache, _ = make_cache()
    cache.set("key", "value")

    assert cache.delete("key") is True
    assert cache.get("key") is None


def test_delete_missing_key_returns_false():
    cache, _ = make_cache()

    assert cache.delete("missing") is False


def test_clear_removes_all_entries():
    cache, _ = make_cache()
    cache.set("a", 1)
    cache.set("b", 2)

    cache.clear()

    assert cache.get("a") is None
    assert cache.get("b") is None
    assert cache.entries == {}


def test_entries_have_independent_expiration_times():
    cache, clock = make_cache(ttl=10)
    cache.set("first", 1)

    clock.advance(5)
    cache.set("second", 2)

    clock.advance(5)

    assert cache.get("first") is None
    assert cache.get("second") == 2
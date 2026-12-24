"""Provider-specific request pacing shared across adapter instances."""

import math
import os
import threading
import time


class RequestRateLimiter:
    """Enforce a minimum interval between request starts."""

    def __init__(self, interval: float = 0.0):
        if (
            isinstance(interval, bool)
            or not isinstance(interval, (int, float))
            or not math.isfinite(interval)
            or interval < 0
        ):
            raise ValueError(
                "Request interval must be a finite non-negative number"
            )

        self.interval = float(interval)
        self._lock = threading.Lock()
        self._next_request_at = 0.0

    def wait(self) -> None:
        """Wait until the next request is permitted."""
        if self.interval == 0:
            return

        with self._lock:
            now = time.monotonic()
            delay = self._next_request_at - now

            if delay > 0:
                time.sleep(delay)

            self._next_request_at = (
                time.monotonic() + self.interval
            )


_provider_limiters = {}
_provider_limiters_lock = threading.Lock()


def get_provider_rate_limiter(provider: str) -> RequestRateLimiter:
    """Get the shared request limiter for a provider.

    Configuration is read once per provider per process.
    """
    if not isinstance(provider, str) or not provider.strip():
        raise ValueError("Provider must be a non-empty string")

    provider_name = provider.strip().upper()
    env_name = f"TAMESHI_{provider_name}_REQUEST_INTERVAL"

    with _provider_limiters_lock:
        if provider_name not in _provider_limiters:
            raw_interval = os.environ.get(env_name, "0")

            try:
                interval = float(raw_interval)
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"{env_name} must be a finite non-negative number"
                ) from exc

            try:
                limiter = RequestRateLimiter(interval)
            except ValueError as exc:
                raise ValueError(
                    f"{env_name} must be a finite non-negative number"
                ) from exc

            _provider_limiters[provider_name] = limiter

        return _provider_limiters[provider_name]

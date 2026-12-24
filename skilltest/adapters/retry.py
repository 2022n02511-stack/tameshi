
import math
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime



def get_retry_after(error):
    """Extract a server-provided retry delay, if available."""
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None)

    if not headers:
        return None

    retry_after_ms = headers.get("retry-after-ms")

    if retry_after_ms is not None:
        try:
            delay = float(retry_after_ms) / 1000
            if math.isfinite(delay):
                return max(0.0, delay)
        except (TypeError, ValueError, OverflowError):
            pass

    retry_after = headers.get("retry-after")

    if retry_after is not None:
        try:
            delay = float(retry_after)
            if math.isfinite(delay):
                return max(0.0, delay)
        except (TypeError, ValueError, OverflowError):
            pass

        try:
            retry_at = parsedate_to_datetime(retry_after)

            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)

            delay = (
                retry_at - datetime.now(timezone.utc)
            ).total_seconds()

            return max(0.0, delay)

        except (TypeError, ValueError, OverflowError, IndexError, AttributeError):
            pass

    return None



def retry_api_call(
    call,
    *,
    should_retry,
    before_attempt=None,
    max_retries=3,
    base_delay=1.0,
    max_delay=30.0,
):
    """
    Execute an API call with exponential backoff and jitter.

    max_retries counts retries, not total attempts.
    """
    if (
        isinstance(max_retries, bool)
        or not isinstance(max_retries, int)
        or max_retries < 0
    ):
        raise ValueError("max_retries must be a non-negative integer")

    if (
        isinstance(base_delay, bool)
        or isinstance(max_delay, bool)
        or not isinstance(base_delay, (int, float))
        or not isinstance(max_delay, (int, float))
        or not math.isfinite(base_delay)
        or not math.isfinite(max_delay)
        or base_delay < 0
        or max_delay < 0
    ):
        raise ValueError("Retry delays must be finite and non-negative")

    for attempt in range(max_retries + 1):
        if before_attempt is not None:
            before_attempt()

        try:
            return call()

        except Exception as error:
            if attempt >= max_retries or not should_retry(error):
                raise

            retry_after = get_retry_after(error)

            if retry_after is not None:
                delay = min(retry_after, max_delay)
            else:
                delay_cap = min(base_delay, max_delay)
                for _ in range(attempt):
                    delay_cap = min(max_delay, delay_cap * 2)

                delay = random.uniform(0, delay_cap)

            time.sleep(delay)

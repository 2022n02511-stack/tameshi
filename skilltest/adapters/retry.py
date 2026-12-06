
import random
import time


def get_retry_after(error):
    """Extract a server-provided retry delay, if available."""
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None)

    if not headers:
        return None

    retry_after_ms = headers.get("retry-after-ms")

    if retry_after_ms is not None:
        try:
            return max(0.0, float(retry_after_ms) / 1000)
        except (TypeError, ValueError):
            pass

    retry_after = headers.get("retry-after")

    if retry_after is not None:
        try:
            return max(0.0, float(retry_after))
        except (TypeError, ValueError):
            pass

    return None


def retry_api_call(
    call,
    *,
    should_retry,
    max_retries=3,
    base_delay=1.0,
    max_delay=30.0,
):
    """
    Execute an API call with exponential backoff and jitter.

    max_retries counts retries, not total attempts.
    """
    if max_retries < 0:
        raise ValueError("max_retries cannot be negative")

    if base_delay < 0 or max_delay < 0:
        raise ValueError("Retry delays cannot be negative")

    for attempt in range(max_retries + 1):
        try:
            return call()

        except Exception as error:
            if attempt >= max_retries or not should_retry(error):
                raise

            retry_after = get_retry_after(error)

            if retry_after is not None:
                delay = retry_after
            else:
                delay_cap = min(
                    max_delay,
                    base_delay * (2 ** attempt),
                )
                delay = random.uniform(0, delay_cap)

            time.sleep(delay)

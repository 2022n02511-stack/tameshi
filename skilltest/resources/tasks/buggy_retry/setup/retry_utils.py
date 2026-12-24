def retry_call(function, max_attempts=3, exceptions=(Exception,)):
    for attempt in range(max_attempts + 1):
        try:
            return function()
        except Exception:
            if attempt == max_attempts:
                return None
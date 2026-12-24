import time


class TTLCache:
    def __init__(self, ttl_seconds, clock=time.monotonic):
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self.entries = {}

    def set(self, key, value):
        self.entries[key] = (value, self.clock())

    def get(self, key, default=None):
        if key not in self.entries:
            return default

        value, created_at = self.entries[key]

        if self.clock() - created_at > self.ttl_seconds:
            return default

        return value

    def delete(self, key):
        self.entries.pop(key, None)

    def clear(self):
        self.entries = {}
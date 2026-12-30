"""A per-user request budget (token bucket)."""
import threading
import time

class TooMany(Exception):
    def __init__(self, seconds):
        self.seconds = seconds

class RateLimit:
    """Per replica. With many replicas, also limit at the gateway."""
    def __init__(self, per_minute, clock=time.monotonic):
        self.size, self.rate = per_minute, per_minute / 60
        self.clock, self.buckets = clock, {}
        self.guard = threading.Lock()

    def spend(self, user_id):
        with self.guard:
            now = self.clock()
            left, last = self.buckets.get(user_id, (self.size, now))
            left = min(self.size, left + (now - last) * self.rate)
            if left < 1:
                self.buckets[user_id] = (left, now)
                raise TooMany(int((1 - left) / self.rate) + 1)
            self.buckets[user_id] = (left - 1, now)

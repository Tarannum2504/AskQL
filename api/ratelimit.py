import threading
import time
from collections import deque
from datetime import datetime, timezone


class RateLimiter:
    def __init__(
        self,
        per_minute_limit: int = 20,
        daily_call_cap: int = 300,
        clock=time.monotonic,
        utc_date_fn=None,
    ):
        self._per_min = per_minute_limit
        self._daily_cap = daily_call_cap
        self._clock = clock
        self._utc_date_fn = utc_date_fn or (lambda: datetime.now(timezone.utc).date())
        self._lock = threading.Lock()
        self._ip_hits: dict[str, deque[float]] = {}
        self._current_day = self._utc_date_fn()
        self._daily_calls = 0

    def check_ip(self, client_ip: str) -> bool:
        if self._per_min <= 0:
            return True
        now = self._clock()
        cutoff = now - 60.0
        with self._lock:
            q = self._ip_hits.setdefault(client_ip, deque())
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self._per_min:
                return False
            q.append(now)
            return True

    def check_daily_cap(self) -> bool:
        if self._daily_cap <= 0:
            return True
        today = self._utc_date_fn()
        with self._lock:
            if today != self._current_day:
                self._current_day = today
                self._daily_calls = 0
            return self._daily_calls < self._daily_cap

    def record_calls(self, count: int) -> None:
        if count <= 0:
            return
        today = self._utc_date_fn()
        with self._lock:
            if today != self._current_day:
                self._current_day = today
                self._daily_calls = 0
            self._daily_calls += count

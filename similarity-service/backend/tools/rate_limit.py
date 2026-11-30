"""
rate_limit.py — Minimum gap between outgoing requests
========================================================
Semantic Scholar allows an API key 1 request per second across ALL
endpoints; faster calls are rejected with HTTP 429. `MinIntervalThrottle`
makes every caller wait until at least `min_interval` seconds have passed
since the previous request, so the pipeline stays under the limit instead
of relying on 429 retries.

The clock and sleep functions are injectable so tests run instantly.
"""

import threading
import time
from typing import Callable


class MinIntervalThrottle:
    """Blocks in `wait()` until `min_interval` seconds have passed since the last `wait()`."""

    def __init__(
        self,
        min_interval: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if min_interval < 0:
            raise ValueError("min_interval must be >= 0")
        self._min_interval = min_interval
        self._clock = clock
        self._sleep = sleep
        self._last: float | None = None
        self._lock = threading.Lock()

    def wait(self) -> float:
        """Sleep if needed before the next request; returns the seconds slept."""
        with self._lock:
            slept = 0.0
            if self._last is not None:
                remaining = self._last + self._min_interval - self._clock()
                if remaining > 0:
                    self._sleep(remaining)
                    slept = remaining
            self._last = self._clock()
            return slept

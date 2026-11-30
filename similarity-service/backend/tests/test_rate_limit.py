"""Semantic Scholar pacing: a minimum gap between requests, set by SEMANTIC_SCHOLAR_REQUEST_DELAY_SECONDS."""

import pytest

from tools.rate_limit import MinIntervalThrottle


class FakeTime:
    def __init__(self):
        self.now = 100.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(round(seconds, 6))
        self.now += seconds


def test_first_request_does_not_wait():
    t = FakeTime()
    assert MinIntervalThrottle(1.1, t.clock, t.sleep).wait() == 0.0
    assert t.sleeps == []


def test_back_to_back_requests_wait_the_full_gap():
    t = FakeTime()
    throttle = MinIntervalThrottle(1.1, t.clock, t.sleep)
    throttle.wait()
    throttle.wait()
    throttle.wait()
    assert t.sleeps == [1.1, 1.1]


def test_time_already_passed_counts_towards_the_gap():
    t = FakeTime()
    throttle = MinIntervalThrottle(1.1, t.clock, t.sleep)
    throttle.wait()
    t.now += 0.6               # e.g. the previous request took 0.6 s
    throttle.wait()
    t.now += 5.0               # long pause: no wait needed
    throttle.wait()
    assert t.sleeps == [0.5]


def test_zero_delay_never_waits():
    t = FakeTime()
    throttle = MinIntervalThrottle(0, t.clock, t.sleep)
    for _ in range(3):
        throttle.wait()
    assert t.sleeps == []


def test_negative_delay_is_rejected():
    with pytest.raises(ValueError):
        MinIntervalThrottle(-1)

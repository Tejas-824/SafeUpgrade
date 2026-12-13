# Offline tests for the rate limiter: it blocks after the limit and treats each visitor separately.
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.ratelimit import RateLimiter


def visitor(ip: str):
    return SimpleNamespace(client=SimpleNamespace(host=ip))


def test_blocks_after_the_limit():
    limiter = RateLimiter(limit=2, window_seconds=60)
    limiter.check(visitor("1.1.1.1"))
    limiter.check(visitor("1.1.1.1"))
    with pytest.raises(HTTPException) as exc:
        limiter.check(visitor("1.1.1.1"))
    assert exc.value.status_code == 429


def test_visitors_are_counted_separately():
    limiter = RateLimiter(limit=1, window_seconds=60)
    limiter.check(visitor("1.1.1.1"))
    limiter.check(visitor("2.2.2.2"))  # a different visitor is not blocked
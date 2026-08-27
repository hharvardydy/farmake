"""
Tiny in-memory TTL cache for the app's external API calls (NASA POWER,
ORNL DAAC MODIS NDVI). These are the main source of page-load latency --
every dashboard/compliance/managed load was calling all of them fresh, even
though weather barely changes minute-to-minute and MODIS NDVI composites
only update every 16 days. This does NOT change what data is shown (same
real API responses, same honesty labeling) -- it just avoids re-fetching
the same (lat, lon, day) combination over and over within the TTL window.

Not thread-safe beyond Python's GIL-level dict-op atomicity, which is fine
for a single-process Flask dev server; a real deployment would use a proper
cache (Redis, etc.) instead.
"""
import functools
import time


def ttl_cache(seconds):
    def decorator(fn):
        store = {}

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            key = (args, tuple(sorted(kwargs.items())))
            now = time.time()
            cached = store.get(key)
            if cached and now - cached[0] < seconds:
                return cached[1]
            result = fn(*args, **kwargs)
            store[key] = (now, result)
            return result

        wrapper.cache_clear = lambda: store.clear()
        return wrapper

    return decorator

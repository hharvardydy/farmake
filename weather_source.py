"""
Weather + climate-trend data source.

LIVE MODE (default): calls the real, free NASA POWER API
(https://power.larc.nasa.gov/docs/services/api/ -- no key required, no
auth, public government data). This actually runs and returns real data
on any machine with normal internet access.

FALLBACK MODE: if the API call fails (no internet, API down, etc.) this
falls back to a seasonal simulation so the app doesn't crash during a demo.
Every function returns a "source" field so the dashboard can show plainly
whether you're looking at live or simulated data -- no silent fudging.
"""
import datetime
import math
import random
import requests

from cache_util import ttl_cache

NASA_POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
NASA_POWER_MONTHLY_URL = "https://power.larc.nasa.gov/api/temporal/monthly/point"

# Real weather for a given place doesn't change minute-to-minute, but this
# app's UI was calling NASA POWER fresh on every crop/location toggle and
# every "refresh" click -- that's most of the page-load latency. Caching by
# (days, rounded lat/lon) for 10 minutes cuts repeat loads to near-instant
# without changing what's shown (same live data within that window).
WEATHER_CACHE_SECONDS = 600


def _season_baseline(month):
    if month in (6, 7, 8, 9, 10):
        return dict(temp=29, humidity=82, rain_chance=0.6, rain_mm=14)
    if month in (11, 12, 1, 2):
        return dict(temp=27, humidity=65, rain_chance=0.15, rain_mm=3)
    return dict(temp=34, humidity=55, rain_chance=0.2, rain_mm=5)


def _simulate_weather(days=14, seed=None):
    rng = random.Random(seed)
    today = datetime.date.today()
    out = []
    for i in range(days):
        d = today + datetime.timedelta(days=i)
        b = _season_baseline(d.month)
        temp = round(b["temp"] + rng.uniform(-2.5, 2.5), 1)
        humidity = round(min(98, max(30, b["humidity"] + rng.uniform(-8, 8))), 1)
        will_rain = rng.random() < b["rain_chance"]
        rainfall = round(max(0, rng.gauss(b["rain_mm"], b["rain_mm"] * 0.6)), 1) if will_rain else 0.0
        out.append(dict(date=d.isoformat(), temp=temp, humidity=humidity, rainfall=rainfall))
    return out


NASA_FILL_VALUE = -999  # POWER's sentinel for "not published/finalized yet"


def fetch_weather(days=14, seed=None, lat=13.7563, lon=100.5018):
    """
    Public entry point -- thin wrapper that just routes to the cached
    implementation below (keyed without `seed`, since real weather for a
    place doesn't depend on it; `seed` only ever affected the simulated
    fallback's random variety, and freezing that for the cache window is a
    fine trade for not re-hitting NASA POWER on every click).
    """
    return _fetch_weather_cached(days, round(lat, 3), round(lon, 3), seed)


@ttl_cache(WEATHER_CACHE_SECONDS)
def _fetch_weather_cached(days, lat, lon, seed):
    """
    Real weather: NASA POWER only has historical/near-real-time data (not a
    forward forecast), so for a forward-looking demo we pull the most recent
    `days` of ACTUAL recorded data ending yesterday -- this is real,
    verifiable government data, just labeled correctly as recent-history
    rather than a forecast. Falls back to simulation if the call fails.

    NASA POWER's near-real-time feed has a publication lag of a few days --
    the most recent 1-4 days often aren't finalized yet and come back as
    -999 (their fill/missing-value sentinel) instead of real numbers. We
    filter those out and widen the request window until we have `days` of
    genuinely valid data, so the dashboard never shows a literal "-999°"
    instead of quietly explaining what happened.
    """
    try:
        end = datetime.date.today() - datetime.timedelta(days=1)
        pad, max_pad, valid, last_url = 10, 55, [], None
        while len(valid) < days and pad <= max_pad:
            start = end - datetime.timedelta(days=days + pad - 1)
            params = {
                "parameters": "T2M,PRECTOTCORR,RH2M",
                "community": "AG",
                "longitude": lon,
                "latitude": lat,
                "start": start.strftime("%Y%m%d"),
                "end": end.strftime("%Y%m%d"),
                "format": "JSON",
            }
            r = requests.get(NASA_POWER_URL, params=params, timeout=15)
            r.raise_for_status()
            last_url = r.url
            p = r.json()["properties"]["parameter"]
            valid = []
            for date_str in sorted(p["T2M"].keys()):
                t, rh, rr = p["T2M"][date_str], p["RH2M"][date_str], p["PRECTOTCORR"][date_str]
                if t <= NASA_FILL_VALUE + 1 or rh <= NASA_FILL_VALUE + 1 or rr <= NASA_FILL_VALUE + 1:
                    continue  # not published/finalized yet -- skip, don't fake it
                d = datetime.datetime.strptime(date_str, "%Y%m%d").date()
                valid.append(dict(date=d.isoformat(), temp=round(t, 1), humidity=round(rh, 1),
                                   rainfall=round(max(0, rr), 1)))
            pad += 25

        if len(valid) < days:
            raise RuntimeError(
                f"NASA POWER only had {len(valid)} finalized day(s) available even after widening the "
                f"lookback window (their near-real-time feed publishes with a few days' lag)"
            )
        return dict(source="NASA POWER API (live, recent-history)", url=last_url, data=valid[-days:])
    except Exception as e:
        return dict(source=f"SIMULATED fallback (NASA POWER call failed: {e})",
                    url=None, data=_simulate_weather(days, seed))


def fetch_climate_trend(lat=13.7563, lon=100.5018, years_back=10):
    """Public entry point -- routes to the cached implementation below."""
    return _fetch_climate_trend_cached(round(lat, 3), round(lon, 3), years_back)


@ttl_cache(3600)  # this month's N-year climatology doesn't change within an hour -- cache longer than weather
def _fetch_climate_trend_cached(lat, lon, years_back):
    """
    Real climate-change signal: compares this month's rainfall/temp average
    against the same calendar month averaged over the past N years, using
    NASA POWER's monthly climatology endpoint. This is the "derived, no
    dedicated sensor" data source described in the proposal doc.
    """
    try:
        today = datetime.date.today()
        # use the last fully-completed year as the end of the range -- the
        # current (still in progress) year isn't finalized in POWER's
        # monthly climatology and the API rejects it with a 422
        end_year = today.year - 1
        start_year = end_year - years_back
        params = {
            "parameters": "T2M,PRECTOTCORR",
            "community": "AG",
            "longitude": lon,
            "latitude": lat,
            "start": str(start_year),
            "end": str(end_year),
            "format": "JSON",
        }
        r = requests.get(NASA_POWER_MONTHLY_URL, params=params, timeout=15)
        if not r.ok:
            raise RuntimeError(f"{r.status_code} {r.reason}: {r.text[:300]}")
        p = r.json()["properties"]["parameter"]
        month_key = f"{today.month:02d}"
        temp_vals, rain_vals = [], []
        for year_month, val in p["T2M"].items():
            if year_month.endswith(month_key) and val not in (-999, None):
                temp_vals.append(val)
        for year_month, val in p["PRECTOTCORR"].items():
            if year_month.endswith(month_key) and val not in (-999, None):
                rain_vals.append(val)
        avg_temp = round(sum(temp_vals) / len(temp_vals), 1) if temp_vals else None
        avg_rain = round(sum(rain_vals) / len(rain_vals), 1) if rain_vals else None
        return dict(
            source="NASA POWER API (live, monthly climatology)",
            url=r.url,
            years_used=len(temp_vals),
            avg_temp_this_month_over_years=avg_temp,
            avg_rainfall_this_month_over_years=avg_rain,
        )
    except Exception as e:
        return dict(source=f"UNAVAILABLE (NASA POWER call failed: {e})", url=None,
                    years_used=0, avg_temp_this_month_over_years=None,
                    avg_rainfall_this_month_over_years=None)


if __name__ == "__main__":
    w = fetch_weather(days=7)
    print("WEATHER SOURCE:", w["source"])
    print("Request URL:", w["url"])
    for row in w["data"]:
        print(row)
    print()
    c = fetch_climate_trend()
    print("CLIMATE TREND SOURCE:", c["source"])
    print(c)

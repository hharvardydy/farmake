"""
Satellite NDVI (vegetation index) data source.

LIVE MODE (default): calls the real, free ORNL DAAC MODIS/VIIRS Subset Web
Service (https://modis.ornl.gov/data/modis_webservice.html -- no API key,
no auth, public NASA-funded data). This pulls the actual most-recent MOD13Q1
(Terra, 250m, 16-day composite) NDVI value for the field's real lat/lon --
genuine satellite imagery of that exact patch of ground, not a formula.

This is the upgrade for "yield growth forecast" the user asked about after
learning the trained yield model's *training labels* are synthetic: NDVI is
a second, independent, 100% real-measured signal (an actual satellite
photographed the field and we're reading its reflectance-derived vegetation
index) that gets blended into the forecast alongside the model's prediction,
so the yield number isn't resting on the synthetic-label model alone.

FALLBACK MODE: if the API call fails (no internet, no scene for this tile in
the lookback window, etc.) this returns "UNAVAILABLE" and the blend step
skips the NDVI adjustment entirely (never fakes a value) -- same honesty
pattern as weather_source.py.

NDVI itself ranges -1..1; MOD13Q1 stores it as a scaled integer
(x, real_ndvi = x * 0.0001) -- this is MODIS's own standard, documented
scale factor, not something invented for this app.
"""
import datetime
import requests

from cache_util import ttl_cache

ORNL_BASE = "https://modis.ornl.gov/rst/api/v1"
PRODUCT = "MOD13Q1"          # Terra, 250m, 16-day vegetation indices composite
BAND = "250m_16_days_NDVI"
NDVI_SCALE = 0.0001
LOOKBACK_DAYS = 64            # ~4 sixteen-day composites -- enough to find the latest published scene


def _composite_date_str(d):
    return f"A{d.year}{d.timetuple().tm_yday:03d}"


def fetch_ndvi(lat=13.7563, lon=100.5018):
    """Public entry point -- routes to the cached implementation below."""
    return _fetch_ndvi_cached(round(lat, 3), round(lon, 3))


@ttl_cache(3600)  # MODIS composites only update every 16 days -- this is the biggest page-load latency win
def _fetch_ndvi_cached(lat, lon):
    """
    Returns the most recent available real MODIS NDVI value + the prior
    composite (for a simple trend), for the given real field coordinates.
    """
    try:
        today = datetime.date.today()
        start = today - datetime.timedelta(days=LOOKBACK_DAYS)
        dates_url = f"{ORNL_BASE}/{PRODUCT}/dates"
        r = requests.get(dates_url, params={"latitude": lat, "longitude": lon}, timeout=15)
        r.raise_for_status()
        all_dates = r.json().get("dates", [])
        # each entry looks like {"modis_date": "A2024225", "calendar_date": "2024-08-12"}
        usable = [
            d for d in all_dates
            if d.get("calendar_date") and start.isoformat() <= d["calendar_date"] <= today.isoformat()
        ]
        if not usable:
            raise RuntimeError("no MODIS composite scenes published for this tile in the lookback window")
        usable.sort(key=lambda d: d["calendar_date"])
        latest = usable[-1]
        prior = usable[-2] if len(usable) >= 2 else None

        subset_url = f"{ORNL_BASE}/{PRODUCT}/subset"
        params = {
            "latitude": lat, "longitude": lon, "band": BAND,
            "startDate": (prior or latest)["modis_date"], "endDate": latest["modis_date"],
            "kmAboveBelow": 0, "kmLeftRight": 0,
        }
        sr = requests.get(subset_url, params=params, timeout=20)
        sr.raise_for_status()
        subset = sr.json().get("subset", [])
        if not subset:
            raise RuntimeError("ORNL DAAC returned no subset rows for this scene")

        by_date = {row["modis_date"]: row for row in subset}
        latest_row = by_date.get(latest["modis_date"])
        if not latest_row or not latest_row.get("data"):
            raise RuntimeError("latest composite had no pixel data (cloud-masked fill values)")
        latest_ndvi = round(latest_row["data"][0] * NDVI_SCALE, 4)

        prior_ndvi = None
        if prior:
            prior_row = by_date.get(prior["modis_date"])
            if prior_row and prior_row.get("data"):
                prior_ndvi = round(prior_row["data"][0] * NDVI_SCALE, 4)

        trend = round(latest_ndvi - prior_ndvi, 4) if prior_ndvi is not None else None

        if latest_ndvi < 0.15:
            vigor = "bare soil / no canopy detected"
        elif latest_ndvi < 0.35:
            vigor = "sparse vegetation"
        elif latest_ndvi < 0.6:
            vigor = "moderate vegetation"
        else:
            vigor = "dense, healthy vegetation"

        return dict(
            available=True,
            source=(
                "REAL SATELLITE DATA — NASA MODIS Terra (MOD13Q1, 250m 16-day NDVI composite) via "
                "ORNL DAAC's public Subset Web Service, no key/auth required. This reads an actual "
                "satellite scene of this field's real coordinates -- not a formula or a physical "
                "field sensor/drone/camera."
            ),
            url=sr.url,
            composite_date=latest["calendar_date"],
            ndvi=latest_ndvi,
            prior_composite_date=(prior or {}).get("calendar_date"),
            prior_ndvi=prior_ndvi,
            trend=trend,
            vigor_label=vigor,
        )
    except Exception as e:
        return dict(
            available=False,
            source=f"UNAVAILABLE (ORNL DAAC MODIS NDVI call failed: {e}) -- no satellite canopy reading for "
                    f"this location/date; any feature that would use it (yield-forecast blend, urban-plot "
                    f"canopy check) falls back to its other real signals with no NDVI adjustment applied.",
            url=None, composite_date=None, ndvi=None,
            prior_composite_date=None, prior_ndvi=None, trend=None, vigor_label=None,
        )


if __name__ == "__main__":
    n = fetch_ndvi()
    print("NDVI SOURCE:", n["source"])
    print(n)

"""
Smart Farm — Fertilizer Decision Prototype
Hackathon path: "How much fertilizer do I need?" (Path 3)

Run:
    cd smartfarm_app && python3 app.py
    open http://localhost:5000
"""
import datetime
import json
import math
import os
import random
import re
import traceback

from flask import Flask, render_template, request, jsonify
from werkzeug.exceptions import HTTPException
import joblib

from concurrent.futures import ThreadPoolExecutor

from weather_source import fetch_weather, fetch_climate_trend
from ndvi_source import fetch_ndvi
from pest_photo import analyze_leaf_photo
from line_notify import send_line_notification
from marketplace_data import PRODUCTS, NUTRIENT_TO_PRODUCTS, SERVICE_TYPES, PROVIDERS

app = Flask(__name__)


# ---------------------------------------------------------------------------
# Multi-visitor robustness: threaded=True below already lets each browser
# request run on its own thread, so one slow request (e.g. NASA POWER being
# slow to respond) doesn't block anyone else's page load -- confirmed with a
# concurrent-request smoke test. This handler is the other half: if any
# single request throws an unexpected exception (bad crop param, a corrupt
# photo upload, an unexpected external-API response shape, etc.), Flask
# would otherwise show a raw traceback (or, worse, expose the interactive
# debugger console to whoever's visiting, if debug mode is left on) --
# instead this catches it, logs it server-side, and returns a normal JSON/
# HTML error to just that one visitor. It does NOT catch problems in other
# concurrent requests or crash the shared server process for other visitors.
# ---------------------------------------------------------------------------
@app.errorhandler(Exception)
def handle_unexpected_error(e):
    # Let normal HTTP errors through untouched. Without this, Flask's own 404
    # (a NotFound exception) fell into this handler and came back as a 500 --
    # so every mistyped URL, and every crawler probing /robots.txt, saw
    # "server error" instead of "not found".
    if isinstance(e, HTTPException):
        return e
    traceback.print_exc()
    if request.path.startswith("/api/"):
        return jsonify(ok=False, error=f"Something went wrong handling that request ({type(e).__name__}). "
                                        f"Try again — this only affected your request, not the shared server."), 500
    return (
        "<h2>Something went wrong loading this page.</h2>"
        "<p>This only affected your request — refresh to try again, or go back to "
        "<a href='/'>the dashboard</a>.</p>", 500,
    )


with open("crop_targets.json") as f:
    CROP_TARGETS = json.load(f)
clf = joblib.load("crop_classifier.joblib")
CROPS = sorted(CROP_TARGETS.keys())  # smallholder-farmer dashboard crop list -- unaffected by the urban set below

# ---------------------------------------------------------------------------
# Second target customer: urban Bangkok landowners using minimal fruit-tree
# planting to qualify for the agricultural land-tax rate instead of the much
# higher vacant-land rate (see research_urban_land_tax_angle.md for sources).
# These are REFERENCE-RANGE agronomic approximations for common ideal N/P/K/pH
# (same honesty tier as the existing durian/mangosteen/longan/cassava/
# sugarcane targets -- general domain knowledge, not sourced from a specific
# measured dataset), merged into the same CROP_TARGETS dict so the existing
# recommend()/adaptive_schedule()/simulate_pest_risk() functions work on them
# unmodified. Kept out of CROPS (the main dashboard dropdown) so the two
# customer personas stay on separate pages/flows.
# ---------------------------------------------------------------------------
URBAN_CROP_TARGETS = {
    "banana": {"N": 100.0, "P": 30.0, "K": 200.0, "ph": 6.0},
    "mango": {"N": 50.0, "P": 25.0, "K": 50.0, "ph": 6.5},
    "coconut": {"N": 34.0, "P": 10.0, "K": 70.0, "ph": 6.0},
    "papaya": {"N": 60.0, "P": 40.0, "K": 60.0, "ph": 6.3},
    "lime": {"N": 55.0, "P": 20.0, "K": 40.0, "ph": 6.2},
}
CROP_TARGETS.update(URBAN_CROP_TARGETS)
URBAN_CROPS = sorted(URBAN_CROP_TARGETS.keys())

# Minimum planting density per rai (1,600 m^2) under Thailand's Ministerial
# Regulation for agricultural land-tax classification, enforced 2025-2026 --
# real published figures (see research_urban_land_tax_angle.md), not
# invented. Land under-planted relative to these numbers risks being
# reclassified as "vacant" (0.30-0.70% tax) instead of "agricultural"
# (0.01-0.10% tax) at the next LAO inspection.
URBAN_CROP_DENSITY = {
    "banana": {"min_trees_per_rai": 200, "unit": "trees"},
    "mango": {"min_trees_per_rai": 20, "unit": "trees"},
    "coconut": {"min_trees_per_rai": 20, "unit": "trees"},
    "papaya": {"min_trees_per_rai": 100, "unit": "trees"},
    "lime": {"min_trees_per_rai": 50, "unit": "trees"},
}
URBAN_DENSITY_SOURCE = (
    "Ministerial Regulation minimum planting-density standards for agricultural land-tax classification "
    "(Thailand Land and Building Tax Act, enforced 2025-2026) -- real published thresholds, cross-checked "
    "against multiple 2026 legal/news sources (see research_urban_land_tax_angle.md). Not legal advice -- "
    "confirm current figures with a local LAO or tax advisor before relying on them."
)

# Real published Land and Building Tax bands (natural/individual person), from
# the same sources as the density table above. Each tuple is
# (band_lower_thb, band_upper_thb_or_None, marginal_rate) -- taxed like an
# income-tax bracket: only the slice of assessed value inside each band pays
# that band's rate.
AGRI_TAX_BANDS = [
    (0, 50_000_000, 0.0000),
    (50_000_000, 125_000_000, 0.0001),
    (125_000_000, 150_000_000, 0.0003),
    (150_000_000, 550_000_000, 0.0005),
    (550_000_000, 1_050_000_000, 0.0007),
    (1_050_000_000, None, 0.0010),
]
VACANT_TAX_BANDS = [
    (0, 50_000_000, 0.0030),
    (50_000_000, 200_000_000, 0.0040),
    (200_000_000, 1_000_000_000, 0.0050),
    (1_000_000_000, 5_000_000_000, 0.0060),
    (5_000_000_000, None, 0.0070),
]
LAND_TAX_BANDS_SOURCE = (
    "Thailand Land and Building Tax Act rate bands for a natural/individual-person owner -- real published "
    "figures cross-checked against multiple 2026 legal/news sources (see research_urban_land_tax_angle.md). "
    "Company-owned land uses slightly different bands. Vacant land left unused 3+ consecutive years adds an "
    "extra 0.3 percentage points every further 3 years, capped at +3 points total -- not legal or tax advice."
)


def compute_banded_tax(assessed_value_thb, bands):
    """Marginal/bracket-style tax calculation -- only the slice of value inside each band pays that band's rate."""
    if not assessed_value_thb or assessed_value_thb <= 0:
        return 0.0
    tax = 0.0
    for lower, upper, rate in bands:
        if assessed_value_thb <= lower:
            break
        segment_top = assessed_value_thb if upper is None else min(assessed_value_thb, upper)
        if segment_top > lower:
            tax += (segment_top - lower) * rate
    return tax


def compute_tax_comparison(assessed_value_thb, years_vacant):
    """
    Real banded-tax comparison between the "agricultural" and "vacant" land
    classifications for the SAME assessed value -- this is the actual tax
    delta a landowner would see, not an invented percentage.
    """
    agri_tax = compute_banded_tax(assessed_value_thb, AGRI_TAX_BANDS)
    vacant_base = compute_banded_tax(assessed_value_thb, VACANT_TAX_BANDS)
    escalation_pct_points = min(3.0, 0.3 * (max(0, years_vacant) // 3))
    vacant_escalation_thb = assessed_value_thb * (escalation_pct_points / 100)
    vacant_tax = vacant_base + vacant_escalation_thb
    savings_thb = vacant_tax - agri_tax
    savings_pct = round(100 * savings_thb / vacant_tax, 1) if vacant_tax > 0 else 0.0
    return dict(
        assessed_value_thb=assessed_value_thb,
        agricultural_tax_thb=round(agri_tax),
        vacant_tax_thb=round(vacant_tax),
        vacant_escalation_pct_points=round(escalation_pct_points, 2),
        tax_savings_thb=round(savings_thb),
        tax_savings_pct=savings_pct,
        source=LAND_TAX_BANDS_SOURCE,
    )


# Illustrative per-tree annual yield x market price reference figures for the
# urban-compliance crops. Prices for banana/mango/coconut come from a recent
# Thailand farm-gate price tracker (see per-crop source note); papaya/lime
# prices are general market references, not pinned to one dated source.
# Yield-per-tree figures assume a MATURE, well-established tree -- a young or
# minimal-care urban planting (which is what this feature optimizes for) will
# likely yield well below these numbers, especially in its first 1-2 years.
# This is an order-of-magnitude revenue estimate for pitching purposes, not a
# guarantee -- label it as such everywhere it's shown.
URBAN_CROP_YIELD = {
    "banana": dict(yield_kg_per_tree_per_year=18, price_thb_per_kg=12.42,
                    price_source="Selina Wamucii Thailand banana farm-gate price tracker, ~May 2026 (12.42 THB/kg)"),
    "mango": dict(yield_kg_per_tree_per_year=25, price_thb_per_kg=19.27,
                   price_source="Selina Wamucii Thailand mango farm-gate price tracker, priced as of Jan 2024 (19.27 THB/kg) -- over 2 years stale as of this build, treat as a floor estimate"),
    "coconut": dict(yield_kg_per_tree_per_year=91, price_thb_per_kg=7.40,
                     price_source="Selina Wamucii Thailand coconut farm-gate price tracker, ~Jan 2024 (7.40 THB/kg) -- likely stale, treat as a floor estimate"),
    "papaya": dict(yield_kg_per_tree_per_year=35, price_thb_per_kg=10.0,
                    price_source="General market reference, not pinned to one dated source -- rough illustrative figure only"),
    "lime": dict(yield_kg_per_tree_per_year=15, price_thb_per_kg=25.0,
                  price_source="Khaosod English reporting on normal-season lime prices (20-30 THB/kg baseline; can spike to 80+ THB/kg in drought) -- baseline used, not the spike"),
}


def estimate_crop_revenue(crop, n_trees):
    info = URBAN_CROP_YIELD[crop]
    annual_yield_kg = round(info["yield_kg_per_tree_per_year"] * n_trees, 1)
    annual_revenue_thb = round(annual_yield_kg * info["price_thb_per_kg"])
    return dict(
        n_trees=n_trees,
        yield_kg_per_tree_per_year=info["yield_kg_per_tree_per_year"],
        annual_yield_kg=annual_yield_kg,
        price_thb_per_kg=info["price_thb_per_kg"],
        annual_revenue_thb=annual_revenue_thb,
        source=(
            f"ILLUSTRATIVE ESTIMATE: {info['yield_kg_per_tree_per_year']}kg/tree/year (mature-tree reference "
            f"figure, not a measured dataset) x {n_trees} trees x {info['price_thb_per_kg']} THB/kg "
            f"({info['price_source']}). A young or minimal-care planting will likely yield less than this, "
            f"especially in year 1-2 -- treat as an optimistic order-of-magnitude figure, not a promise."
        ),
    )


# ---------------------------------------------------------------------------
# "Fully Managed" mode: instead of showing the landowner a decision to make,
# the platform auto-dispatches real bookings through the SAME Services
# marketplace already in this app (planting/irrigation-setup crews once,
# then a fertilizing/care crew whenever adaptive_schedule() calls for one,
# then a harvest crew) and sells the projected crop. This is a DEMO of the
# orchestration logic -- no real crew is booked and no real produce is sold,
# same "DEMO" honesty convention as /api/book-service and /api/place-order.
# ---------------------------------------------------------------------------
PLATFORM_COMMISSION_PCT = 0.10  # SmartFarm's own cut of (tax savings + crop revenue) for running the managed service

# Rough reference interval between harvests for each urban-compliance crop --
# illustrative agronomic reference, not a measured figure. Used only to label
# the projected next-harvest date; the revenue estimate itself is annualized.
URBAN_CROP_HARVEST_CYCLE_DAYS = {
    "banana": 300, "mango": 150, "coconut": 90, "papaya": 270, "lime": 100,
}


def _parse_price_per_unit(price_label):
    """Extracts the leading number from a price_label like '450 THB / rai' -> 450.0."""
    m = re.match(r"\s*([\d,.]+)", price_label)
    return float(m.group(1).replace(",", "")) if m else 0.0


def _pick_provider(service_key, preferred_province_label):
    providers = PROVIDERS.get(service_key, [])
    if not providers:
        return None
    for p in providers:
        if p["province"] == preferred_province_label:
            return p
    return min(providers, key=lambda p: _parse_price_per_unit(p["price_label"]))


def build_managed_plan(crop, rai, suggested_trees, schedule, location_label, revenue, tax_comparison, seed=None):
    """
    Auto-dispatches every physical step (planting, irrigation setup,
    fertilizing/care visits, harvest) through the Services marketplace, and
    projects the crop sale -- the "we do everything for you" managed-service
    pitch. Returns an event log plus a Year-1 vs. ongoing-year P&L.
    """
    rng = random.Random(seed)
    events = []
    workers_for_rai = max(1, math.ceil(rai / 2))  # illustrative: ~1 worker/day per 2 rai

    planting_provider = _pick_provider("planting", location_label)
    planting_price = _parse_price_per_unit(planting_provider["price_label"]) if planting_provider else 0.0
    planting_cost = round(planting_price * suggested_trees)
    events.append(dict(
        phase="setup", type="planting", date=None,
        provider=planting_provider["name"] if planting_provider else "No provider available in this area",
        note=f"Auto-booked to plant {suggested_trees} {crop} trees ({planting_price:.0f} THB/tree)",
        cost_thb=planting_cost,
    ))

    irrigation_provider = _pick_provider("irrigation", location_label)
    irrigation_price = _parse_price_per_unit(irrigation_provider["price_label"]) if irrigation_provider else 0.0
    irrigation_cost = round(irrigation_price * rai)
    events.append(dict(
        phase="setup", type="irrigation", date=None,
        provider=irrigation_provider["name"] if irrigation_provider else "No provider available in this area",
        note=f"Auto-booked to install a working irrigation system ({irrigation_price:.0f} THB/rai) -- "
             f"directly covers the LAO's 'proper water system' inspection criterion",
        cost_thb=irrigation_cost,
    ))

    fert_provider = _pick_provider("fertilizing", location_label)
    fert_price = _parse_price_per_unit(fert_provider["price_label"]) if fert_provider else 0.0
    sample_care_cost = 0
    for s in schedule:
        if s["fertilize"]:
            visit_cost = round(fert_price * rai)
            sample_care_cost += visit_cost
            events.append(dict(
                phase="care", type="fertilizing", date=s["date"],
                provider=fert_provider["name"] if fert_provider else "No provider available in this area",
                note=f"Auto-booked to apply {s['dose_kg_ha']}kg/ha ({fert_price:.0f} THB/rai) -- skips rainy "
                     f"days automatically, same adaptive logic as the main dashboard",
                cost_thb=visit_cost,
            ))
    annualized_care_labor_cost = round(sample_care_cost * (365 / max(1, len(schedule))))

    harvest_provider = _pick_provider("harvesting", location_label)
    harvest_price = _parse_price_per_unit(harvest_provider["price_label"]) if harvest_provider else 0.0
    harvest_cost = round(harvest_price * workers_for_rai)
    cycle_days = URBAN_CROP_HARVEST_CYCLE_DAYS.get(crop, 180)
    next_harvest_date = (datetime.date.today() + datetime.timedelta(days=cycle_days)).isoformat()
    events.append(dict(
        phase="harvest", type="harvesting", date=next_harvest_date,
        provider=harvest_provider["name"] if harvest_provider else "No provider available in this area",
        note=f"Auto-booked {workers_for_rai} worker(s) for harvest ({harvest_price:.0f} THB/worker/day) -- "
             f"projected next harvest based on a {cycle_days}-day reference interval for {crop} (illustrative)",
        cost_thb=harvest_cost,
    ))
    # Book only THIS cycle's share of the annual revenue estimate. Using the
    # full annual figure here overstated a single cycle's income by 365/cycle_days
    # (roughly 4x for a 90-day crop) in the dispatch-log totals.
    cycle_revenue = round(revenue["annual_revenue_thb"] * min(1.0, cycle_days / 365))
    events.append(dict(
        phase="sale", type="crop_sale", date=next_harvest_date,
        provider="SmartFarm Marketplace (demo)",
        note=f"Projected sale of this cycle's harvest -- {cycle_days}/365 of the annual crop-revenue "
             f"estimate; see crop-revenue basis for how the annual figure is derived",
        cost_thb=-cycle_revenue,  # negative cost = income, so totals below stay one sign convention
    ))

    one_time_setup_cost = planting_cost + irrigation_cost
    annual_recurring_cost = annualized_care_labor_cost + harvest_cost
    tax_savings = tax_comparison["tax_savings_thb"] if tax_comparison else 0
    gross_annual_benefit = tax_savings + revenue["annual_revenue_thb"]
    platform_fee = round(gross_annual_benefit * PLATFORM_COMMISSION_PCT)

    year1_net = round(gross_annual_benefit - one_time_setup_cost - annual_recurring_cost - platform_fee)
    ongoing_net = round(gross_annual_benefit - annual_recurring_cost - platform_fee)

    return dict(
        events=events,
        one_time_setup_cost_thb=one_time_setup_cost,
        annual_recurring_cost_thb=annual_recurring_cost,
        platform_fee_thb=platform_fee,
        platform_fee_pct=round(PLATFORM_COMMISSION_PCT * 100, 1),
        year1_net_benefit_thb=year1_net,
        ongoing_net_benefit_thb=ongoing_net,
        source=(
            "DEMO ORCHESTRATION -- these are real bookings against the same provider directory shown on the "
            "Hire Services page, auto-triggered by the same adaptive schedule/revenue logic used elsewhere in "
            "this app, but no real crew is dispatched and no real produce is sold (same DEMO convention as "
            "/api/book-service and /api/place-order). Costs use each provider's listed price_label parsed "
            "directly, not a separately negotiated managed-service rate."
        ),
    )


try:
    with open("data_provenance.json") as f:
        DATA_PROVENANCE = json.load(f)
except FileNotFoundError:
    DATA_PROVENANCE = {}

try:
    with open("crop_classifier_meta.json") as f:
        CLASSIFIER_META = json.load(f)
except FileNotFoundError:
    CLASSIFIER_META = {}

# Simulation-study evidence (see run_validation_simulation.py) -- real
# results from actually running the app's own recommendation/yield/pest
# code across many crop x location x soil-draw combinations, not hand-typed
# numbers. Regenerate with: python3 run_validation_simulation.py
try:
    with open("validation_results.json") as f:
        VALIDATION_RESULTS = json.load(f)
except FileNotFoundError:
    VALIDATION_RESULTS = None

# Trained regressors for yield growth and pest risk (see
# generate_yield_pest_dataset.py — run it once before starting the app).
# Ground-truth labels for these two are synthetically generated from
# domain-based agronomic formulas, since no public measured dataset of
# "soil+weather -> actual yield/pest outcome" exists for these crops — but
# the models themselves are real, trained scikit-learn RandomForestRegressors,
# not formulas evaluated live.
try:
    yield_model = joblib.load("yield_model.joblib")
    pest_model = joblib.load("pest_model.joblib")
    with open("yield_pest_model_meta.json") as f:
        YIELD_PEST_META = json.load(f)
except FileNotFoundError:
    yield_model = None
    pest_model = None
    YIELD_PEST_META = {}


# fetch_weather / fetch_climate_trend / fetch_ndvi are three independent
# external API calls -- called one after another they add up to most of a
# page's load time. They don't depend on each other's results, so running
# them concurrently cuts wall-clock time to roughly the slowest single call
# instead of the sum of all three (on top of the response caching each of
# those modules already does).
def fetch_external_data(lat, lon, seed, days=14, want_climate=False, want_ndvi=True):
    with ThreadPoolExecutor(max_workers=3) as pool:
        weather_future = pool.submit(fetch_weather, days=days, seed=seed, lat=lat, lon=lon)
        climate_future = pool.submit(fetch_climate_trend, lat=lat, lon=lon) if want_climate else None
        ndvi_future = pool.submit(fetch_ndvi, lat=lat, lon=lon) if want_ndvi else None
        return dict(
            weather_result=weather_future.result(),
            climate=climate_future.result() if climate_future else None,
            ndvi=ndvi_future.result() if ndvi_future else None,
        )


def simulate_sensor_reading(crop, drift_seed=None):
    """
    Simulates an ESP32 soil probe (NPK + pH). In production this value comes
    from the real sensor over MQTT/HTTP; here we generate a plausible
    reading *near* the crop's ideal (with random deficiency/excess) so the
    recommendation engine has something realistic to react to.
    """
    rng = random.Random(drift_seed)
    ideal = CROP_TARGETS[crop]
    return dict(
        N=round(max(0, ideal["N"] * rng.uniform(0.55, 1.05)), 1),
        P=round(max(0, ideal["P"] * rng.uniform(0.55, 1.05)), 1),
        K=round(max(0, ideal["K"] * rng.uniform(0.55, 1.05)), 1),
        ph=round(ideal["ph"] + rng.uniform(-0.6, 0.6), 2),
        soil_moisture=round(rng.uniform(25, 70), 1),  # % VWC, illustrative
    )


def rain_window(weather, days=3):
    """
    The `days` entries closest to today, chosen by actual date.

    This matters because the two weather modes run in OPPOSITE directions:
    NASA POWER publishes with a few days' lag, so a live series is the last 14
    days of RECORDED weather (oldest first), while the simulated fallback
    generates the next 14 days. A fixed slice like weather[:3] therefore meant
    "the next 3 days" in fallback mode but "about two weeks ago" on live data,
    which is how a rain warning ended up quoting a date well in the past.
    Selecting by date keeps the window meaning the same in both modes.
    """
    today = datetime.date.today()
    return sorted(weather, key=lambda w: abs((datetime.date.fromisoformat(w["date"]) - today).days))[:days]


def recommend(crop, sensor, weather):
    """Core decision logic: soil gap vs crop target, adjusted by rain risk."""
    ideal = CROP_TARGETS[crop]
    gap = {nutrient: round(ideal[nutrient] - sensor[nutrient], 1) for nutrient in ("N", "P", "K")}

    # heavy rain (>=10mm) within the 3 days nearest today -> hold off applying,
    # because fertilizer on saturated ground leaches away before uptake
    upcoming_rain = next((w for w in rain_window(weather, 3) if w["rainfall"] >= 10), None)

    lines = []
    action = "apply"
    if max(gap.values()) <= 0:
        action = "hold"
        lines.append("Soil N/P/K is already at or above target for this crop — no fertilizer needed this cycle.")
    else:
        deficient = {k: v for k, v in gap.items() if v > 0}
        top = max(deficient, key=deficient.get)
        lines.append(
            f"Soil is short on {', '.join(f'{k} by {v}kg/ha' for k, v in deficient.items())}. "
            f"{top} is the biggest gap."
        )
        if upcoming_rain:
            action = "wait"
            rain_day = datetime.date.fromisoformat(upcoming_rain["date"])
            if rain_day < datetime.date.today():
                lines.append(
                    f"Hold off — {upcoming_rain['date']} recorded {upcoming_rain['rainfall']}mm of rain, so the "
                    f"soil is likely still saturated and fertilizer applied now risks leaching away before the "
                    f"crop absorbs it. Wait for the ground to drain."
                )
            else:
                lines.append(
                    f"Hold off — {upcoming_rain['date']} looks like {upcoming_rain['rainfall']}mm rain — "
                    f"applying now risks the fertilizer washing out before the crop absorbs it. Apply the day after."
                )
        else:
            lines.append("No heavy rain in the next 3 days — safe window to apply now.")

    if sensor["ph"] < ideal["ph"] - 0.4:
        lines.append(f"Soil pH ({sensor['ph']}) is lower than ideal ({ideal['ph']}) — consider lime to raise it.")
    elif sensor["ph"] > ideal["ph"] + 0.4:
        lines.append(f"Soil pH ({sensor['ph']}) is higher than ideal ({ideal['ph']}) — consider sulfur-based amendment.")

    return dict(action=action, gap=gap, reason=lines)


# Typical published days-to-harvest per crop (Thailand agronomic averages —
# these are reference cycle lengths, not a measurement of any specific field,
# since there's no real-time planting-date tracking in this prototype).
# For the annual crops this is planting -> harvest. For the perennial TREE
# crops (coconut, coffee, mango, durian, mangosteen, longan) a "cycle" is
# flowering -> ripe fruit, since the tree lives for years and there is no
# planting date to count from. Every crop the dashboard offers needs an entry
# here -- a missing key silently fell back to a generic 120 days, which also
# skewed that crop's projected-yield denominator.
CROP_CYCLE_DAYS = {
    "rice": 120, "cassava": 300, "corn": 100, "sugarcane": 365,
    "banana": 300, "durian": 135, "mangosteen": 150, "longan": 150,
    "coconut": 360, "coffee": 250, "mango": 140,
}


def simulate_yield_forecast(crop, sensor, weather, ndvi=None, days=14):
    """
    Predicts daily growth % with a TRAINED RandomForestRegressor (see
    generate_yield_pest_dataset.py) -- not a formula evaluated live. The
    model's ground-truth training labels are synthetically generated from
    domain-based agronomic rules (since no public dataset of "soil+weather
    -> measured crop growth" exists for these Thailand-specific crops), but
    the prediction step itself is a real trained model doing inference on
    the SAME live soil + live NASA POWER weather data driving the rest of
    the app -- not the formula re-run at request time.

    If real MODIS NDVI is available (see ndvi_source.py) for this field's
    coordinates, it's blended in as an independent real-measured adjustment:
    NDVI is a genuine satellite reading of actual canopy vigor, so a low
    reading pulls the projection down (and a high one nudges it up) relative
    to what the synthetic-label model alone would say -- this keeps the
    output from resting on the synthetic training data by itself.
    """
    ideal = CROP_TARGETS[crop]
    cycle_days = CROP_CYCLE_DAYS.get(crop, 120)
    npk_fulfillment = sum(min(1.0, sensor[n] / ideal[n]) for n in ("N", "P", "K")) / 3
    ph_gap = abs(sensor["ph"] - ideal["ph"])
    ph_factor = max(0.5, 1 - ph_gap / 3)
    nutrient_score = round(npk_fulfillment * ph_factor, 3)

    import pandas as pd

    cumulative = 0.0
    forecast = []
    for w in weather[:days]:
        feat = pd.DataFrame([[sensor["N"], sensor["P"], sensor["K"], ideal["N"], ideal["P"], ideal["K"],
                               ideal["ph"], sensor["ph"], w["temp"], w["humidity"], cycle_days]],
                             columns=["N", "P", "K", "target_N", "target_P", "target_K", "target_ph",
                                      "ph", "temp", "humidity", "cycle_days"])
        daily_growth = round(max(0.0, float(yield_model.predict(feat)[0])), 3) if yield_model else 0.0
        cumulative += daily_growth
        forecast.append(dict(
            date=w["date"],
            daily_growth_pct=daily_growth,
            cumulative_growth_pct=round(cumulative, 2),
        ))

    base_daily_pct = 100.0 / cycle_days
    avg_daily_growth = cumulative / max(1, len(forecast))
    projected_yield_pct = round(min(100, (avg_daily_growth / base_daily_pct) * 100), 1)

    # --- NDVI blend (real satellite signal, independent of the synthetic-label model) ---
    ndvi_note = "No real satellite scene was available for this location/date (see NDVI card below) -- " \
                "projection is the trained model's soil+weather output alone, unadjusted."
    if ndvi and ndvi.get("available") and ndvi.get("ndvi") is not None:
        # crude, transparent mapping: healthy full-canopy NDVI (~0.75+) -> neutral/slightly positive;
        # bare/stressed canopy (<=0.2) -> meaningfully discounted. Clamped so one signal can't dominate.
        ndvi_val = ndvi["ndvi"]
        adjustment = max(0.75, min(1.1, 0.55 + ndvi_val * 0.75))
        adjusted_yield_pct = round(min(100, projected_yield_pct * adjustment), 1)
        ndvi_note = (
            f"Adjusted by real MODIS NDVI={ndvi_val} ({ndvi['vigor_label']}, composite date "
            f"{ndvi['composite_date']}) -> ×{round(adjustment, 3)} multiplier applied to the trained "
            f"model's raw {projected_yield_pct}% output."
        )
        projected_yield_pct_raw = projected_yield_pct
        projected_yield_pct = adjusted_yield_pct
    else:
        projected_yield_pct_raw = projected_yield_pct

    return dict(
        source=f"TRAINED MODEL (RandomForestRegressor, holdout R²={YIELD_PEST_META.get('yield_r2', '?')}, "
               f"trained on {YIELD_PEST_META.get('yield_rows', '?')} synthetic rows -- ground-truth labels are "
               f"generated from domain agronomic formulas, not measured field outcomes, since no public dataset "
               f"of that exists for these crops. Inference runs on live soil + live NASA POWER weather. No "
               f"physical yield sensor, drone, or plant-counting camera built.) blended with real satellite "
               f"NDVI when available -- {ndvi_note}",
        cycle_days=cycle_days,
        nutrient_score_pct=round(nutrient_score * 100, 1),
        projected_yield_pct=projected_yield_pct,
        projected_yield_pct_model_only=projected_yield_pct_raw,
        ndvi_note=ndvi_note,
        avg_daily_growth_pct=round(avg_daily_growth, 3),
        forecast=forecast,
    )


def simulate_pest_risk(weather):
    """
    Predicts a pest/disease risk score per day with a TRAINED
    RandomForestRegressor (see generate_yield_pest_dataset.py) -- not a
    formula evaluated live. Ground-truth training labels encode a
    well-established agronomic pattern (warm+humid+wet conditions raise
    fungal/insect pressure -- the standard trigger real crop disease-forecast
    models use), synthetically generated since no public measured
    pest-outbreak dataset exists for these crops. Inference runs on real
    live NASA POWER humidity/temp/rain. No physical pest camera or trap
    exists in this prototype (per hackathon rules, hardware is visualized,
    not built).
    """
    import pandas as pd

    forecast = []
    for w in weather:
        humidity, temp, rain = w["humidity"], w["temp"], w["rainfall"]
        feat = pd.DataFrame([[humidity, temp, rain]], columns=["humidity", "temp", "rainfall"])
        score = round(min(100, max(0, float(pest_model.predict(feat)[0]))), 1) if pest_model else 0.0
        level = "low" if score < 35 else "moderate" if score < 65 else "high"
        forecast.append(dict(date=w["date"], risk_score=score, level=level,
                              humidity_component=humidity, temp_component=temp, rain_component=rain))

    overall_score = round(sum(f["risk_score"] for f in forecast) / max(1, len(forecast)), 1)
    overall_level = "low" if overall_score < 35 else "moderate" if overall_score < 65 else "high"
    return dict(
        source=f"TRAINED MODEL (RandomForestRegressor, holdout R²={YIELD_PEST_META.get('pest_r2', '?')}, "
               f"trained on {YIELD_PEST_META.get('pest_rows', '?')} synthetic rows -- ground-truth labels are "
               f"generated from domain agronomic formulas, not measured pest-outbreak data, since no public "
               f"dataset of that exists for these crops. Inference runs on live NASA POWER weather. No physical "
               f"pest camera or trap built.)",
        overall_score=overall_score,
        overall_level=overall_level,
        forecast=forecast,
    )


def estimate_inspection_readiness(crop, sensor, pest_risk):
    """
    Early-warning composite for the urban-compliance persona: how likely is
    this plot to look healthy (not "dead, stunted, or abandoned" -- the LAO
    inspector's own stated criteria) if checked today. Built from the SAME
    live weather + simulated-soil numbers as the rest of the app -- not a
    separate model, and explicitly not a certified inspection outcome.
    """
    ideal = CROP_TARGETS[crop]
    npk_fulfillment = sum(min(1.0, sensor[n] / ideal[n]) for n in ("N", "P", "K")) / 3
    ph_gap = abs(sensor["ph"] - ideal["ph"])
    ph_factor = max(0.5, 1 - ph_gap / 3)
    nutrient_pct = round(npk_fulfillment * ph_factor * 100, 1)
    pest_penalty = round(pest_risk["overall_score"] * 0.35, 1)
    score = max(0.0, min(100.0, round(nutrient_pct - pest_penalty, 1)))

    if score >= 70:
        level, note = "likely_pass", ("Soil-nutrient and weather-stress signals look healthy enough that a "
                                       "routine check likely wouldn't flag this plot.")
    elif score >= 40:
        level, note = "borderline", ("Some nutrient or weather-stress signal present — worth a site visit or "
                                      "extra care before an inspection, not an emergency yet.")
    else:
        level, note = "at_risk", ("Meaningful nutrient deficiency and/or high pest/stress-weather conditions — "
                                   "real risk of trees looking stunted or stressed if inspected soon. Act now.")

    return dict(
        score=score, level=level, note=note,
        nutrient_sufficiency_pct=nutrient_pct, pest_stress_penalty=pest_penalty,
        source=("HEURISTIC COMPOSITE (soil-nutrient sufficiency vs. this crop's target, minus a weather-driven "
                 "pest/stress penalty -- both computed from this session's live NASA POWER weather + simulated "
                 "soil reading) -- an early-warning estimate, NOT a certified inspection outcome. The LAO's own "
                 "in-person visual check (dead/stunted/abandoned trees, working irrigation) is the real "
                 "determinant. Cross-check with the photo leaf-health tool below using an actual photo of the plot."),
    )


RAIN_THRESHOLD_MM = 5  # rain at/above this covers irrigation and risks washing out fertilizer


def adaptive_schedule(crop, sensor, weather):
    """
    14-day day-by-day task list: for each day, decide whether to water and/or
    fertilize.
      - Water: skipped on any day with >= RAIN_THRESHOLD_MM forecast rain
        (rain covers it — no need to irrigate).
      - Fertilize: dosed out across dry days only (same rain threshold),
        front-loaded, so the remaining N gap gets applied before it's needed,
        without wasting it to rain runoff.
    """
    ideal = CROP_TARGETS[crop]
    remaining_n = max(0, ideal["N"] - sensor["N"])
    dry_days = [w for w in weather if w["rainfall"] < RAIN_THRESHOLD_MM]
    per_day = remaining_n / max(1, len(dry_days))
    schedule = []
    for w in weather:
        rain = w["rainfall"]
        will_rain = rain >= RAIN_THRESHOLD_MM
        water = not will_rain  # rain covers watering -> skip it

        if not will_rain and remaining_n > 0.5:
            dose = round(min(per_day, remaining_n), 1)
            remaining_n -= dose
        else:
            dose = 0.0
        fertilize = dose > 0

        if will_rain:
            note = f"Rain expected ({rain}mm) — skip watering, skip fertilizing"
            decision, prompt = "rain_skip", f"Rain expected ({rain}mm) — skip today?"
        elif fertilize and water:
            note = f"Water + apply {dose}kg/ha fertilizer"
            decision, prompt = "apply", f"Apply {dose}kg/ha fertilizer + water today?"
        elif water:
            note = "Water only — soil nutrients on track"
            decision, prompt = "water_only", "Water only today — nutrients on track. Done?"
        else:
            note = "Nothing needed today"
            decision, prompt = "skip", "Nothing needed today — confirm skip?"

        schedule.append(dict(
            date=w["date"], rainfall=rain,
            water=water, fertilize=fertilize, dose_kg_ha=dose, note=note,
            decision=decision, prompt=prompt,
        ))
    return schedule


# Reference price used to translate "kg of fertilizer avoided from washing out"
# into a THB figure -- Urea 46-0-0 from the Order Supplies catalog (illustrative
# Thailand market pricing, same honesty caveat as the rest of marketplace_data.py
# -- not a live price feed).
FERTILIZER_PRICE_PER_KG_THB = round(520 / 25, 2)


def estimate_incentive_savings(schedule):
    """
    Real derived calculation, not a fabricated number: compares the adaptive
    rain-aware schedule actually shown (which never fertilizes on a rainy
    day) against a naive baseline that spreads the SAME total dose evenly
    across all 14 days regardless of weather. Any naive-schedule dose that
    would land on a rainy day is counted as washed out before the crop can
    absorb it -- a standard, well-documented agronomic effect (this is
    exactly why the adaptive schedule avoids those days in the first
    place), not something invented for this feature. The THB figure is an
    illustrative conversion using the Order Supplies catalog's reference
    fertilizer price, meant to make the benefit legible to a farmer, not a
    guaranteed real-world saving.
    """
    n_days = len(schedule)
    if not n_days:
        return dict(wasted_kg_avoided=0.0, money_saved_thb=0, price_per_kg_thb=FERTILIZER_PRICE_PER_KG_THB,
                     method="No schedule data.")
    total_dose = sum(s["dose_kg_ha"] for s in schedule)
    naive_daily = total_dose / n_days
    wasted_kg = sum(naive_daily for s in schedule if s["rainfall"] >= RAIN_THRESHOLD_MM)
    money_saved = round(wasted_kg * FERTILIZER_PRICE_PER_KG_THB)
    return dict(
        wasted_kg_avoided=round(wasted_kg, 1),
        money_saved_thb=money_saved,
        price_per_kg_thb=FERTILIZER_PRICE_PER_KG_THB,
        method=(
            "Derived comparison: this adaptive rain-aware schedule vs. a naive fixed-daily-dose baseline "
            "over the same 14 days -- rainy-day doses in the baseline are counted as washed-out waste. "
            "THB conversion uses the Urea 46-0-0 reference price from the Order Supplies catalog "
            "(illustrative Thailand market pricing, not a live price feed)."
        ),
    )


# Real coordinates for Thailand provinces relevant to these crops (rice belt
# in the central plains/Isaan, durian/mangosteen/longan orchards in the east
# and north, etc.) -- these are actual real-world lat/lon, not made up, so
# picking one and calling NASA POWER with it returns genuinely real weather
# for that specific place rather than one fixed Bangkok coordinate for all
# of Thailand.
THAILAND_LOCATIONS = {
    "bangkok": {"label": "Bangkok (Central Plains)", "lat": 13.7563, "lon": 100.5018},
    "chiang_mai": {"label": "Chiang Mai (North)", "lat": 18.7883, "lon": 98.9853},
    "chiang_rai": {"label": "Chiang Rai (North)", "lat": 19.9105, "lon": 99.8406},
    "khon_kaen": {"label": "Khon Kaen (Isaan / Northeast)", "lat": 16.4419, "lon": 102.8360},
    "nakhon_ratchasima": {"label": "Nakhon Ratchasima / Korat (Isaan)", "lat": 14.9799, "lon": 102.0977},
    "ubon_ratchathani": {"label": "Ubon Ratchathani (Isaan)", "lat": 15.2287, "lon": 104.8567},
    "chanthaburi": {"label": "Chanthaburi (East — durian/mangosteen belt)", "lat": 12.6113, "lon": 102.1039},
    "rayong": {"label": "Rayong (East — durian belt)", "lat": 12.6813, "lon": 101.2816},
    "surat_thani": {"label": "Surat Thani (South)", "lat": 9.1382, "lon": 99.3215},
    "songkhla": {"label": "Songkhla (South)", "lat": 7.1897, "lon": 100.5951},
    "nakhon_si_thammarat": {"label": "Nakhon Si Thammarat (South — longan/durian)", "lat": 8.4304, "lon": 99.9631},
    "lamphun": {"label": "Lamphun (North — longan belt)", "lat": 18.5745, "lon": 99.0087},
}
DEFAULT_LOCATION = "bangkok"


@app.route("/")
def index():
    return render_template("index.html", crops=CROPS, locations=THAILAND_LOCATIONS,
                            default_location=DEFAULT_LOCATION, active="dashboard")


@app.route("/data-sources")
def data_sources_page():
    """
    One consolidated page for provenance. This used to be a card at the bottom
    of the dashboard, where it competed with the actual decision output; the
    honesty story is stronger as its own destination that a judge can be sent
    straight to.
    """
    return render_template("data_sources.html", crops=CROPS, locations=THAILAND_LOCATIONS,
                            default_location=DEFAULT_LOCATION, urban_crops=URBAN_CROPS,
                            land_tax_source=LAND_TAX_BANDS_SOURCE, active="data_sources")


@app.route("/order")
def order_page():
    return render_template("order.html", crops=CROPS, products=PRODUCTS, active="order")


@app.route("/api/recommended-products")
def api_recommended_products():
    """
    Given the current crop's soil gap (same numbers already shown on the
    dashboard), return which catalog product ids actually close that gap --
    so "Order Supplies" isn't a generic storefront, it's tied to the real
    recommendation.
    """
    crop = request.args.get("crop", CROPS[0])
    seed = request.args.get("seed", type=int)
    if crop not in CROP_TARGETS:
        return jsonify(error="unknown crop"), 400

    sensor = simulate_sensor_reading(crop, drift_seed=seed)
    ideal = CROP_TARGETS[crop]
    gap = {n: round(ideal[n] - sensor[n], 1) for n in ("N", "P", "K")}
    deficient = [n for n, v in gap.items() if v > 0]

    ids = []
    for n in deficient:
        ids.extend(NUTRIENT_TO_PRODUCTS.get(n, []))
    if sensor["ph"] < ideal["ph"] - 0.4:
        ids.extend(NUTRIENT_TO_PRODUCTS.get("ph_low", []))
    elif sensor["ph"] > ideal["ph"] + 0.4:
        ids.extend(NUTRIENT_TO_PRODUCTS.get("ph_high", []))
    seen = set()
    ordered_ids = [i for i in ids if not (i in seen or seen.add(i))]

    return jsonify(crop=crop, gap=gap, recommended_product_ids=ordered_ids)


@app.route("/api/place-order", methods=["POST"])
def api_place_order():
    """
    DEMO ONLY: no real payment processing or supplier integration --
    this generates a mock order confirmation so the "buy tools/fertilizer"
    flow can be demoed end-to-end for judges without wiring up real money.
    """
    payload = request.get_json(force=True, silent=True) or {}
    items = payload.get("items", [])
    if not items:
        return jsonify(error="cart is empty"), 400
    total = sum(i.get("price_thb", 0) * i.get("qty", 0) for i in items)
    order_id = f"SF-{random.randint(100000, 999999)}"
    return jsonify(
        status="confirmed_demo",
        note="DEMO ORDER — no real payment was processed, no real supplier was contacted.",
        order_id=order_id,
        total_thb=total,
        est_delivery="2-4 business days (illustrative)",
    )


@app.route("/services")
def services_page():
    return render_template("services.html", service_types=SERVICE_TYPES, providers=PROVIDERS,
                            locations=THAILAND_LOCATIONS, active="services")


@app.route("/api/book-service", methods=["POST"])
def api_book_service():
    """
    DEMO ONLY: no real booking/dispatch system behind this -- generates a
    mock booking confirmation so the "hire help" flow can be demoed
    end-to-end. A real deployment needs actual vetted labor partners.
    """
    payload = request.get_json(force=True, silent=True) or {}
    provider = payload.get("provider_name")
    service = payload.get("service_key")
    if not provider or not service:
        return jsonify(error="missing provider or service"), 400
    booking_id = f"SVC-{random.randint(100000, 999999)}"
    return jsonify(
        status="confirmed_demo",
        note="DEMO BOOKING — no real provider was contacted, this is a sample directory.",
        booking_id=booking_id,
    )


@app.route("/api/dashboard")
def api_dashboard():
    crop = request.args.get("crop", CROPS[0])
    seed = request.args.get("seed", type=int)
    if crop not in CROP_TARGETS:
        return jsonify(error="unknown crop"), 400

    # location: either real browser geolocation (lat/lon passed straight
    # through from navigator.geolocation on the user's device -- genuinely
    # real, not simulated) or a picked Thai province with real coordinates.
    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    loc_key = request.args.get("location")
    if lat is not None and lon is not None:
        location_label = request.args.get("location_label", "Your current location")
        location_source = "real (browser geolocation)"
    else:
        loc = THAILAND_LOCATIONS.get(loc_key, THAILAND_LOCATIONS[DEFAULT_LOCATION])
        lat, lon = loc["lat"], loc["lon"]
        location_label = loc["label"]
        location_source = "real coordinates (picked from dropdown)"

    sensor = simulate_sensor_reading(crop, drift_seed=seed)
    ext = fetch_external_data(lat, lon, seed, want_climate=True, want_ndvi=True)
    weather_result, climate, ndvi = ext["weather_result"], ext["climate"], ext["ndvi"]
    weather = weather_result["data"]
    rec = recommend(crop, sensor, weather)
    schedule = adaptive_schedule(crop, sensor, weather)
    incentive = estimate_incentive_savings(schedule)
    yield_forecast = simulate_yield_forecast(crop, sensor, weather, ndvi=ndvi)
    pest_risk = simulate_pest_risk(weather)
    line_push = send_line_notification(crop, rec["action"], rec["reason"])

    # suitability check via the trained classifier (secondary signal)
    import pandas as pd
    latest_weather = rain_window(weather, 1)[0]
    feat = pd.DataFrame(
        # nearest-to-today reading, not weather[0] -- on live NASA POWER data
        # index 0 is the OLDEST day in the series (see rain_window docstring)
        [[sensor["N"], sensor["P"], sensor["K"], latest_weather["temp"], latest_weather["humidity"],
          sensor["ph"], latest_weather["rainfall"]]],
        columns=["N", "P", "K", "temperature", "humidity", "ph", "rainfall"],
    )
    predicted_best_fit = clf.predict(feat)[0]

    return jsonify(
        crop=crop,
        sensor=sensor,
        sensor_source="SIMULATED (no physical ESP32 sensor built — hackathon rules require a mockup, not a build)",
        target=CROP_TARGETS[crop],
        weather=weather,
        weather_source=weather_result["source"],
        weather_request_url=weather_result["url"],
        climate_trend=climate,
        recommendation=rec,
        schedule=schedule,
        predicted_best_fit_crop=predicted_best_fit,
        data_provenance=DATA_PROVENANCE.get(crop, {"n_rows": 0, "sources": ["unknown"]}),
        line_push=line_push,
        yield_forecast=yield_forecast,
        pest_risk=pest_risk,
        ndvi=ndvi,
        incentive=incentive,
        location=dict(label=location_label, lat=lat, lon=lon, source=location_source),
    )


@app.route("/evidence")
def evidence_page():
    return render_template(
        "evidence.html", active="evidence",
        validation=VALIDATION_RESULTS, classifier_meta=CLASSIFIER_META,
        yield_pest_meta=YIELD_PEST_META,
    )


@app.route("/compliance")
def compliance_page():
    return render_template(
        "compliance.html", active="compliance",
        urban_crops=URBAN_CROPS, density_table=URBAN_CROP_DENSITY, density_source=URBAN_DENSITY_SOURCE,
        locations=THAILAND_LOCATIONS, default_location=DEFAULT_LOCATION,
    )


@app.route("/api/compliance-plan")
def api_compliance_plan():
    """
    Urban-landowner persona: given a plot size (rai) and crop, returns the
    legal minimum planting density, a minimal-care 14-day schedule (same
    adaptive engine as the main dashboard, just framed as "keep it alive for
    least cost" rather than "maximize yield"), and an inspection-readiness
    estimate -- see estimate_inspection_readiness() for exactly what that
    is and isn't.
    """
    crop = request.args.get("crop", URBAN_CROPS[0])
    if crop not in URBAN_CROP_DENSITY:
        return jsonify(error="unknown urban-compliance crop"), 400

    rai = max(0.1, request.args.get("rai", 1.0, type=float) or 1.0)
    seed = request.args.get("seed", type=int)

    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    loc_key = request.args.get("location")
    if lat is not None and lon is not None:
        location_label = request.args.get("location_label", "Your plot")
        location_source = "real (browser geolocation)"
    else:
        loc = THAILAND_LOCATIONS.get(loc_key, THAILAND_LOCATIONS[DEFAULT_LOCATION])
        lat, lon = loc["lat"], loc["lon"]
        location_label = loc["label"]
        location_source = "real coordinates (picked from dropdown)"

    density = URBAN_CROP_DENSITY[crop]
    min_trees_required = math.ceil(density["min_trees_per_rai"] * rai)
    suggested_trees = math.ceil(min_trees_required * 1.1)  # +10% buffer for natural loss/inspection margin

    assessed_value = request.args.get("assessed_value", type=float)
    years_vacant = request.args.get("years_vacant", 0, type=int)
    tax_comparison = compute_tax_comparison(assessed_value, years_vacant) if assessed_value and assessed_value > 0 else None
    revenue = estimate_crop_revenue(crop, suggested_trees)

    sensor = simulate_sensor_reading(crop, drift_seed=seed)
    ext = fetch_external_data(lat, lon, seed, want_climate=False, want_ndvi=True)
    weather_result, ndvi = ext["weather_result"], ext["ndvi"]
    weather = weather_result["data"]
    rec = recommend(crop, sensor, weather)
    schedule = adaptive_schedule(crop, sensor, weather)
    pest_risk = simulate_pest_risk(weather)
    readiness = estimate_inspection_readiness(crop, sensor, pest_risk)

    total_dose_kg = round(sum(s["dose_kg_ha"] for s in schedule), 1)
    total_cost_thb = round(total_dose_kg * FERTILIZER_PRICE_PER_KG_THB)
    annualized_care_cost_thb = round(total_cost_thb * (365 / 14))

    net_annual_benefit_thb = None
    if tax_comparison is not None:
        net_annual_benefit_thb = round(
            tax_comparison["tax_savings_thb"] + revenue["annual_revenue_thb"] - annualized_care_cost_thb
        )

    return jsonify(
        crop=crop, rai=rai,
        density_required_per_rai=density["min_trees_per_rai"],
        min_trees_required=min_trees_required,
        suggested_trees=suggested_trees,
        density_source=URBAN_DENSITY_SOURCE,
        sensor=sensor,
        sensor_source="SIMULATED (no physical sensor built -- same honesty note as the main dashboard)",
        target=CROP_TARGETS[crop],
        weather=weather, weather_source=weather_result["source"], weather_request_url=weather_result["url"],
        ndvi=ndvi,
        recommendation=rec,
        schedule=schedule,
        total_dose_kg_14d=total_dose_kg,
        total_cost_thb_14d=total_cost_thb,
        annualized_care_cost_thb=annualized_care_cost_thb,
        pest_risk=pest_risk,
        readiness=readiness,
        tax_comparison=tax_comparison,
        revenue=revenue,
        net_annual_benefit_thb=net_annual_benefit_thb,
        location=dict(label=location_label, lat=lat, lon=lon, source=location_source),
    )


@app.route("/managed")
def managed_page():
    return render_template(
        "managed.html", active="managed",
        urban_crops=URBAN_CROPS, locations=THAILAND_LOCATIONS, default_location=DEFAULT_LOCATION,
        platform_fee_pct=round(PLATFORM_COMMISSION_PCT * 100, 1),
    )


@app.route("/api/managed-plan")
def api_managed_plan():
    """
    Fully-managed persona: same inputs as /api/compliance-plan, but instead
    of returning a decision for the landowner to act on, this auto-dispatches
    every step (planting, irrigation setup, fertilizing/care, harvest) as
    real bookings against the Services marketplace and projects the crop
    sale -- see build_managed_plan() for exactly what is and isn't real here.
    """
    crop = request.args.get("crop", URBAN_CROPS[0])
    if crop not in URBAN_CROP_DENSITY:
        return jsonify(error="unknown urban-compliance crop"), 400

    rai = max(0.1, request.args.get("rai", 1.0, type=float) or 1.0)
    seed = request.args.get("seed", type=int)

    lat = request.args.get("lat", type=float)
    lon = request.args.get("lon", type=float)
    loc_key = request.args.get("location")
    if lat is not None and lon is not None:
        location_label = request.args.get("location_label", "Your plot")
        location_source = "real (browser geolocation)"
    else:
        loc = THAILAND_LOCATIONS.get(loc_key, THAILAND_LOCATIONS[DEFAULT_LOCATION])
        lat, lon = loc["lat"], loc["lon"]
        location_label = loc["label"]
        location_source = "real coordinates (picked from dropdown)"

    density = URBAN_CROP_DENSITY[crop]
    min_trees_required = math.ceil(density["min_trees_per_rai"] * rai)
    suggested_trees = math.ceil(min_trees_required * 1.1)

    assessed_value = request.args.get("assessed_value", type=float)
    years_vacant = request.args.get("years_vacant", 0, type=int)
    tax_comparison = compute_tax_comparison(assessed_value, years_vacant) if assessed_value and assessed_value > 0 else None
    revenue = estimate_crop_revenue(crop, suggested_trees)

    sensor = simulate_sensor_reading(crop, drift_seed=seed)
    weather_result = fetch_weather(days=14, seed=seed, lat=lat, lon=lon)
    weather = weather_result["data"]
    schedule = adaptive_schedule(crop, sensor, weather)
    pest_risk = simulate_pest_risk(weather)
    readiness = estimate_inspection_readiness(crop, sensor, pest_risk)

    plan = build_managed_plan(crop, rai, suggested_trees, schedule, location_label, revenue, tax_comparison, seed=seed)

    return jsonify(
        crop=crop, rai=rai,
        min_trees_required=min_trees_required,
        suggested_trees=suggested_trees,
        readiness=readiness,
        revenue=revenue,
        tax_comparison=tax_comparison,
        plan=plan,
        location=dict(label=location_label, lat=lat, lon=lon, source=location_source),
    )


@app.route("/api/identify-pest", methods=["POST"])
def api_identify_pest():
    """
    Farmer uploads/takes a photo of a leaf with their phone -- no physical
    pest camera or trap hardware built (per hackathon rules). Runs a real,
    deterministic HSV color-heuristic analysis on the actual uploaded pixels
    (see pest_photo.py for exactly what this is and isn't).
    """
    file = request.files.get("photo")
    if not file or not file.filename:
        return jsonify(ok=False, error="No photo uploaded."), 400
    file_bytes = file.read()
    if not file_bytes:
        return jsonify(ok=False, error="Uploaded file was empty."), 400
    if len(file_bytes) > 8 * 1024 * 1024:
        return jsonify(ok=False, error="Photo is too large (max 8MB) — try a smaller image."), 400
    result = analyze_leaf_photo(file_bytes)
    return jsonify(result)


if __name__ == "__main__":
    # threaded=True: each visitor's request runs on its own thread, so
    # multiple people (e.g. you + a friend via ngrok) can load the site at
    # the same time without one person's request blocking another's, and
    # without one slow external API call (NASA POWER/MODIS) freezing the
    # whole server for everyone else.
    #
    # debug=False by default: Flask's debug mode's interactive traceback
    # console is a real remote-code-execution risk once the site is exposed
    # publicly (e.g. through ngrok) -- anyone who triggers an error could get
    # a live Python shell on your machine. It also auto-restarts the whole
    # server on any file change, which would disconnect everyone currently
    # using it. Set SMARTFARM_DEBUG=1 in the environment if you want the old
    # auto-reload/debugger behavior back for solo local development.
    debug_mode = os.environ.get("SMARTFARM_DEBUG") == "1"
    # host=0.0.0.0 + PORT from the environment: this is what lets the SAME
    # command run both locally (defaults to port 5000) and on a hosting
    # platform like Render, which assigns its own port via the PORT env var
    # and expects the app to listen on 0.0.0.0, not localhost-only.
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", debug=debug_mode, port=port, threaded=True)

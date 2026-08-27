"""
Validation simulation for the Smart Farm prototype.

WHAT THIS ACTUALLY DOES: imports and runs the real functions from app.py
(recommend(), adaptive_schedule(), estimate_incentive_savings(),
simulate_yield_forecast(), simulate_pest_risk()) across every crop x every
Thailand province in THAILAND_LOCATIONS x many random soil-sensor draws --
the exact same code path the live dashboard uses, not a reimplementation or
a mocked-up "demo" number. Weather is fetched once per province (real NASA
POWER data when this machine has internet, honestly-labeled simulated
fallback otherwise -- see each run's `weather_mode`).

WHAT THIS PROVES, PRECISELY:
  1. Decision-logic consistency: for every one of the N runs, the
     recommendation engine's action (apply/wait/hold) is cross-checked
     against the raw weather/soil numbers using an INDEPENDENT re-derivation
     (not just re-calling the same function) -- this is a real regression
     check that the decision logic never contradicts its own stated rule
     across a wide space of crops/locations/soil conditions.
  2. Fertilizer-waste avoidance: the adaptive rain-aware schedule vs. a
     naive fixed-daily-dose baseline, aggregated -- the same real
     calculation shown live on the dashboard's Rewards & Savings card, run
     here at scale instead of one session at a time.
  3. Trained-model holdout metrics (yield R², pest R², crop-classifier
     accuracy) are read from the actual saved model metadata files --
     not retyped from memory.

WHAT THIS DOES NOT PROVE: it does not prove the yield/pest NUMBERS match
real field outcomes -- those models are trained on synthetic domain-formula
labels (see README's honesty table), and no amount of re-running the same
formulas at scale changes that. This script proves the software behaves
correctly and consistently, and quantifies the fertilizer-waste-avoidance
benefit, which IS a real, verifiable property of the scheduling logic
itself. See the "Limitations" section written into validation_results.json.

Run:
    python3 run_validation_simulation.py

Writes validation_results.json, which /evidence reads and displays live in
the app (see app.py's api_evidence route).
"""
import datetime
import json
import statistics

from app import (
    CROPS, CROP_TARGETS, THAILAND_LOCATIONS, RAIN_THRESHOLD_MM,
    simulate_sensor_reading, recommend, adaptive_schedule, rain_window,
    estimate_incentive_savings, simulate_yield_forecast, simulate_pest_risk,
    YIELD_PEST_META,
)
from weather_source import fetch_weather

SEEDS_PER_CROP = 20  # random soil-sensor draws per (crop, location) pair


def independent_decision_check(rec, sensor, crop, weather):
    """
    Re-derives what the recommendation SHOULD be directly from the raw
    inputs, independently of recommend()'s own internal control flow, and
    compares to what recommend() actually returned. A mismatch here would
    be a real bug caught by this simulation, not a number that's true by
    definition.
    """
    ideal = CROP_TARGETS[crop]
    deficient = any((ideal[n] - sensor[n]) > 0 for n in ("N", "P", "K"))
    rain_soon = any(w["rainfall"] >= 10 for w in rain_window(weather, 3))
    if not deficient:
        expected = "hold"
    elif rain_soon:
        expected = "wait"
    else:
        expected = "apply"
    return expected == rec["action"], expected


def run():
    weather_cache = {}
    weather_modes = set()
    all_runs = []
    consistency_failures = []

    for loc_key, loc in THAILAND_LOCATIONS.items():
        wr = fetch_weather(days=14, seed=None, lat=loc["lat"], lon=loc["lon"])
        weather_cache[loc_key] = wr
        weather_modes.add("LIVE" if wr["source"].startswith("NASA POWER") else "SIMULATED_FALLBACK")

    for crop in CROPS:
        for loc_key, loc in THAILAND_LOCATIONS.items():
            weather = weather_cache[loc_key]["data"]
            for seed in range(SEEDS_PER_CROP):
                run_seed = hash((crop, loc_key, seed)) % 1_000_000
                sensor = simulate_sensor_reading(crop, drift_seed=run_seed)
                rec = recommend(crop, sensor, weather)
                schedule = adaptive_schedule(crop, sensor, weather)
                incentive = estimate_incentive_savings(schedule)
                yield_forecast = simulate_yield_forecast(crop, sensor, weather)
                pest_risk = simulate_pest_risk(weather)

                ok, expected = independent_decision_check(rec, sensor, crop, weather)
                if not ok:
                    consistency_failures.append(dict(crop=crop, location=loc_key, seed=run_seed,
                                                       actual=rec["action"], expected=expected))

                all_runs.append(dict(
                    crop=crop, location=loc_key, seed=run_seed,
                    action=rec["action"],
                    wasted_kg_avoided=incentive["wasted_kg_avoided"],
                    money_saved_thb=incentive["money_saved_thb"],
                    projected_yield_pct=yield_forecast["projected_yield_pct"],
                    pest_overall_score=pest_risk["overall_score"],
                    pest_overall_level=pest_risk["overall_level"],
                ))

    def agg(key):
        vals = [r[key] for r in all_runs]
        return dict(
            mean=round(statistics.mean(vals), 2),
            median=round(statistics.median(vals), 2),
            min=round(min(vals), 2),
            max=round(max(vals), 2),
            stdev=round(statistics.stdev(vals), 2) if len(vals) > 1 else 0.0,
        )

    action_counts = {}
    for r in all_runs:
        action_counts[r["action"]] = action_counts.get(r["action"], 0) + 1

    per_crop = {}
    for crop in CROPS:
        crop_runs = [r for r in all_runs if r["crop"] == crop]
        per_crop[crop] = dict(
            n_runs=len(crop_runs),
            avg_money_saved_thb=round(statistics.mean(r["money_saved_thb"] for r in crop_runs), 1),
            avg_projected_yield_pct=round(statistics.mean(r["projected_yield_pct"] for r in crop_runs), 1),
            avg_pest_score=round(statistics.mean(r["pest_overall_score"] for r in crop_runs), 1),
        )

    try:
        with open("crop_classifier_meta.json") as f:
            classifier_meta = json.load(f)
    except FileNotFoundError:
        classifier_meta = {"holdout_accuracy": None, "note": "run train_model.py first"}

    # Don't hardcode a claim about real-vs-synthetic training data -- read the
    # actual provenance file and report what's true right now. Whether any
    # crop has real (Kaggle-mirror) rows blended in depends on whether
    # fetch_real_crop_dataset.py was ever successfully run on a machine with
    # outbound internet access (it can't reach the mirrors from a sandboxed
    # dev environment, so until that script has been run for real, EVERY
    # crop is still synthetic-only -- this check is what keeps the evidence
    # page from claiming real data that isn't actually there).
    try:
        with open("data_provenance.json") as f:
            provenance = json.load(f)
        real_crops = sorted(
            crop for crop, info in provenance.items()
            if any("real_kaggle" in s for s in info.get("sources", []))
        )
        synthetic_crops = sorted(
            crop for crop, info in provenance.items()
            if crop not in real_crops
        )
    except FileNotFoundError:
        real_crops, synthetic_crops = [], []

    if real_crops:
        classifier_data_note = (
            f"Real Kaggle-mirror data blended in for: {', '.join(real_crops)}. "
            f"Still synthetic reference-range data for: {', '.join(synthetic_crops)} "
            f"(no public dataset exists for these Thailand-specific crops). See data_provenance.json."
        )
    else:
        classifier_data_note = (
            "Currently 100% synthetic reference-range data for every crop -- fetch_real_crop_dataset.py has "
            "not been successfully run yet (it needs outbound internet access to pull the real Kaggle mirror, "
            "which the original dev sandbox didn't have). Run it on a machine with internet, then re-run "
            "train_model.py, to blend in real data for the crops it covers (rice, maize, coconut, banana, "
            "mango). See data_provenance.json for the current per-crop source of every row."
        )

    results = dict(
        generated_at_utc=datetime.datetime.utcnow().isoformat() + "Z",
        n_runs=len(all_runs),
        n_crops=len(CROPS),
        n_locations=len(THAILAND_LOCATIONS),
        seeds_per_crop_location=SEEDS_PER_CROP,
        weather_modes_used=sorted(weather_modes),
        decision_consistency=dict(
            n_checked=len(all_runs),
            n_failures=len(consistency_failures),
            pass_rate_pct=round(100 * (len(all_runs) - len(consistency_failures)) / max(1, len(all_runs)), 2),
            failures_sample=consistency_failures[:10],
        ),
        action_distribution=action_counts,
        aggregate=dict(
            wasted_kg_avoided=agg("wasted_kg_avoided"),
            money_saved_thb=agg("money_saved_thb"),
            projected_yield_pct=agg("projected_yield_pct"),
            pest_overall_score=agg("pest_overall_score"),
        ),
        per_crop=per_crop,
        model_evidence=dict(
            yield_model_r2=YIELD_PEST_META.get("yield_r2"),
            yield_model_rows=YIELD_PEST_META.get("yield_rows"),
            pest_model_r2=YIELD_PEST_META.get("pest_r2"),
            pest_model_rows=YIELD_PEST_META.get("pest_rows"),
            crop_classifier_holdout_accuracy=classifier_meta.get("holdout_accuracy"),
            crop_classifier_test_rows=classifier_meta.get("n_test_rows"),
            crop_classifier_data_note=classifier_data_note,
            crop_classifier_has_real_data=bool(real_crops),
        ),
        limitations=[
            "Decision-logic consistency and fertilizer-waste-avoidance numbers are real, computed from the "
            "app's actual code across this simulation's runs -- not hand-picked or invented.",
            "Yield-growth and pest-risk model R^2 figures are real holdout metrics from actual scikit-learn "
            "training runs -- but the TRAINING LABELS those models learned from are synthetic (domain-formula "
            "generated), not measured field outcomes, since no public dataset of that exists for these "
            "Thailand-specific crops. A high R^2 here means the model fits the synthetic formula well, not "
            "that it matches real-world yield/pest outcomes.",
            "Crop-classifier accuracy is real holdout accuracy on the crop-recommendation dataset -- but check "
            "the 'Trained-Model Evidence' card above for whether any of that data is real Kaggle-mirror data "
            "yet, or still 100% synthetic reference-range data (this is read live from data_provenance.json, "
            "not assumed).",
            "This simulation validates that the SOFTWARE behaves correctly and consistently at scale, and "
            "quantifies the fertilizer-waste-avoidance benefit of rain-aware scheduling (a real, verifiable "
            "property of the scheduling logic itself) -- it is not a substitute for real-field agronomic trials.",
        ],
    )

    with open("validation_results.json", "w") as f:
        json.dump(results, f, indent=2)

    print(f"Ran {results['n_runs']} simulated configurations across {results['n_crops']} crops x "
          f"{results['n_locations']} locations.")
    print(f"Decision-logic consistency: {results['decision_consistency']['pass_rate_pct']}% "
          f"({results['decision_consistency']['n_failures']} failures)")
    print(f"Avg fertilizer waste avoided: {results['aggregate']['wasted_kg_avoided']['mean']}kg/ha "
          f"(~{results['aggregate']['money_saved_thb']['mean']} THB) per 14-day cycle")
    print("Wrote validation_results.json")


if __name__ == "__main__":
    run()

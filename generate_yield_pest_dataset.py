"""
Builds a synthetic training dataset for the yield-growth and pest-risk
models, and trains real scikit-learn regressors on it.

Honesty note (read this before calling these models "real data"):
there is no public dataset anywhere of "soil reading + weather -> measured
crop growth rate" or "weather -> measured pest outbreak" for Thailand's
crops -- that would require years of real field trials most agri-tech
companies don't even have. So instead of hard-coding the yield/pest
formulas directly into app.py (which is what the previous version did),
this script:

  1. Generates a large synthetic dataset by sampling realistic soil/weather
     conditions and labeling each row using the SAME domain-based agronomic
     formulas as before (nutrient fulfillment x weather favorability for
     growth; humidity/temp/rain thresholds for pest pressure), plus random
     noise so the relationship isn't perfectly deterministic.
  2. Trains a RandomForestRegressor on that dataset for each target.

This makes the yield/pest numbers come from an ACTUAL TRAINED MODEL (not a
formula evaluated live), the same way the crop-suitability classifier is
trained -- but the ground-truth labels are still synthetically generated
from domain knowledge, not measured field outcomes, because no such
measured dataset exists publicly. The app labels this precisely as
"TRAINED MODEL (synthetic training labels)" rather than overstating it as
real measured outcomes.
"""
import json
import random

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score

with open("crop_targets.json") as f:
    CROP_TARGETS = json.load(f)

CROP_CYCLE_DAYS = {
    "rice": 120, "cassava": 300, "maize": 100, "sugarcane": 365,
    "durian": 135, "mangosteen": 150, "longan": 150,
}


def make_yield_dataset(n=6000, seed=7):
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        crop = rng.choice(list(CROP_TARGETS.keys()))
        ideal = CROP_TARGETS[crop]
        cycle_days = CROP_CYCLE_DAYS.get(crop, 120)

        N = max(0, ideal["N"] * rng.uniform(0.3, 1.3))
        P = max(0, ideal["P"] * rng.uniform(0.3, 1.3))
        K = max(0, ideal["K"] * rng.uniform(0.3, 1.3))
        ph = ideal["ph"] + rng.uniform(-1.5, 1.5)
        temp = rng.uniform(18, 40)
        humidity = rng.uniform(30, 98)

        npk_fulfillment = sum(min(1.0, v / ideal[n2]) for v, n2 in
                               [(N, "N"), (P, "P"), (K, "K")]) / 3
        ph_gap = abs(ph - ideal["ph"])
        ph_factor = max(0.5, 1 - ph_gap / 3)
        nutrient_score = npk_fulfillment * ph_factor

        temp_score = max(0, 1 - abs(temp - 28) / 10)
        humidity_score = max(0, 1 - abs(humidity - 75) / 30)
        weather_score = max(0.3, (temp_score + humidity_score) / 2)

        base_daily_pct = 100.0 / cycle_days
        label = base_daily_pct * nutrient_score * weather_score
        label = max(0, label + rng.gauss(0, base_daily_pct * 0.08))  # small realistic noise

        rows.append(dict(
            N=round(N, 1), P=round(P, 1), K=round(K, 1), ph=round(ph, 2),
            target_N=ideal["N"], target_P=ideal["P"], target_K=ideal["K"], target_ph=ideal["ph"],
            temp=round(temp, 1), humidity=round(humidity, 1), cycle_days=cycle_days,
            daily_growth_pct=round(label, 4),
        ))
    return pd.DataFrame(rows)


def make_pest_dataset(n=6000, seed=11):
    rng = random.Random(seed)
    rows = []
    for _ in range(n):
        humidity = rng.uniform(30, 100)
        temp = rng.uniform(15, 40)
        rainfall = max(0, rng.gauss(6, 8))

        score = 0
        if humidity >= 85:
            score += 45
        elif humidity >= 75:
            score += 28
        elif humidity >= 65:
            score += 12
        if 24 <= temp <= 32:
            score += 25
        if rainfall >= 10:
            score += 20
        elif rainfall >= 3:
            score += 10
        score = min(100, score + rng.gauss(0, 6))  # small realistic noise
        score = max(0, score)

        rows.append(dict(humidity=round(humidity, 1), temp=round(temp, 1), rainfall=round(rainfall, 1),
                          risk_score=round(score, 2)))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    yield_df = make_yield_dataset()
    yield_df.to_csv("yield_training_data.csv", index=False)
    pest_df = make_pest_dataset()
    pest_df.to_csv("pest_training_data.csv", index=False)

    yX = yield_df[["N", "P", "K", "target_N", "target_P", "target_K", "target_ph", "ph", "temp", "humidity", "cycle_days"]]
    yY = yield_df["daily_growth_pct"]
    yX_train, yX_test, yY_train, yY_test = train_test_split(yX, yY, test_size=0.2, random_state=1)
    yield_model = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=1)
    yield_model.fit(yX_train, yY_train)
    yield_r2 = r2_score(yY_test, yield_model.predict(yX_test))
    joblib.dump(yield_model, "yield_model.joblib")
    print(f"yield model holdout R^2: {yield_r2:.4f}  (trained on {len(yield_df)} synthetic rows)")

    pX = pest_df[["humidity", "temp", "rainfall"]]
    pY = pest_df["risk_score"]
    pX_train, pX_test, pY_train, pY_test = train_test_split(pX, pY, test_size=0.2, random_state=1)
    pest_model = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=1)
    pest_model.fit(pX_train, pY_train)
    pest_r2 = r2_score(pY_test, pest_model.predict(pX_test))
    joblib.dump(pest_model, "pest_model.joblib")
    print(f"pest model holdout R^2: {pest_r2:.4f}  (trained on {len(pest_df)} synthetic rows)")

    with open("yield_pest_model_meta.json", "w") as f:
        json.dump(dict(yield_r2=round(yield_r2, 4), pest_r2=round(pest_r2, 4),
                        yield_rows=len(yield_df), pest_rows=len(pest_df)), f, indent=2)

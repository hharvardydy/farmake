"""
Synthetic soil/crop dataset generator.

Why synthetic: the sandbox this prototype is being built in has no outbound
internet access (confirmed: pypi.org, github raw, NASA POWER API all
timeout/blocked here) so we can't download the real Kaggle "Crop
Recommendation" dataset. This generator creates a dataset with the SAME
structure/columns as that dataset, using published agronomic reference
ranges (N/P/K in kg/ha, temp in C, humidity %, pH, rainfall mm/year) for
crops relevant to Thailand. Swap this file for the real Kaggle CSV
(https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset)
once you have internet access, with zero changes needed downstream --
train_model.py just needs a CSV with columns: N,P,K,temperature,humidity,ph,rainfall,label
"""
import numpy as np
import pandas as pd

np.random.seed(42)

# reference agronomic ranges per crop: (N, P, K in kg/ha, temp C, humidity %, pH, rainfall mm)
# ranges are approximate, drawn from common agronomic extension guidance for these crops
CROP_PROFILES = {
    "rice":       dict(N=(80, 120), P=(30, 60),  K=(30, 60),  temp=(22, 32), hum=(70, 90), ph=(5.5, 7.0), rain=(1000, 2000)),
    "cassava":    dict(N=(40, 80),  P=(20, 40),  K=(60, 100), temp=(25, 33), hum=(50, 75), ph=(5.5, 7.5), rain=(700, 1500)),
    "maize":      dict(N=(100, 150),P=(40, 70),  K=(40, 70),  temp=(20, 30), hum=(55, 75), ph=(5.8, 7.2), rain=(500, 1200)),
    "sugarcane":  dict(N=(120, 180),P=(40, 70),  K=(80, 140), temp=(24, 34), hum=(65, 85), ph=(5.5, 7.5), rain=(1000, 1800)),
    "durian":     dict(N=(60, 100), P=(30, 50),  K=(100, 160),temp=(24, 32), hum=(70, 90), ph=(5.5, 6.5), rain=(1500, 2500)),
    "mangosteen": dict(N=(50, 90),  P=(25, 45),  K=(80, 130), temp=(24, 30), hum=(70, 90), ph=(5.5, 6.5), rain=(1500, 2500)),
    "longan":     dict(N=(50, 90),  P=(25, 45),  K=(70, 120), temp=(20, 30), hum=(60, 80), ph=(5.5, 6.8), rain=(1000, 1800)),
}

rows = []
n_per_crop = 300
for crop, r in CROP_PROFILES.items():
    for _ in range(n_per_crop):
        rows.append(dict(
            N=np.random.uniform(*r["N"]),
            P=np.random.uniform(*r["P"]),
            K=np.random.uniform(*r["K"]),
            temperature=np.random.uniform(*r["temp"]),
            humidity=np.random.uniform(*r["hum"]),
            ph=np.random.uniform(*r["ph"]),
            rainfall=np.random.uniform(*r["rain"]) / 365 * 30,  # convert annual mm -> rough monthly mm for the demo
            label=crop,
            data_source="synthetic_reference_range (run fetch_real_crop_dataset.py to bring in real data where it exists)",
        ))

df = pd.DataFrame(rows).sample(frac=1, random_state=1).reset_index(drop=True)
df.to_csv("crop_recommendation.csv", index=False)
print(f"wrote {len(df)} rows, {df['label'].nunique()} crops")
print(df.groupby("label")[["N", "P", "K"]].mean().round(1))

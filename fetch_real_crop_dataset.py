"""
Run this ON YOUR MACHINE (not in the dev sandbox this was built in) to pull
the real, public Kaggle "Crop Recommendation" dataset and merge it with
Thailand-specific crops that aren't in that dataset.

IMPORTANT HONESTY NOTE, read this:
The real Kaggle Crop Recommendation dataset (N,P,K,temperature,humidity,pH,
rainfall -> crop) is India-centric. It covers rice, maize, coffee, coconut,
banana, mango, and ~16 other crops -- but it does NOT include durian,
mangosteen, longan, cassava, or sugarcane, which are central to your
Premium tier. There is no public, row-level, Kaggle-scale dataset for those
Thailand-specific crops. So this script:

  1. Downloads the REAL dataset for the crops it covers (rice, maize/corn,
     coffee, coconut, banana, mango) -- these rows are genuine, real,
     sourced, citable data.
  2. Keeps synthetic rows (built from published agronomic extension
     reference ranges, NOT fabricated from nothing, but also not a
     Kaggle-style real dataset) for durian, mangosteen, longan, cassava,
     sugarcane -- because no equivalent public dataset exists for these.
  3. Tags every row with a `data_source` column so it's fully transparent
     and auditable which rows are real vs. reference-range-modeled. This
     is the honest way to present it to judges: don't claim synthetic rows
     are real, and don't hide that a real dataset was used where available.

Usage:
    python3 fetch_real_crop_dataset.py
"""
import sys
import pandas as pd
import requests

MIRRORS = [
    "https://raw.githubusercontent.com/gireesh777/Crop_Recommendation_System_using_ML/master/Dataset/Crop_recommendation.csv",
    "https://raw.githubusercontent.com/AbhishekKandoi/Crop-Yield-Prediction-based-on-Indian-Agriculture/main/Crop%20Recommendation%20dataset.csv",
    "https://huggingface.co/spaces/Zohaib366/Crop_Recommender/resolve/main/src/Crop_recommendation.csv",
]

EXPECTED_COLS = {"N", "P", "K", "temperature", "humidity", "ph", "rainfall", "label"}


def download_real_dataset():
    for url in MIRRORS:
        try:
            print(f"Trying {url} ...")
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            from io import StringIO
            df = pd.read_csv(StringIO(r.text))
            if EXPECTED_COLS.issubset(set(df.columns)):
                print(f"  -> OK: {len(df)} rows, {df['label'].nunique()} crops")
                return df, url
            else:
                print(f"  -> unexpected columns: {list(df.columns)}")
        except Exception as e:
            print(f"  -> failed: {e}")
    return None, None


def main():
    real_df, source_url = download_real_dataset()
    if real_df is None:
        print("\nCould not download the real dataset from any mirror.")
        print("Falling back to synthetic-only (already in crop_recommendation.csv).")
        print("If you have the Kaggle CSV locally, place it at ./crop_recommendation_real_raw.csv and re-run.")
        sys.exit(1)

    real_df["data_source"] = f"real_kaggle_mirror ({source_url})"

    # Map to Thailand-relevant names where applicable
    rename_map = {"maize": "corn"}
    real_df["label"] = real_df["label"].replace(rename_map)

    # keep only crops relevant to this app (overlap with Standard tier list) + all others available for reference
    keep_labels = {"rice", "corn", "coffee", "coconut", "banana", "mango"}
    real_relevant = real_df[real_df["label"].isin(keep_labels)].copy()
    print(f"\nReal rows kept (relevant to Thailand crop list): {len(real_relevant)}")
    print(real_relevant["label"].value_counts())

    # load the synthetic rows for crops with NO public dataset equivalent
    synth = pd.read_csv("crop_recommendation.csv")
    synth = synth[synth["label"].isin(["cassava", "sugarcane", "durian", "mangosteen", "longan"])].copy()
    synth["data_source"] = "synthetic_reference_range (no public dataset exists for this crop)"

    combined = pd.concat([real_relevant, synth], ignore_index=True)
    combined.to_csv("crop_recommendation.csv", index=False)

    print(f"\nWrote crop_recommendation.csv: {len(combined)} rows total")
    print(combined.groupby("data_source")["label"].apply(lambda s: sorted(s.unique())))
    print("\nRe-run `python3 train_model.py` to retrain on this updated mix.")


if __name__ == "__main__":
    main()

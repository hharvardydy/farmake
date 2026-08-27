"""
Trains the fertilizer-recommendation model.

Approach: for a given crop, the "ideal" N/P/K/pH is the mean of that crop's
profile in the training data (this mirrors how the real Kaggle Crop
Recommendation dataset would be used: it maps soil+climate conditions to
the crop they're ideal for, so we invert that relationship crop-side to get
target soil levels). The recommendation = ideal - current sensor reading.

We also train a RandomForestClassifier on the same data so the app can
(optionally) confirm "is this soil currently well-suited to the crop
you're growing" -- a secondary signal shown in the dashboard.
"""
import json
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import joblib

df = pd.read_csv("crop_recommendation.csv")

if "data_source" in df.columns:
    print("Data provenance in this training run:")
    print(df.groupby("data_source")["label"].apply(lambda s: sorted(s.unique())).to_string())
    print()
else:
    print("WARNING: no data_source column found -- provenance unknown for this CSV.\n")

# 1. crop target profiles (mean ideal N/P/K/pH per crop)
targets = df.groupby("label")[["N", "P", "K", "ph"]].mean().round(1).to_dict(orient="index")
with open("crop_targets.json", "w") as f:
    json.dump(targets, f, indent=2)

# also save provenance so the app can show it in the dashboard
provenance = {}
if "data_source" in df.columns:
    for label, group in df.groupby("label"):
        provenance[label] = dict(
            n_rows=len(group),
            sources=sorted(group["data_source"].unique().tolist()),
        )
with open("data_provenance.json", "w") as f:
    json.dump(provenance, f, indent=2)

# 2. classifier: soil/climate reading -> best-fit crop (suitability check)
X = df[["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]]
y = df["label"]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=1, stratify=y)

clf = RandomForestClassifier(n_estimators=150, random_state=1)
clf.fit(X_train, y_train)
acc = accuracy_score(y_test, clf.predict(X_test))
print(f"classifier holdout accuracy: {acc:.3f}")

joblib.dump(clf, "crop_classifier.joblib")

# persist the REAL holdout accuracy (not a hardcoded/remembered number) so the
# app's evidence/validation page can show it honestly and it stays correct if
# this script is ever re-run on updated data.
with open("crop_classifier_meta.json", "w") as f:
    json.dump(dict(holdout_accuracy=round(float(acc), 4), n_train_rows=len(X_train),
                    n_test_rows=len(X_test), n_estimators=150), f, indent=2)

print("saved crop_targets.json, crop_classifier.joblib, crop_classifier_meta.json")
print(json.dumps(targets, indent=2))

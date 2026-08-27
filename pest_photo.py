"""
Photo-upload leaf stress analysis.

WHAT THIS IS: the farmer takes/uploads a photo of a leaf with their phone
camera (no physical pest camera or trap hardware is built -- per hackathon
rules, hardware stays a mockup, and a photo taken with a phone someone
already owns isn't "building a sensor"). This module runs REAL pixel
analysis on that REAL uploaded photo: it converts to HSV and measures what
fraction of leaf-colored pixels are yellow/brown/necrotic (a well-established
sign of nutrient stress, fungal disease, or pest damage) versus healthy
green -- an actual computer-vision computation on the actual image bytes.

WHAT THIS IS NOT: this is NOT a trained deep-learning pest/disease
classifier (no model was trained to recognize specific pests/diseases from
labeled photos -- there is no such labeled dataset available for this
prototype). It's a transparent, deterministic color-heuristic, the same
family of technique real agronomy field-scouting apps use as a first-pass
triage before a specialist look. It's labeled that way everywhere it's
shown, same honesty convention as the rest of this app.
"""
import io

import numpy as np
from PIL import Image


def analyze_leaf_photo(file_bytes):
    """
    Returns a real, computed-from-pixels stress score (0-100) plus the raw
    color breakdown, from an uploaded leaf/plant photo.
    """
    try:
        img = Image.open(io.BytesIO(file_bytes)).convert("RGB")
        img.thumbnail((512, 512))  # cap cost -- resolution beyond this doesn't change the color ratios
        arr = np.asarray(img).astype("float32") / 255.0

        r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
        maxc, minc = arr.max(axis=-1), arr.min(axis=-1)
        v = maxc
        s = np.where(maxc > 0, (maxc - minc) / np.where(maxc == 0, 1, maxc), 0)

        delta = maxc - minc
        hue = np.zeros_like(maxc)
        nonzero = delta > 1e-6
        rc = np.where(nonzero, (maxc - r) / np.where(delta == 0, 1, delta), 0)
        gc = np.where(nonzero, (maxc - g) / np.where(delta == 0, 1, delta), 0)
        bc = np.where(nonzero, (maxc - b) / np.where(delta == 0, 1, delta), 0)
        hue = np.select(
            [maxc == r, maxc == g, maxc == b],
            [(bc - gc) % 6, 2.0 + rc - bc, 4.0 + gc - rc],
            default=0.0,
        ) * 60.0
        hue = hue % 360

        # "plant matter" mask: reasonably saturated + not near-black/near-white
        # background/soil/sky pixels, so the ratio below is computed over leaf
        # material, not whatever's behind it in the photo.
        plant_mask = (s > 0.15) & (v > 0.12) & (v < 0.98)
        total_plant_px = int(plant_mask.sum())

        if total_plant_px < 200:
            return dict(
                ok=False,
                error="Couldn't find enough leaf-colored pixels in this photo -- try a closer, "
                      "well-lit shot filling most of the frame with the leaf.",
            )

        green_mask = plant_mask & (hue >= 70) & (hue <= 170)
        yellow_mask = plant_mask & (hue >= 35) & (hue < 70)
        brown_mask = plant_mask & (((hue >= 0) & (hue < 35)) | (hue > 340)) & (v < 0.75)

        green_pct = round(float(100 * green_mask.sum() / total_plant_px), 1)
        yellow_pct = round(float(100 * yellow_mask.sum() / total_plant_px), 1)
        brown_pct = round(float(100 * brown_mask.sum() / total_plant_px), 1)
        stress_pct = round(min(100.0, yellow_pct + brown_pct), 1)

        if stress_pct < 12:
            level, note = "low", "Mostly healthy green tissue -- no strong visual sign of stress in this photo."
        elif stress_pct < 30:
            level, note = "moderate", "Noticeable yellowing/browning -- consistent with early nutrient stress, mild fungal pressure, or leaf aging. Compare with the pest/disease risk forecast below and check the field in person."
        else:
            level, note = "high", "Significant yellow/brown leaf area -- consistent with nutrient deficiency, disease, or pest damage. Worth an in-person check soon."

        return dict(
            ok=True,
            source=(
                "HEURISTIC IMAGE ANALYSIS (HSV color-ratio discoloration detection on the uploaded photo's "
                "actual pixels) -- NOT a trained deep-learning pest/disease classifier; no such labeled "
                "training dataset exists for this prototype. No physical pest camera/trap built -- this runs "
                "on a phone-camera photo the farmer takes themselves."
            ),
            green_pct=green_pct,
            yellow_pct=yellow_pct,
            brown_pct=brown_pct,
            stress_score=stress_pct,
            level=level,
            note=note,
            plant_pixels_analyzed=total_plant_px,
        )
    except Exception as e:
        return dict(ok=False, error=f"Couldn't read that image ({e}). Try a JPG or PNG photo.")

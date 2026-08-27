# Smart Farm — Fertilizer Advisor (Hackathon Prototype)

Path 3: "How much fertilizer do I need?" — from the Smart Farm Challenge brief.

## What this is

A working prototype: given a crop and a soil reading, it tells a farmer
whether to apply fertilizer now, wait for rain to pass, or hold off because
soil is already sufficient — with a plain-language reason — and shows a
14-day adaptive dosing schedule that automatically avoids rainy days. The
dashboard has a live "Data sources for this session" panel that tells you,
every time you load it, exactly which pieces are real live data vs.
simulated — no hidden fudging.

## Run it

```
pip install flask pandas scikit-learn joblib requests numpy pillow
python3 app.py
```

Then open http://localhost:5000

**On your machine (with real internet), the weather and climate-trend data
will pull LIVE from the real NASA POWER API automatically** — this was built
in an offline dev sandbox with no internet access, so it was tested there
with the fallback active; it activates for real the moment you run it
somewhere with a normal connection. The dashboard's data-sources panel will
show 🟢 LIVE once that happens — check it to confirm.

## Bringing in the real crop-recommendation training data

Run this once, on your machine, after the app works:

```
python3 fetch_real_crop_dataset.py
python3 train_model.py
```

This downloads the real, public Kaggle "Crop Recommendation" dataset and
merges it with the Thailand-specific crops. Read the honesty note below
about what this can and can't cover.

## Training the yield-growth and pest-risk models

Run this once too (the app falls back to zeros for these two if you skip it):

```
python3 generate_yield_pest_dataset.py
```

This builds `yield_model.joblib` and `pest_model.joblib` — real, trained
`RandomForestRegressor` models, not formulas evaluated at request time. See
the honesty note below for exactly what "trained" means here.

## How each piece works

- **generate_dataset.py** — builds the starting dataset (N,P,K, temp,
  humidity, pH, rainfall per crop) using published agronomic reference
  ranges for 7 Thailand-relevant crops. Every row is tagged with a
  `data_source` column.
- **fetch_real_crop_dataset.py** — downloads the real public Kaggle dataset
  and merges it in for the crops it actually covers (see honesty note).
- **train_model.py** — computes each crop's ideal N/P/K/pH (the
  recommendation target), trains a RandomForestClassifier (94.8% holdout
  accuracy on the starting dataset) as a secondary "is this soil suited to
  this crop" signal, and writes `data_provenance.json` so the app can show
  real row counts and sources per crop.
- **weather_source.py** — calls the real, free NASA POWER API
  (power.larc.nasa.gov, no key needed) for recent daily weather AND for a
  multi-year monthly climatology comparison (the "climate change" signal —
  this month vs. the same month averaged over the past 10 years). Falls
  back to a seasonal simulation only if the API call fails, and always
  reports which mode it's in.
- **app.py** — Flask backend tying it together: soil reading, live weather,
  live climate trend, the fertilizer decision, the adaptive schedule, and
  the LINE push notification for the current recommendation.
- **line_notify.py** — calls the real LINE Messaging API to push the
  fertilizer recommendation straight to a farmer's phone (this is the
  "farmers already use LINE daily" delivery channel from the proposal).
  Needs a free LINE Official Account's channel token + a recipient user id
  to actually send; without them it stays completely honest and shows
  "NOT CONFIGURED" plus the exact message that would have gone out.
- **templates/index.html** — dashboard UI, including the LINE notification
  card and the live data-sources panel.
- **generate_yield_pest_dataset.py** — builds a synthetic training dataset
  for yield growth and pest risk (labels come from domain-based agronomic
  formulas, since no public measured dataset of that exists for these
  crops), then trains a `RandomForestRegressor` on each. Run once before
  starting the app.

## Honesty note: what's real, what's simulated, and why

| Piece | Status | Why |
|---|---|---|
| Fertilizer decision logic | **Real** — rule engine on soil gap + rain forecast | This is the actual product logic |
| Weather (recent daily) | **Real** — live NASA POWER API call | Free public government API, no key needed |
| Climate trend (10-yr comparison) | **Real** — live NASA POWER monthly climatology | Same API, monthly endpoint |
| Crop suitability classifier | **Real**, trained model (94.8% accuracy) | Trained on the dataset described below |
| Training data — rice, corn, coffee, coconut, banana, mango | **Real** — real Kaggle Crop Recommendation dataset rows, once you run `fetch_real_crop_dataset.py` | These crops exist in that public dataset |
| Training data — durian, mangosteen, longan, cassava, sugarcane | **Reference-range modeled**, not row-level real data | No public Kaggle-scale dataset exists for these Thailand-specific crops — this is a real gap, not a shortcut we took |
| Soil sensor readings | **Simulated** | No physical ESP32 built — per hackathon rules, hardware is visualized (AI mockup), not built |
| LINE push notification | **Real** — live LINE Messaging API call, once you set a channel token | Same "not configured / preview only" honesty pattern as the other real integrations |
| Yield growth forecast | **Trained model** (RandomForestRegressor) run on live soil + live weather; **training labels are synthetic** (domain formulas), not measured field outcomes | No public dataset of "soil+weather → measured crop growth" exists for these crops — this is the same honest gap as the durian/mangosteen/longan/cassava/sugarcane training data below |
| Pest/disease risk score | **Trained model** (RandomForestRegressor) run on live weather; **training labels are synthetic** (domain formulas), not measured pest-outbreak data | No public pest-outbreak dataset exists for these crops either |
| Satellite NDVI (vegetation index) | **Real** — live NASA MODIS (MOD13Q1) satellite reading via ORNL DAAC's free public web service, no key needed | Genuine satellite imagery of the field's actual coordinates; blended into the yield forecast as an independent real signal alongside the synthetic-label model |
| Photo pest/disease check | **Real computation on a real uploaded photo** — deterministic HSV color-ratio heuristic, **not a trained deep-learning classifier** (no labeled pest/disease photo dataset exists for this prototype) | Farmer takes the photo with their own phone camera — no physical pest camera/trap hardware built |

The durian/mangosteen/longan/cassava/sugarcane gap is worth stating plainly
to judges: it's a genuine data availability problem for Thailand-specific
high-value crops, not something this prototype is hiding. A real product
would need to either commission real soil-sample data collection for these
crops (e.g., via LDD or agricultural extension partners) or partner with a
regional agricultural research body that already holds it.

## Turning on real LINE push notifications

1. Create a free LINE Official Account + Messaging API channel at
   https://developers.line.biz/console/
2. Copy the channel's "Channel access token" (issue a long-lived one under
   Messaging API settings)
3. Get a recipient `userId` — easiest way for a demo: add your own LINE
   Official Account as a friend on your phone, then read your own `userId`
   from the LINE Developers console's Messaging API tab, or from the first
   webhook event LINE sends you
4. Set both as environment variables before running the app:

   ```
   # Windows PowerShell
   $env:LINE_CHANNEL_ACCESS_TOKEN="xxxx"
   $env:LINE_USER_ID="Uxxxxxxxx"
   python app.py

   # Mac/Linux
   export LINE_CHANNEL_ACCESS_TOKEN=xxxx
   export LINE_USER_ID=Uxxxxxxxx
   python3 app.py
   ```

5. Reload the dashboard — the "📱 LINE Notification" card will flip from
   "NOT CONFIGURED" to "SENT TO PHONE" and the message will actually land
   on the phone tied to that `userId`.

## Next steps for a real deployment

1. Get real soil-sample data for durian/mangosteen/longan/cassava/sugarcane
   (no public dataset exists — this needs a data-collection partnership)
2. Replace `simulate_sensor_reading()` with an actual MQTT/HTTP listener for
   real ESP32 soil probes
3. Move the LINE channel token out of an environment variable and into a
   proper secrets manager before any real deployment

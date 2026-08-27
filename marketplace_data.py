"""
Marketplace data for the Order (buy tools/fertilizer) and Services (hire
labor) pages -- the "additional revenue stream" features from the business
proposal (marketplace commission + labor-booking commission).

Honesty note: prices, stock, providers, and ratings below are an
ILLUSTRATIVE demo catalog for the prototype -- not a live inventory feed or
a real vetted partner directory. Real product prices are set to realistic
Thailand market ranges (2025-2026-era retail agri-input pricing) so the
numbers aren't arbitrary, but nothing here is pulled from a live supplier
API. A real deployment would replace this with actual distributor/partner
integrations (see README).
"""

PRODUCTS = [
    dict(id="urea-46-25kg", name="Urea 46-0-0", brand="Generic / any certified supplier",
         category="fertilizer", nutrient="N", unit="25kg bag", price_thb=520,
         icon="wheat", desc="High-nitrogen fertilizer — corrects N deficiency fast."),
    dict(id="npk-151515-50kg", name="NPK 15-15-15 Compound", brand="Generic / any certified supplier",
         category="fertilizer", nutrient="NPK", unit="50kg bag", price_thb=980,
         icon="scale", desc="Balanced all-purpose fertilizer for general maintenance."),
    dict(id="npk-1620-50kg", name="NPK 16-20-0", brand="Generic / any certified supplier",
         category="fertilizer", nutrient="NP", unit="50kg bag", price_thb=860,
         icon="sprout", desc="N+P blend, good for early growth stage."),
    dict(id="mop-0060-50kg", name="Potassium Chloride (MOP) 0-0-60", brand="Generic / any certified supplier",
         category="fertilizer", nutrient="K", unit="50kg bag", price_thb=1180,
         icon="berry", desc="Corrects potassium deficiency — improves fruit/grain fill."),
    dict(id="compost-organic-25kg", name="Organic Compost", brand="Local co-op supplier",
         category="fertilizer", nutrient="organic", unit="25kg bag", price_thb=180,
         icon="refresh", desc="Slow-release organic matter — improves soil structure over time."),
    dict(id="dolomite-lime-50kg", name="Dolomite Lime", brand="Generic / any certified supplier",
         category="fertilizer", nutrient="pH+", unit="50kg bag", price_thb=210,
         icon="flask", desc="Raises soil pH — use when the dashboard flags low pH."),
    dict(id="sulfur-granular-25kg", name="Granular Sulfur", brand="Generic / any certified supplier",
         category="fertilizer", nutrient="pH-", unit="25kg bag", price_thb=340,
         icon="flask", desc="Lowers soil pH — use when the dashboard flags high pH."),
    dict(id="sprayer-knapsack-16l", name="Knapsack Sprayer (16L)", brand="Generic agri-tool brand",
         category="tool", nutrient=None, unit="1 unit", price_thb=780,
         icon="backpack", desc="Manual backpack sprayer for foliar feed or pesticide application."),
    dict(id="soil-test-kit", name="Soil NPK + pH Test Kit", brand="Generic agri-tool brand",
         category="tool", nutrient=None, unit="1 kit (20 tests)", price_thb=690,
         icon="clipboardCheck", desc="Chemical test-strip kit — a backup/cross-check for the sensor reading."),
    dict(id="spreader-handcrank", name="Hand-Crank Fertilizer Spreader", brand="Generic agri-tool brand",
         category="tool", nutrient=None, unit="1 unit", price_thb=450,
         icon="broadcast", desc="Even broadcast spreading for granular fertilizer."),
    dict(id="pruning-shears", name="Pruning Shears", brand="Generic agri-tool brand",
         category="tool", nutrient=None, unit="1 pair", price_thb=260,
         icon="scissors", desc="For durian/mangosteen/longan branch and fruit-thinning maintenance."),
    dict(id="moisture-meter", name="Soil Moisture Meter", brand="Generic agri-tool brand",
         category="tool", nutrient=None, unit="1 unit", price_thb=390,
         icon="droplet", desc="Quick probe reading to cross-check the irrigation schedule."),
]

# nutrient -> which product ids help close that gap, used to power
# "Recommended for your <crop>'s current gap" on the Order page
NUTRIENT_TO_PRODUCTS = {
    "N": ["urea-46-25kg", "npk-151515-50kg", "npk-1620-50kg"],
    "P": ["npk-151515-50kg", "npk-1620-50kg"],
    "K": ["mop-0060-50kg", "npk-151515-50kg"],
    "ph_low": ["dolomite-lime-50kg"],
    "ph_high": ["sulfur-granular-25kg"],
}

SERVICE_TYPES = [
    dict(key="fertilizing", label="Fertilizer Application", icon="leaf",
         desc="A crew applies the recommended dose on schedule — useful if you can't be on-site every dry-window day."),
    dict(key="harvesting", label="Harvest Labor Crew", icon="wheat",
         desc="Hired labor for harvest day — sized to your field, paid per day or per rai."),
    dict(key="spraying", label="Pest / Disease Spraying", icon="spray",
         desc="Licensed applicator for pesticide/fungicide spraying, timed to the risk forecast."),
    dict(key="maintenance", label="General Field Maintenance", icon="users",
         desc="Weeding, irrigation upkeep, and general field care between visits."),
    dict(key="soil_testing", label="Lab Soil Testing", icon="flask",
         desc="Send-away lab soil sample — a periodic real-world check against the sensor reading."),
    dict(key="planting", label="Initial Planting Crew", icon="tree",
         desc="One-time setup: plants the legally-required trees for an urban compliance plot."),
    dict(key="irrigation", label="Irrigation System Install", icon="droplet",
         desc="One-time setup: a working water system — one of the specific things LAO inspectors check for."),
]

# Illustrative provider directory -- fictional sample listings for the demo,
# NOT a real vetted partner network. A real deployment would need actual
# background-checked labor partners per province (see README).
PROVIDERS = {
    "fertilizing": [
        dict(name="Isaan Agri Services Co-op", province="Nakhon Ratchasima / Korat", rating=4.6, jobs=214, price_label="450 THB / rai", eta="Next available: 2 days"),
        dict(name="Central Plains Field Crew", province="Bangkok (Central Plains)", rating=4.3, jobs=98, price_label="500 THB / rai", eta="Next available: tomorrow"),
        dict(name="North Valley Farm Hands", province="Chiang Mai (North)", rating=4.8, jobs=331, price_label="480 THB / rai", eta="Next available: 3 days"),
    ],
    "harvesting": [
        dict(name="Eastern Orchard Harvest Crew", province="Chanthaburi (East)", rating=4.7, jobs=180, price_label="800 THB / worker / day", eta="Next available: 4 days"),
        dict(name="Isaan Rice Harvest Cooperative", province="Ubon Ratchathani (Isaan)", rating=4.5, jobs=402, price_label="700 THB / worker / day", eta="Next available: 2 days"),
        dict(name="Southern Fruit Pickers Guild", province="Nakhon Si Thammarat (South)", rating=4.4, jobs=126, price_label="750 THB / worker / day", eta="Next available: 5 days"),
    ],
    "spraying": [
        dict(name="SafeSpray Licensed Applicators", province="Rayong (East)", rating=4.9, jobs=267, price_label="600 THB / rai", eta="Next available: 2 days"),
        dict(name="Khon Kaen Crop Protection", province="Khon Kaen (Isaan / Northeast)", rating=4.2, jobs=88, price_label="550 THB / rai", eta="Next available: tomorrow"),
    ],
    "maintenance": [
        dict(name="Field Care Daily Crew", province="Bangkok (Central Plains)", rating=4.1, jobs=145, price_label="600 THB / day", eta="Next available: 1 day"),
        dict(name="Lamphun Longan Grove Keepers", province="Lamphun (North — longan belt)", rating=4.6, jobs=173, price_label="650 THB / day", eta="Next available: 3 days"),
    ],
    "soil_testing": [
        dict(name="AgriLab Thailand", province="Bangkok (Central Plains)", rating=4.8, jobs=512, price_label="350 THB / sample", eta="Results in 5 business days"),
        dict(name="Northern Soil & Crop Lab", province="Chiang Mai (North)", rating=4.5, jobs=201, price_label="380 THB / sample", eta="Results in 4 business days"),
    ],
    "planting": [
        dict(name="Bangkok Urban Greening Crew", province="Bangkok (Central Plains)", rating=4.5, jobs=76, price_label="180 THB / tree", eta="Next available: 5 days"),
        dict(name="Central Plains Planting Co-op", province="Bangkok (Central Plains)", rating=4.3, jobs=112, price_label="160 THB / tree", eta="Next available: 1 week"),
    ],
    "irrigation": [
        dict(name="DripRight Irrigation Installers", province="Bangkok (Central Plains)", rating=4.7, jobs=134, price_label="2500 THB / rai", eta="Next available: 4 days"),
        dict(name="UrbanFlow Water Systems", province="Bangkok (Central Plains)", rating=4.4, jobs=61, price_label="2200 THB / rai", eta="Next available: 1 week"),
    ],
}

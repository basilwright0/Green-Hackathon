"""
Fetch REAL nutrition (kcal / protein / fibre per 100g) from USDA FoodData Central
for each Poore & Nemecek impact class, and cache to data/raw/usda/nutrition.json.

Uses the public FDC API with DEMO_KEY (no personal key needed). DEMO_KEY is rate-limited
(~30/hour), so swap-critical classes (protein/dairy/grain) are queried FIRST; if the cap is
hit, the tail keeps whatever is cached and the build falls back to illustrative values.

Run:  .venv\\Scripts\\python.exe build\\05_fetch_usda_nutrition.py
Re-run later to fill any classes that got rate-limited (results are cached).
"""
import json, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "usda"
OUT.mkdir(parents=True, exist_ok=True)
CACHE = OUT / "nutrition.json"
KEY = "DEMO_KEY"

# impact class -> FDC search query (ordered: swap-critical first)
QUERIES = [
    ("Beef (beef herd)", "beef, ground, raw"),
    ("Beef (dairy herd)", "beef, ground, raw"),
    ("Lamb & Mutton", "lamb, ground, raw"),
    ("Pig Meat", "pork, ground, raw"),
    ("Poultry Meat", "chicken, broiler, breast, meat only, raw"),
    ("Fish (farmed)", "salmon, atlantic, farmed, raw"),
    ("Prawns (farmed)", "shrimp, raw"),
    ("Eggs", "egg, whole, raw, fresh"),
    ("Tofu", "tofu, raw, firm"),
    ("Other Pulses", "lentils, mature seeds, cooked, boiled"),
    ("Peas", "peas, green, raw"),
    ("Groundnuts", "peanuts, all types, raw"),
    ("Milk", "milk, whole, 3.25% milkfat"),
    ("Soy milk", "soymilk, original, unfortified"),
    ("Cheese", "cheese, cheddar"),
    ("Rice", "rice, white, long-grain, cooked"),
    ("Wheat & Rye", "wheat flour, whole-grain"),
    ("Maize", "corn, sweet, yellow, raw"),
    ("Oatmeal", "oats"),
    ("Barley", "barley, pearled, cooked"),
    # produce / misc (lower priority)
    ("Potatoes", "potatoes, flesh and skin, raw"),
    ("Cassava", "cassava, raw"),
    ("Tomatoes", "tomatoes, red, ripe, raw"),
    ("Onions & Leeks", "onions, raw"),
    ("Root Vegetables", "carrots, raw"),
    ("Brassicas", "broccoli, raw"),
    ("Other Vegetables", "peppers, sweet, green, raw"),
    ("Bananas", "bananas, raw"),
    ("Apples", "apples, raw, with skin"),
    ("Citrus Fruit", "oranges, raw"),
    ("Berries & Grapes", "strawberries, raw"),
    ("Other Fruit", "mangos, raw"),
    ("Cane Sugar", "sugars, granulated"),
    ("Beet Sugar", "sugars, granulated"),
    ("Nuts", "almonds, raw"),
    ("Wine", "wine, table, red"),
    ("Dark Chocolate", "chocolate, dark, 70-85% cacao"),
    ("Coffee", "coffee, brewed"),
]

WANT = {"Energy": "kcal", "Protein": "protein_g", "Fiber, total dietary": "fiber_g"}

cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def fetch(query):
    r = requests.get("https://api.nal.usda.gov/fdc/v1/foods/search",
                     params={"query": query, "pageSize": 1, "api_key": KEY,
                             "dataType": ["Foundation", "SR Legacy"]}, timeout=30)
    if r.status_code == 429:
        return "RATELIMIT"
    if r.status_code != 200:
        return None
    foods = r.json().get("foods", [])
    if not foods:
        return None
    out = {"fdc_desc": foods[0].get("description")}
    for n in foods[0].get("foodNutrients", []):
        nm = n.get("nutrientName")
        if nm in WANT:
            if nm == "Energy" and n.get("unitName", "").upper() != "KCAL":
                continue
            out[WANT[nm]] = round(n.get("value", 0), 1)
    return out if "kcal" in out else None


stopped = False
for ic, q in QUERIES:
    if ic in cache:
        continue
    if stopped:
        break
    res = fetch(q)
    if res == "RATELIMIT":
        print("  rate-limited — stopping; re-run later to fill the rest.")
        stopped = True
        break
    if res:
        cache[ic] = res
        print(f"  OK   {ic:22} {res.get('fdc_desc','')[:40]:42} {res.get('kcal')}kcal {res.get('protein_g')}g protein")
    else:
        print(f"  MISS {ic:22} ({q})")
    time.sleep(0.6)

CACHE.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\ncached {len(cache)}/{len(QUERIES)} impact classes -> {CACHE.relative_to(ROOT)}")

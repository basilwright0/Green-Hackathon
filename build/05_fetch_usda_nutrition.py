"""
Build REAL nutrition (kcal / protein / fibre per 100g) per Poore & Nemecek impact class
from the USDA National Nutrient Database (SR), hosted on Kaggle. No rate limits, full coverage.

Output: data/raw/usda/nutrition.json  { impact_class: {kcal, protein_g, fiber_g, source_desc} }

Run:  .venv\\Scripts\\python.exe build\\05_fetch_usda_nutrition.py
"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SR = ROOT / "data" / "raw" / "usda" / "sr"
OUT = ROOT / "data" / "raw" / "usda" / "nutrition.json"
KAGGLE_REF = "haithemhermessi/usda-national-nutrient-database"

# impact class -> (must-have terms, nice-to-have terms, avoid terms)
RULES = {
    "Beef (beef herd)":  (["beef", "ground", "raw"], [], ["grass-fed", "patty"]),
    "Beef (dairy herd)": (["beef", "ground", "raw"], [], ["grass-fed", "patty"]),
    "Lamb & Mutton":     (["lamb", "ground", "raw"], [], []),
    "Pig Meat":          (["pork", "ground"], ["raw"], ["cooked", "breakfast"]),
    "Poultry Meat":      (["chicken", "breast"], ["raw", "meat only"], ["cooked", "fried", "skin"]),
    "Fish (farmed)":     (["salmon"], ["atlantic", "raw", "farmed"], ["smoked", "canned", "cooked"]),
    "Prawns (farmed)":   (["shrimp"], ["raw"], ["canned", "cooked", "breaded", "imitation"]),
    "Eggs":              (["egg", "whole", "raw"], ["fresh"], ["dried", "cooked"]),
    "Tofu":              (["tofu"], ["raw", "firm"], ["fried", "salted", "okara"]),
    "Other Pulses":      (["lentils", "cooked"], ["boiled"], ["sprouted"]),
    "Peas":              (["peas", "green", "raw"], [], ["soup", "canned", "split", "frozen"]),
    "Groundnuts":        (["peanuts", "raw"], ["all types"], ["roasted", "butter", "oil", "boiled"]),
    "Milk":              (["milk", "whole"], ["3.25%"], ["dry", "chocolate", "goat", "canned", "sheep", "buttermilk", "evaporated"]),
    "Soy milk":          (["soymilk"], ["original"], ["chocolate"]),
    "Cheese":            (["cheese", "cheddar"], [], ["low", "spread", "sauce"]),
    "Rice":              (["rice", "white", "cooked"], ["long-grain"], ["wild", "instant", "fried"]),
    "Wheat & Rye":       (["wheat", "flour"], ["whole-grain", "whole grain"], ["white", "tortilla"]),
    "Maize":             (["corn", "sweet", "raw"], ["yellow"], ["canned", "oil", "flour", "meal", "chips"]),
    "Oatmeal":           (["oats"], [], ["cereal", "cookie", "bread", "instant"]),
    "Barley":            (["barley", "pearled"], ["cooked", "raw"], ["malt", "flour"]),
    "Potatoes":          (["potatoes", "raw"], ["flesh and skin"], ["sweet", "chips", "canned", "mashed"]),
    "Cassava":           (["cassava", "raw"], [], []),
    "Tomatoes":          (["tomatoes", "red", "raw"], ["ripe"], ["sun-dried", "canned", "sauce", "juice", "paste", "dried"]),
    "Onions & Leeks":    (["onions", "raw"], [], ["spring", "welsh", "dehydrated", "powder", "rings", "frozen", "young", "canned"]),
    "Root Vegetables":   (["carrots", "raw"], [], ["canned", "frozen", "juice", "baby"]),
    "Brassicas":         (["broccoli", "raw"], [], ["frozen", "chinese", "leaves", "raab"]),
    "Other Vegetables":  (["peppers", "sweet", "green", "raw"], [], ["frozen", "canned", "freeze-dried"]),
    "Bananas":           (["bananas", "raw"], [], ["dehydrated", "chips"]),
    "Apples":            (["apples", "raw"], ["with skin"], ["juice", "sauce", "dried", "canned", "frozen"]),
    "Citrus Fruit":      (["oranges", "raw"], [], ["juice", "mandarin", "peel", "candied"]),
    "Berries & Grapes":  (["strawberries", "raw"], [], ["frozen", "canned"]),
    "Other Fruit":       (["mangos", "raw"], [], ["dried", "pickled"]),
    "Cane Sugar":        (["sugars", "granulated"], [], ["brown", "powder", "invert"]),
    "Beet Sugar":        (["sugars", "granulated"], [], ["brown", "powder", "invert"]),
    "Nuts":              (["almonds"], ["raw"], ["roasted", "oil", "blanched", "butter", "milk", "honey"]),
    "Wine":              (["wine", "table", "red"], [], ["cooking", "dessert"]),
    "Dark Chocolate":    (["chocolate", "dark"], [], ["milk", "syrup", "pudding", "drink"]),
    "Coffee":            (["coffee", "brewed"], [], ["instant", "espresso", "substitute", "cream"]),
}


def ensure_data():
    if not (SR / "train.csv").exists():
        SR.mkdir(parents=True, exist_ok=True)
        from kaggle.api.kaggle_api_extended import KaggleApi
        api = KaggleApi(); api.authenticate()
        api.dataset_download_files(KAGGLE_REF, path=str(SR), unzip=True)


def load_foods():
    foods = []
    for fn in ("train.csv", "test.csv"):
        p = SR / fn
        if not p.exists():
            continue
        with open(p, encoding="utf-8", errors="replace") as fh:
            for r in csv.DictReader(fh):
                try:
                    foods.append({
                        "desc": r["Descrip"], "low": r["Descrip"].lower(),
                        "kcal": float(r["Energy_kcal"]) if r["Energy_kcal"] else None,
                        "protein_g": float(r["Protein_g"]) if r["Protein_g"] else None,
                        "fiber_g": float(r["Fiber_g"]) if r["Fiber_g"] else None,
                    })
                except (KeyError, ValueError):
                    pass
    return foods


def best_match(foods, must, nice, avoid):
    best, best_score = None, -1
    for f in foods:
        low = f["low"]
        if not all(t in low for t in must):
            continue
        if any(t in low for t in avoid):
            continue
        if f["kcal"] is None:
            continue
        score = sum(t in low for t in nice) * 10 - len(low) / 100.0  # prefer matches, then generic/short
        if score > best_score:
            best, best_score = f, score
    return best


def main():
    ensure_data()
    foods = load_foods()
    print(f"loaded {len(foods)} USDA SR foods")
    out = {}
    for ic, (must, nice, avoid) in RULES.items():
        m = best_match(foods, must, nice, avoid)
        if m:
            out[ic] = {"kcal": round(m["kcal"], 1), "protein_g": round(m["protein_g"] or 0, 1),
                       "fiber_g": round(m["fiber_g"] or 0, 1), "source_desc": m["desc"]}
            print(f"  OK   {ic:20} {m['desc'][:46]:48} {out[ic]['kcal']}kcal {out[ic]['protein_g']}g")
        else:
            print(f"  MISS {ic:20} ({' '.join(must)})")
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwrote {len(out)}/{len(RULES)} classes -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

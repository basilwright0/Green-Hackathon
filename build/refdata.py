"""
Curated reference data for the dataset build — the credibility-critical mappings.

Everything here is hand-authored domain knowledge that joins the open datasets:
  - how to canonicalise messy ingredient names
  - how to map an ingredient -> a Poore & Nemecek impact class
  - which classes are sensibly inter-swappable (so we never suggest tomato->carrot)
  - illustrative cost/nutrition (flagged; swap in USDA later)

Impact NUMBERS themselves come from OWID/Poore & Nemecek at build time, not here.
"""

# --- 1. canonicalisation -----------------------------------------------------

# qualifier tokens stripped from ingredient names (kept order-independent)
QUALIFIERS = {
    "fresh", "dried", "ground", "whole", "large", "small", "medium", "extra",
    "virgin", "unsalted", "salted", "kosher", "sea", "table", "low", "fat",
    "lowfat", "nonfat", "reduced", "free", "light", "lite", "raw", "cooked",
    "frozen", "canned", "jarred", "boneless", "skinless", "lean", "all",
    "purpose", "purpose,", "plain", "ripe", "organic", "fine", "finely",
    "coarse", "crushed", "minced", "chopped", "sliced", "shredded", "grated",
    "diced", "peeled", "seedless", "pitted", "halves", "package", "pure",
    "natural", "prepared", "instant", "quick", "old", "fashioned", "warm",
    "cold", "hot", "boiling", "soft", "hard", "firm", "smooth", "creamy",
    "thick", "thin", "good", "quality", "best", "fresh-ground",
}

# explicit name -> canonical-display rewrites (applied after qualifier strip)
SYNONYMS = {
    # alliums
    "scallion": "green onion", "scallions": "green onion",
    "spring onion": "green onion", "green onions": "green onion",
    "purple onion": "onion", "red onion": "onion", "yellow onion": "onion",
    "white onion": "onion", "sweet onion": "onion", "onions": "onion",
    # peppers
    "red bell pepper": "bell pepper", "green bell pepper": "bell pepper",
    "yellow bell pepper": "bell pepper", "bell peppers": "bell pepper",
    # staples
    "all-purpose flour": "flour", "all purpose flour": "flour",
    "plain flour": "flour", "purpose flour": "flour",
    "olive oil": "olive oil", "extra-virgin olive oil": "olive oil",
    "vegetable oil": "vegetable oil",
    "kosher salt": "salt", "sea salt": "salt", "table salt": "salt",
    "black pepper": "pepper", "ground black pepper": "pepper",
    "garbanzo": "chickpea", "garbanzo beans": "chickpea", "chickpeas": "chickpea",
    "cilantro leaves": "cilantro", "fresh cilantro": "cilantro",
    "coriander leaves": "cilantro",
    # proteins (cuts -> head noun)
    "ground beef": "beef", "lean ground beef": "beef", "beef chuck": "beef",
    "beef sirloin": "beef", "beef brisket": "beef", "stew beef": "beef",
    "steak": "beef", "sirloin": "beef", "minced beef": "beef",
    "chicken breast": "chicken", "chicken breasts": "chicken",
    "chicken thigh": "chicken", "chicken thighs": "chicken",
    "boneless chicken": "chicken", "chicken meat": "chicken",
    "rotisserie chicken": "chicken", "whole chicken": "chicken",
    "pork chop": "pork", "pork chops": "pork", "pork loin": "pork",
    "pork shoulder": "pork", "ground pork": "pork", "pork tenderloin": "pork",
    "ground turkey": "turkey",
    # plant milks
    "soymilk": "soy milk", "soya milk": "soy milk",
    "whole milk": "milk", "skim milk": "milk", "2% milk": "milk",
    "low-fat milk": "milk", "milk": "milk",
    # --- non-Western staples (broaden Universality) ---
    "basmati rice": "rice", "jasmine rice": "rice", "brown rice": "rice",
    "white rice": "rice", "long grain rice": "rice", "long-grain rice": "rice",
    "sushi rice": "rice", "arborio rice": "rice",
    "dal": "lentil", "dhal": "lentil", "daal": "lentil", "toor dal": "lentil",
    "masoor dal": "lentil", "red lentil": "lentil", "lentils": "lentil",
    "chana": "chickpea", "kabuli chana": "chickpea",
    "moong": "mung bean", "moong dal": "mung bean",
    "soya bean": "soybean", "soya beans": "soybean", "soybeans": "soybean",
    "pak choi": "bok choy", "napa cabbage": "napa cabbage",
    "spring greens": "collard greens",
}

# simple plural -> singular helpers (applied if singular looks safe)
PLURAL_KEEP = {"molasses", "couscous", "hummus", "asparagus", "watercress"}


# --- 2. ingredient -> Poore & Nemecek impact class ---------------------------
# Ordered (specific first). Each rule: (keyword tokens, OWID entity).
# Matching: a rule fires if ANY of its tokens appears as a whole word in name.
IMPACT_RULES = [
    # --- animal protein ---
    (["beef", "veal"], "Beef (beef herd)"),
    (["lamb", "mutton"], "Lamb & Mutton"),
    (["pork", "bacon", "ham", "prosciutto", "sausage", "chorizo", "pancetta", "salami"], "Pig Meat"),
    (["chicken", "turkey", "poultry", "duck"], "Poultry Meat"),
    (["shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "scallop", "squid", "calamari"], "Prawns (farmed)"),
    (["salmon", "tuna", "cod", "fish", "tilapia", "halibut", "trout", "anchovy", "sardine", "mackerel", "catfish", "snapper", "haddock"], "Fish (farmed)"),
    (["egg"], "Eggs"),
    # --- plant protein ---
    (["tofu", "tempeh"], "Tofu"),
    (["lentil", "chickpea", "edamame", "soybean", "mung bean", "dal"], "Other Pulses"),
    (["bean"], "Other Pulses"),  # black/kidney/pinto/etc (after green-bean caveat below)
    (["pea"], "Peas"),
    (["peanut", "groundnut"], "Groundnuts"),
    (["soy milk"], "Soy milk"),
    # --- dairy ---
    (["cheese", "parmesan", "cheddar", "mozzarella", "feta", "ricotta", "gouda", "brie", "paneer"], "Cheese"),
    (["yogurt", "yoghurt"], "Milk"),
    (["milk"], "Milk"),
    # --- grains / starches ---
    (["rice"], "Rice"),
    (["oat", "oatmeal"], "Oatmeal"),
    (["barley"], "Barley"),
    (["corn", "maize", "cornmeal", "polenta", "tortilla"], "Maize"),
    (["wheat", "flour", "bread", "pasta", "noodle", "couscous", "bulgur", "semolina", "spaghetti", "macaroni", "naan", "roti", "chapati", "pita"], "Wheat & Rye"),
    (["potato"], "Potatoes"),
    (["cassava", "yuca", "tapioca", "taro", "yam"], "Cassava"),
    # --- sweeteners ---
    (["sugar"], "Cane Sugar"),
    # --- fruit ---
    (["banana", "plantain"], "Bananas"),
    (["apple"], "Apples"),
    (["orange", "lemon", "lime", "citrus", "grapefruit"], "Citrus Fruit"),
    (["berry", "strawberry", "blueberry", "raspberry", "blackberry", "cranberry", "grape"], "Berries & Grapes"),
    (["mango", "pineapple", "peach", "pear", "melon", "cherry", "apricot", "fig", "kiwi", "papaya", "fruit"], "Other Fruit"),
    # --- vegetables ---
    (["tomato"], "Tomatoes"),
    (["onion", "leek", "shallot"], "Onions & Leeks"),
    (["carrot", "beet", "turnip", "radish", "parsnip", "daikon"], "Root Vegetables"),
    (["broccoli", "cauliflower", "cabbage", "kale", "brussels", "bok choy", "collard"], "Brassicas"),
    (["pepper", "zucchini", "eggplant", "cucumber", "spinach", "lettuce", "mushroom", "celery", "squash", "pumpkin", "okra", "asparagus", "vegetable"], "Other Vegetables"),
    # --- nuts ---
    (["almond", "cashew", "walnut", "pecan", "pistachio", "hazelnut", "nut"], "Nuts"),
    # --- beverages / treats (tagged, not swapped) ---
    (["wine"], "Wine"),
    (["chocolate", "cocoa", "cacao"], "Dark Chocolate"),
    (["coffee", "espresso"], "Coffee"),
]

# keywords that BLOCK an otherwise-matching rule (avoid mis-maps)
# e.g. "green bean" is a vegetable, not a pulse; "coconut milk" isn't dairy milk
IMPACT_BLOCKERS = {
    "Other Pulses": ["green bean", "string bean", "vanilla bean", "coffee bean"],
    "Milk": ["coconut milk", "almond milk", "oat milk", "rice milk", "cashew milk"],
    "Other Vegetables": [],
}

# --- 3. roles + swap groups --------------------------------------------------
ROLE_BY_ENTITY = {
    "Beef (beef herd)": "protein", "Beef (dairy herd)": "protein",
    "Lamb & Mutton": "protein", "Pig Meat": "protein", "Poultry Meat": "protein",
    "Fish (farmed)": "protein", "Prawns (farmed)": "protein", "Eggs": "protein",
    "Tofu": "protein", "Other Pulses": "protein", "Peas": "protein", "Groundnuts": "protein",
    "Milk": "dairy", "Cheese": "dairy", "Soy milk": "dairy",
    "Rice": "grain", "Wheat & Rye": "grain", "Maize": "grain", "Oatmeal": "grain", "Barley": "grain",
    "Potatoes": "starch", "Cassava": "starch",
    "Tomatoes": "vegetable", "Onions & Leeks": "vegetable", "Root Vegetables": "vegetable",
    "Brassicas": "vegetable", "Other Vegetables": "vegetable",
    "Bananas": "fruit", "Apples": "fruit", "Citrus Fruit": "fruit",
    "Berries & Grapes": "fruit", "Other Fruit": "fruit",
    "Cane Sugar": "sweetener", "Beet Sugar": "sweetener",
    "Nuts": "nut_seed", "Wine": "alcohol", "Dark Chocolate": "treat", "Coffee": "beverage",
}

# Classes that are sensibly inter-swappable. We ONLY generate substitutes
# within a group -> prevents nonsense like tomato->carrot.
SWAP_GROUPS = [
    # proteins (the hero feature: beef -> chicken / tofu / lentils)
    {"Beef (beef herd)", "Beef (dairy herd)", "Lamb & Mutton", "Pig Meat",
     "Poultry Meat", "Fish (farmed)", "Prawns (farmed)", "Eggs",
     "Tofu", "Other Pulses", "Peas", "Groundnuts"},
    # milk types
    {"Milk", "Soy milk"},
    # grains
    {"Rice", "Wheat & Rye", "Maize", "Oatmeal", "Barley"},
]

# nicer representative name to show per impact class (else most-frequent vocab word)
PREFERRED_REP = {
    "Other Pulses": "lentils", "Peas": "peas", "Tofu": "tofu",
    "Poultry Meat": "chicken", "Fish (farmed)": "fish", "Eggs": "eggs",
    "Pig Meat": "pork", "Groundnuts": "peanuts", "Soy milk": "soy milk",
    "Milk": "milk", "Wheat & Rye": "whole wheat", "Maize": "corn",
    "Oatmeal": "oats", "Barley": "barley", "Rice": "rice",
    "Beef (beef herd)": "beef", "Lamb & Mutton": "lamb",
}

# --- 4. cost (real) + nutrition fallback -------------------------------------
# Approximate US average RETAIL price in USD per kg, compiled from published
# USDA ERS (produce) and US BLS Average Price Data (meat/dairy/grains), ~2024.
# Real, national-average, point-in-time — not a live feed. cost_tier is derived.
COST_USD_PER_KG_BY_ENTITY = {
    "Beef (beef herd)": 12.0, "Beef (dairy herd)": 12.0, "Lamb & Mutton": 18.0,
    "Pig Meat": 8.0, "Poultry Meat": 7.0, "Fish (farmed)": 20.0, "Prawns (farmed)": 22.0,
    "Eggs": 5.0, "Tofu": 6.5, "Other Pulses": 3.5, "Peas": 4.0, "Groundnuts": 5.5,
    "Milk": 1.0, "Soy milk": 1.8, "Cheese": 12.0, "Rice": 2.0, "Wheat & Rye": 1.1,
    "Maize": 1.5, "Oatmeal": 2.5, "Barley": 3.0, "Potatoes": 1.8, "Cassava": 2.2,
    "Tomatoes": 4.0, "Onions & Leeks": 2.5, "Root Vegetables": 2.0, "Brassicas": 4.0,
    "Other Vegetables": 4.0, "Bananas": 1.3, "Apples": 3.0, "Citrus Fruit": 3.0,
    "Berries & Grapes": 7.0, "Other Fruit": 3.5, "Cane Sugar": 1.8, "Beet Sugar": 1.8,
    "Nuts": 13.0, "Dark Chocolate": 20.0, "Coffee": 13.0, "Wine": 15.0,
}
COST_SOURCE = "USDA ERS / US BLS average retail price (~2024, US)"


def cost_tier_from_price(usd_per_kg):
    """1 cheapest .. 4 most expensive."""
    if usd_per_kg is None:
        return None
    if usd_per_kg < 2.5:
        return 1
    if usd_per_kg < 6:
        return 2
    if usd_per_kg < 12:
        return 3
    return 4


# Fallback nutrition (per 100g) for any class the USDA build misses; real values
# come from build/05_fetch_usda_nutrition.py -> data/raw/usda/nutrition.json.
NUTRITION_BY_ENTITY = {
    "Beef (beef herd)": {"kcal": 250, "protein_g": 26},
    "Lamb & Mutton": {"kcal": 294, "protein_g": 25},
    "Pig Meat": {"kcal": 242, "protein_g": 27},
    "Poultry Meat": {"kcal": 165, "protein_g": 31},
    "Fish (farmed)": {"kcal": 180, "protein_g": 20},
    "Prawns (farmed)": {"kcal": 99, "protein_g": 24},
    "Eggs": {"kcal": 155, "protein_g": 13},
    "Tofu": {"kcal": 76, "protein_g": 8},
    "Other Pulses": {"kcal": 116, "protein_g": 9},
    "Peas": {"kcal": 81, "protein_g": 5},
    "Groundnuts": {"kcal": 567, "protein_g": 26},
    "Milk": {"kcal": 60, "protein_g": 3.4},
    "Soy milk": {"kcal": 54, "protein_g": 3.3},
    "Cheese": {"kcal": 402, "protein_g": 25},
    "Rice": {"kcal": 130, "protein_g": 2.7},
    "Wheat & Rye": {"kcal": 340, "protein_g": 13},
    "Maize": {"kcal": 96, "protein_g": 3.4},
    "Oatmeal": {"kcal": 68, "protein_g": 2.4},
    "Barley": {"kcal": 123, "protein_g": 2.3},
}

# below this GHG (kg CO2e/kg) we call an ingredient "already low-impact"
LOW_IMPACT_GHG = 2.0

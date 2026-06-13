"""Probe Kaggle for USDA nutrition + food-price datasets, and test FDC API DEMO_KEY."""
from kaggle.api.kaggle_api_extended import KaggleApi
import requests

api = KaggleApi(); api.authenticate()

def show(q, n=6):
    print(f"\n=== search: {q!r} ===")
    try:
        for d in api.dataset_list(search=q)[:n]:
            print(f"  {d.ref}   (size~{getattr(d,'totalBytes',0)//1024} KB)  '{getattr(d,'title','')[:50]}'")
    except Exception as e:
        print("  err:", e)

for q in ["usda nutrition", "usda national nutrient database", "food prices usda",
          "purchase to plate", "grocery prices", "food composition nutrients"]:
    show(q)

print("\n=== FDC API DEMO_KEY test ===")
try:
    r = requests.get("https://api.nal.usda.gov/fdc/v1/foods/search",
                     params={"query": "beef, ground", "pageSize": 1, "api_key": "DEMO_KEY"}, timeout=30)
    print("  status:", r.status_code)
    if r.status_code == 200:
        j = r.json()
        f = j.get("foods", [{}])[0]
        print("  sample:", f.get("description"))
        nutr = {n.get("nutrientName"): n.get("value") for n in f.get("foodNutrients", [])
                if n.get("nutrientName") in ("Energy", "Protein")}
        print("  nutrients:", nutr)
    else:
        print("  body:", r.text[:160])
except Exception as e:
    print("  err:", e)

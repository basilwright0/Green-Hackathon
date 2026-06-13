"""Inspect candidate Kaggle USDA nutrition datasets to pick one for the build."""
from kaggle.api.kaggle_api_extended import KaggleApi
from pathlib import Path
import csv, io, zipfile, requests

api = KaggleApi(); api.authenticate()
ROOT = Path(__file__).resolve().parent.parent
tmp = ROOT / "data" / "raw" / "usda" / "_probe"
tmp.mkdir(parents=True, exist_ok=True)

for ref in ["haithemhermessi/usda-national-nutrient-database",
            "stoicstatic/fooddata-central-nutrition-and-component-data"]:
    print(f"\n=== {ref} ===")
    try:
        files = api.dataset_list_files(ref).files
        for f in files[:12]:
            print("  file:", f.name)
    except Exception as e:
        print("  err listing:", e)

# download the SR one and peek at the main table
ref = "haithemhermessi/usda-national-nutrient-database"
print(f"\n=== downloading {ref} ===")
api.dataset_download_files(ref, path=str(tmp), unzip=True)
for p in sorted(tmp.rglob("*.csv")):
    print(f"\n-- {p.name} ({p.stat().st_size//1024} KB) --")
    with open(p, encoding="utf-8", errors="replace") as fh:
        head = fh.readline().strip()
    print("  header:", head[:300])

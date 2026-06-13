"""
Stage 6: validate the browser dataset.

Layers (see DATASET_BUILD.md §6):
  1. schema / structural validation
  2. golden-set substitution tests (must-appear / must-not-appear)
  3. per-cuisine coverage floor (Universality)
  4. size budget
  5. alias resolution

Run:  .venv\\Scripts\\python.exe build\\03_test_dataset.py
Exits non-zero if any check fails.
"""
import gzip, json
from collections import defaultdict
from pathlib import Path

import refdata as R

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "data" / "dist"
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"

PASS, FAIL = [], []
def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  -- {detail}" if detail and not cond else ""))


def main():
    ds = json.loads((DIST / "green_recipe_dataset.json").read_text(encoding="utf-8"))
    ing = ds["ingredients"]
    aliases = ds["aliases"]
    swap_classes = set().union(*R.SWAP_GROUPS)

    print("\n[1] schema / structural validation")
    req = {"name", "category", "role", "impact_class", "impact", "low_impact",
           "cost_tier", "nutrition", "cuisines", "substitutes"}
    check("every ingredient has required fields",
          all(req <= set(v) for v in ing.values()))
    check("impact values are non-negative",
          all(all(x >= 0 for x in v["impact"].values()) for v in ing.values() if v["impact"]))
    check("substitutes reference existing ingredient ids",
          all(s["id"] in ing for v in ing.values() for s in v["substitutes"]))
    check("every substitute reduces GHG (ghg_pct > 0)",
          all(s["ghg_pct"] and s["ghg_pct"] > 0 for v in ing.values() for s in v["substitutes"]))
    check("every substitute is net-greener (composite_pct > 0)",
          all(s["composite_pct"] > 0 for v in ing.values() for s in v["substitutes"]))
    check("no ingredient substitutes for itself",
          all(s["id"] != name for name, v in ing.items() for s in v["substitutes"]))
    check("substitute ids are unique per ingredient",
          all(len(set(s["id"] for s in v["substitutes"])) == len(v["substitutes"]) for v in ing.values()))

    print("\n[2] golden-set substitution tests")
    # beef -> plant proteins, all greener, all in the protein swap group
    beef = ing.get("beef", {})
    beef_subs = {s["name"] for s in beef.get("substitutes", [])}
    check("beef has >=3 substitutes", len(beef.get("substitutes", [])) >= 3,
          str(beef_subs))
    check("beef substitutes include tofu", "tofu" in beef_subs, str(beef_subs))
    check("all beef substitutes are protein-group classes",
          all(s["impact_class"] in R.SWAP_GROUPS[0] for s in beef.get("substitutes", [])))
    check("beef is NOT flagged low_impact", beef.get("low_impact") is False)
    # milk -> soy milk
    milk_subs = {s["name"] for s in ing.get("milk", {}).get("substitutes", [])}
    check("milk suggests soy milk", "soy milk" in milk_subs, str(milk_subs))
    # rice -> grains only
    rice = ing.get("rice", {})
    check("rice substitutes are all grains",
          all(s["impact_class"] in R.SWAP_GROUPS[2] for s in rice.get("substitutes", [])),
          str([s["name"] for s in rice.get("substitutes", [])]))
    # must-NOT: cheese is dairy but not in the milk swap group -> no substitutes
    check("cheese does NOT get (nonsense) substitutes",
          len(ing.get("cheese", {}).get("substitutes", [])) == 0)
    # must-NOT: a seasoning/sweetener is never a swap target
    check("sugar has no substitutes (not in a swap group)",
          len(ing.get("sugar", {}).get("substitutes", [])) == 0)
    # low-impact veg flagged, not pushed a swap
    onion = ing.get("onion", {})
    check("onion is flagged low_impact", onion.get("low_impact") is True)

    print("\n[3] per-cuisine coverage floor (Universality)")
    recipes = json.loads((RAW / "whats_cooking" / "train.json").read_text(encoding="utf-8"))
    norm = json.loads((PROC / "name_normalization.json").read_text(encoding="utf-8"))
    cov_hits = defaultdict(int); cov_tot = defaultdict(int)
    for r in recipes:
        for raw in r["ingredients"]:
            cov_tot[r["cuisine"]] += 1
            if norm.get(raw) in aliases:
                cov_hits[r["cuisine"]] += 1
    worst = 1.0
    for cu in sorted(cov_tot, key=lambda c: cov_hits[c] / cov_tot[c]):
        pct = cov_hits[cu] / cov_tot[cu]
        worst = min(worst, pct)
        if pct < 0.80:
            print(f"      {cu:14} {pct*100:5.1f}%")
    check("every cuisine >= 75% mention coverage", worst >= 0.75, f"worst={worst*100:.1f}%")

    print("\n[4] size budget")
    gz_kb = (DIST / "green_recipe_dataset.json.gz").stat().st_size / 1024
    check(f"gzipped dataset <= 2 MB (actual {gz_kb:.0f} KB)", gz_kb <= 2048)

    print("\n[5] alias resolution")
    expected = {
        "ground beef": "beef",
        "scallions": "green onion",
        "boneless skinless chicken breasts": "chicken",
        "extra-virgin olive oil": "olive oil",
    }
    for raw, want in expected.items():
        # mimic Stage-1 normalisation lookup then alias
        got = aliases.get(norm.get(raw, raw))
        check(f"alias {raw!r} -> {want!r}", got == want, f"got {got!r}")

    print(f"\n=== {len(PASS)} passed, {len(FAIL)} failed ===")
    if FAIL:
        print("FAILED:", ", ".join(FAIL))
        raise SystemExit(1)


if __name__ == "__main__":
    main()

"""
Stage 2-5: build the browser-ready custom dataset.

  2. Canonicalise the corpus ingredients -> stable canonical_id.
  3. Attach: FlavorGraph category, Poore&Nemecek impact (4 dims), illustrative cost/nutrition.
  4. Precompute flavor similarity (recipe co-occurrence PPMI) + substitution lists
     (within sensible swap groups only -> no tomato->carrot nonsense).
  5. Serialise to data/dist/green_recipe_dataset.json(.gz) + a human-review CSV.

Run:  .venv\\Scripts\\python.exe build\\02_build_dataset.py
"""
from __future__ import annotations
import csv, gzip, json, math, urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import requests
from scipy.sparse import lil_matrix
from sklearn.metrics.pairwise import cosine_similarity

import refdata as R

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
DIST = ROOT / "data" / "dist"
DIST.mkdir(parents=True, exist_ok=True)
HDRS = {"User-Agent": "green-hackathon/0.1"}

TOP_N_PER_CUISINE = 150   # deeper per-cuisine tail -> broader non-Western coverage
MAX_SUBS = 6
CUISINE_SHARE_MIN = 0.04   # ingredient "belongs" to a cuisine if >=4% of its recipes use it

OWID_SLUGS = {
    "ghg": "ghg-per-kg-poore",
    "land": "land-use-per-kg-poore",
    "water": "water-withdrawals-per-kg-poore",
    "eutroph": "eutrophying-emissions-per-kg-poore",
}


# --- canonicalisation -------------------------------------------------------
def singularize(name: str) -> str:
    if name in R.PLURAL_KEEP:
        return name
    parts = name.split()
    if not parts:
        return name
    w = parts[-1]
    if w in R.PLURAL_KEEP or len(w) <= 3:
        return name
    if w.endswith("ies"):
        w = w[:-3] + "y"
    elif w.endswith("oes"):
        w = w[:-2]
    elif w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    parts[-1] = w
    return " ".join(parts)


def canonicalize(name: str) -> str:
    name = name.strip().lower()
    if name in R.SYNONYMS:
        name = R.SYNONYMS[name]
    toks = [t for t in name.replace(",", " ").split() if t and t not in R.QUALIFIERS]
    base = " ".join(toks) if toks else name
    base = R.SYNONYMS.get(base, base)
    base = singularize(base)
    base = R.SYNONYMS.get(base, base)
    return base


def word_in(kw: str, name: str) -> bool:
    if " " in kw:
        return kw in name
    return kw in name.split()


def map_impact_class(name: str):
    toks = name.split()
    if "oil" in toks:
        return None  # oils have no class in the OWID-38 set; don't mislabel as veg
    if name == "pepper":
        return None  # bare "pepper" = black pepper (a spice), not bell/chili pepper
    for keywords, entity in R.IMPACT_RULES:
        for kw in keywords:
            if word_in(kw, name):
                if any(b in name for b in R.IMPACT_BLOCKERS.get(entity, [])):
                    break  # blocked -> try next rule
                return entity
    return None


# --- load sources -----------------------------------------------------------
def load_owid_impacts() -> dict[str, dict]:
    owid_dir = RAW / "owid"
    owid_dir.mkdir(parents=True, exist_ok=True)
    metrics = {}
    for key, slug in OWID_SLUGS.items():
        dest = owid_dir / f"{slug}.csv"
        if not dest.exists():
            url = f"https://ourworldindata.org/grapher/{slug}.csv?v=1&csvType=full&useColumnShortNames=true"
            dest.write_bytes(requests.get(url, headers=HDRS, timeout=60).content)
        rows = dest.read_text(encoding="utf-8").splitlines()
        d = {}
        for ln in rows[1:]:
            p = ln.split(",")
            try:
                d[p[0]] = float(p[-1])
            except ValueError:
                pass
        metrics[key] = d
    impacts = {}
    for entity in metrics["ghg"]:
        if all(entity in metrics[k] for k in metrics):
            impacts[entity] = {k: metrics[k][entity] for k in metrics}
    print(f"  OWID impacts: {len(impacts)} food classes with all 4 metrics")
    return impacts


def load_fg_categories() -> dict[str, str]:
    path = RAW / "flavorgraph" / "dict_ingr2cate.csv"
    cats = {}
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            cats[row["ingredient"].replace("_", " ").lower()] = row["category"]
    return cats


def load_fg_similarity(vocab: set[str]):
    """Flavor-fit similarity from the REAL FlavorGraph graph (Apache-2.0 CSVs, no pickle).

    Each ingredient is represented by its graph neighborhood — shared flavor compounds
    (ingr-fcomp edges, FlavorGraph's signature signal) + ingredient co-occurrence
    (ingr-ingr edges). Cosine over those neighborhoods = flavor compatibility.
    """
    fgdir = RAW / "flavorgraph"
    id2type, name2id = {}, {}
    with open(fgdir / "nodes_191120.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            nm = r["name"].replace("_", " ").lower()
            id2type[r["node_id"]] = r["node_type"]
            name2id.setdefault(nm, r["node_id"])
    canon2fg = {c: name2id[c] for c in vocab
                if c in name2id and id2type.get(name2id[c]) == "ingredient"}
    fgids = set(canon2fg.values())

    rows = {fgid: {} for fgid in fgids}  # ingredient node -> {neighbor node id: score}
    with open(fgdir / "edges_191120.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            a, b, et = r["id_1"], r["id_2"], r["edge_type"]
            score = float(r["score"]) if r["score"] else 1.0  # compound edges are binary (no weight)
            if a in rows:
                rows[a][b] = max(rows[a].get(b, 0.0), score)
            if et.startswith("ingr-ingr") and b in rows:
                rows[b][a] = max(rows[b].get(a, 0.0), score)

    fgid_list = sorted(fgids)
    ridx = {fgid: i for i, fgid in enumerate(fgid_list)}
    col_index = {}
    for feats in rows.values():
        for c in feats:
            col_index.setdefault(c, len(col_index))
    M = lil_matrix((len(fgid_list), len(col_index)), dtype=np.float64)
    for fgid, feats in rows.items():
        i = ridx[fgid]
        for c, v in feats.items():
            M[i, col_index[c]] = v
    sim = cosine_similarity(M.tocsr())

    fg2canon = {v: k for k, v in canon2fg.items()}
    fgsim = {}
    for fgid_a in fgid_list:
        ca = fg2canon[fgid_a]
        ia = ridx[fgid_a]
        fgsim[ca] = {fg2canon[fgid_b]: float(sim[ia, ridx[fgid_b]])
                     for fgid_b in fgid_list if fgid_b != fgid_a}
    return fgsim, set(canon2fg)


# --- main -------------------------------------------------------------------
def main():
    print("[load] corpus + Stage-1 normalisation")
    recipes = json.loads((RAW / "whats_cooking" / "train.json").read_text(encoding="utf-8"))
    norm = json.loads((PROC / "name_normalization.json").read_text(encoding="utf-8"))
    impacts = load_owid_impacts()
    fg_cats = load_fg_categories()
    nutr_path = RAW / "usda" / "nutrition.json"
    nutrition = json.loads(nutr_path.read_text(encoding="utf-8")) if nutr_path.exists() else {}
    print(f"  USDA nutrition: {len(nutrition)} classes")

    # raw -> canonical
    raw2canon = {raw: canonicalize(n) for raw, n in norm.items()}

    print("[stage2] recount frequencies at canonical level")
    global_df = Counter()
    per_cuisine_df = defaultdict(Counter)
    cuisine_totals = Counter()
    recipe_canon = []  # list of (cuisine, set(canonical))
    for r in recipes:
        cuisine = r["cuisine"]
        cuisine_totals[cuisine] += 1
        canon = {raw2canon[i] for i in r["ingredients"]}
        recipe_canon.append((cuisine, canon))
        for c in canon:
            global_df[c] += 1
            per_cuisine_df[cuisine][c] += 1

    # stratified vocabulary = union of top-N per cuisine
    vocab = set()
    for counter in per_cuisine_df.values():
        for name, _ in counter.most_common(TOP_N_PER_CUISINE):
            vocab.add(name)
    # force-include any canonical that maps into a swap group (so all proteins are present)
    swap_classes = set().union(*R.SWAP_GROUPS)
    forced = 0
    for name in global_df:
        if global_df[name] >= 15 and map_impact_class(name) in swap_classes and name not in vocab:
            vocab.add(name); forced += 1
    vocab = sorted(vocab)
    vidx = {n: i for i, n in enumerate(vocab)}
    print(f"  canonical vocab: {len(vocab)}  (+{forced} forced swap-group members)")

    print("[stage3] attach category / impact / cost / nutrition")
    ing = {}
    for name in vocab:
        ic = map_impact_class(name)
        imp = impacts.get(ic) if ic else None
        cuisines = sorted(
            [(cu, per_cuisine_df[cu][name] / cuisine_totals[cu]) for cu in per_cuisine_df
             if per_cuisine_df[cu][name] / cuisine_totals[cu] >= CUISINE_SHARE_MIN],
            key=lambda x: -x[1])
        ing[name] = {
            "name": name,
            "category": fg_cats.get(name),
            "role": R.ROLE_BY_ENTITY.get(ic) if ic else None,
            "impact_class": ic,
            "impact": {k: round(v, 3) for k, v in imp.items()} if imp else None,
            "impact_source": "Poore & Nemecek 2018 (OWID)" if imp else None,
            "low_impact": bool(imp and imp["ghg"] < R.LOW_IMPACT_GHG),
            "cost_usd_per_kg": R.COST_USD_PER_KG_BY_ENTITY.get(ic) if ic else None,
            "cost_tier": R.cost_tier_from_price(R.COST_USD_PER_KG_BY_ENTITY.get(ic)) if ic else None,
            "cost_source": R.COST_SOURCE if (ic in R.COST_USD_PER_KG_BY_ENTITY) else None,
            "nutrition": (nutrition.get(ic) or R.NUTRITION_BY_ENTITY.get(ic)) if ic else None,
            "nutrition_source": ("USDA SR" if ic in nutrition else
                                 ("illustrative" if ic and R.NUTRITION_BY_ENTITY.get(ic) else None)),
            "global_freq": global_df[name],
            "cuisines": [c for c, _ in cuisines[:6]],
            "substitutes": [],
        }
    n_imp = sum(1 for v in ing.values() if v["impact"])
    print(f"  ingredients with impact data: {n_imp}/{len(vocab)}")

    print("[stage4] flavor similarity (co-occurrence PPMI cosine)")
    V = len(vocab)
    co = np.zeros((V, V), dtype=np.float64)
    ci = np.zeros(V, dtype=np.float64)
    N = len(recipe_canon)
    for _, canon in recipe_canon:
        idxs = [vidx[c] for c in canon if c in vidx]
        for a in idxs:
            ci[a] += 1
        for x in range(len(idxs)):
            for y in range(x + 1, len(idxs)):
                co[idxs[x], idxs[y]] += 1
                co[idxs[y], idxs[x]] += 1
    ppmi = np.zeros((V, V), dtype=np.float64)
    for a in range(V):
        if ci[a] == 0:
            continue
        for b in range(V):
            if co[a, b] > 0 and ci[b] > 0:
                pmi = math.log((co[a, b] * N) / (ci[a] * ci[b]))
                ppmi[a, b] = max(0.0, pmi)
    cooc_sim = cosine_similarity(ppmi)  # fallback flavor-fit for non-FlavorGraph ingredients

    print("[stage4] flavor-fit from real FlavorGraph graph (shared compounds + co-occurrence)")
    fgsim, fg_covered = load_fg_similarity(set(vocab))
    print(f"  FlavorGraph-covered ingredients: {len(fg_covered)}/{len(vocab)}")

    print("[stage4] precompute substitutes within swap groups")
    # representative ingredient per impact class (most-frequent vocab member)
    class_members = defaultdict(list)
    for name in vocab:
        ic = ing[name]["impact_class"]
        if ic:
            class_members[ic].append(name)
    rep_id = {}
    for ic, members in class_members.items():
        # prefer the curated nice name if it exists as a vocab member of this class
        pref = R.PREFERRED_REP.get(ic)
        pref_canon = canonicalize(pref) if pref else None
        if pref_canon in vidx and ing.get(pref_canon, {}).get("impact_class") == ic:
            rep_id[ic] = pref_canon
        else:
            rep_id[ic] = max(members, key=lambda m: global_df[m])
    rep_name = {ic: R.PREFERRED_REP.get(ic, rep_id[ic]) for ic in rep_id}

    def group_of(ic):
        for g in R.SWAP_GROUPS:
            if ic in g:
                return g
        return None

    def reductions(src, cand):
        out = {}
        for m in ("ghg", "land", "water", "eutroph"):
            if src[m] > 0:
                out[m] = round(100 * (src[m] - cand[m]) / src[m], 1)
        comp = sum(out.values()) / len(out) if out else 0
        return out, comp

    for name in vocab:
        ic = ing[name]["impact_class"]
        if not ic or ic not in impacts:
            continue
        group = group_of(ic)
        if not group:
            continue
        src = impacts[ic]
        cands = []
        for cand_ic in group:
            if cand_ic == ic or cand_ic not in rep_id:
                continue
            cand = impacts[cand_ic]
            red, comp = reductions(src, cand)
            if red.get("ghg", 0) <= 0 or comp <= 0:
                continue
            rid = rep_id[cand_ic]
            if name in fg_covered and rid in fgsim.get(name, {}):
                fit, fit_src = round(fgsim[name][rid], 3), "flavorgraph"
            else:
                fit = round(float(cooc_sim[vidx[name], vidx[rid]]), 3) if rid in vidx else 0.0
                fit_src = "cooccurrence"
            cands.append({
                "id": rid, "name": rep_name[cand_ic], "impact_class": cand_ic,
                "ghg_pct": red.get("ghg"), "land_pct": red.get("land"),
                "water_pct": red.get("water"), "eutroph_pct": red.get("eutroph"),
                "composite_pct": round(comp, 1), "fit": fit, "fit_src": fit_src,
                "cost_usd_per_kg": R.COST_USD_PER_KG_BY_ENTITY.get(cand_ic),
                "cost_tier": R.cost_tier_from_price(R.COST_USD_PER_KG_BY_ENTITY.get(cand_ic)),
                "cuisines": ing[rid]["cuisines"],
            })
        cands.sort(key=lambda c: (-c["composite_pct"], -c["fit"]))
        ing[name]["substitutes"] = cands[:MAX_SUBS]

    print("[stage5] serialise browser dataset")
    # alias map: every normalized name whose canonical is in vocab
    aliases = {}
    for raw, n in norm.items():
        c = raw2canon[raw]
        if c in vocab:
            aliases[n] = c
    for name in vocab:
        aliases.setdefault(name, name)

    dataset = {
        "meta": {
            "schema_version": 1,
            "n_ingredients": len(vocab),
            "impact_source": "Poore & Nemecek 2018 via Our World in Data (CC-BY)",
            "category_source": "FlavorGraph (Park et al. 2020)",
            "cuisine_source": "Kaggle What's Cooking (Yummly)",
            "flavor_similarity": "FlavorGraph graph cosine (shared compounds + co-occurrence); recipe-co-occurrence fallback",
            "nutrition_source": "USDA National Nutrient Database (SR), per 100g",
            "cost_source": R.COST_SOURCE,
            "disclaimers": [
                "Impact values are GLOBAL AVERAGES; producer variance is large. Show ranges in UI.",
                "Nutrition is USDA SR per 100g; cost is USDA ERS / BLS US average retail (~2024), point-in-time.",
                "Substitutes are generated only within curated swap groups (protein/milk/grain).",
                "Pesticide data is not included (no clean per-ingredient source).",
            ],
        },
        "aliases": aliases,
        "ingredients": ing,
    }

    json_path = DIST / "green_recipe_dataset.json"
    json_path.write_text(json.dumps(dataset, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    gz_path = DIST / "green_recipe_dataset.json.gz"
    with gzip.open(gz_path, "wt", encoding="utf-8") as fh:
        json.dump(dataset, fh, ensure_ascii=False, separators=(",", ":"))

    # human-review CSV
    csv_path = PROC / "canonical_ingredients.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["canonical_id", "category", "role", "impact_class", "ghg", "land",
                    "water", "eutroph", "low_impact", "n_substitutes", "global_freq", "cuisines"])
        for name in sorted(vocab, key=lambda n: -global_df[n]):
            v = ing[name]
            imp = v["impact"] or {}
            w.writerow([name, v["category"], v["role"], v["impact_class"],
                        imp.get("ghg"), imp.get("land"), imp.get("water"), imp.get("eutroph"),
                        v["low_impact"], len(v["substitutes"]), v["global_freq"],
                        ";".join(v["cuisines"])])

    raw_kb = json_path.stat().st_size / 1024
    gz_kb = gz_path.stat().st_size / 1024
    print("\n=== SUMMARY ===")
    print(f"ingredients:           {len(vocab)}")
    print(f"with impact data:      {n_imp}")
    print(f"with substitutes:      {sum(1 for v in ing.values() if v['substitutes'])}")
    print(f"JSON size:             {raw_kb:.0f} KB  (gzipped {gz_kb:.0f} KB)")
    print(f"aliases:               {len(aliases)}")
    print("substitutes (greenest-first) with FlavorGraph flavor-fit:")
    for demo in ("beef", "rice", "milk", "shrimp"):
        if demo in ing and ing[demo]["substitutes"]:
            subs = ", ".join(f"{s['name']}(-{s['ghg_pct']}%GHG, fit {s['fit']:.2f}/{s['fit_src'][:2]})"
                             for s in ing[demo]["substitutes"][:4])
            print(f"  {demo:8} -> {subs}")
    # by flavor-fit, what's the best-matching swap for beef?
    if ing.get("beef", {}).get("substitutes"):
        best = max(ing["beef"]["substitutes"], key=lambda s: s["fit"])
        print(f"  beef best flavor-match: {best['name']} (fit {best['fit']:.2f})")
    print("\nwrote:")
    for p in (json_path, gz_path, csv_path):
        print("  ", p.relative_to(ROOT))


if __name__ == "__main__":
    main()

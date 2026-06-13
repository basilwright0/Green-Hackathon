# Custom Dataset — Build Plan

How we combine several open datasets into one browser-ready dataset that powers the app. See [PLAN.md](PLAN.md) for the product and [DATASETS.md](DATASETS.md) for the raw source list.

_Last updated: 2026-06-13. Architecture decided: **client-side only** — so the dataset must be small, static, and precomputed._

> **Build environment: ready ✅** A Python 3.13 virtualenv (`.venv/`) is set up with all build-time libraries installed and smoke-tested (the ingredient parser correctly extracts name/qty/unit). Reproduce with `python -m venv .venv` then `.venv\Scripts\python.exe -m pip install -r requirements.txt`. See [requirements.txt](requirements.txt). Note: `kaggle` needs your own API token before it can download the Kaggle-hosted sets.

> **Build status: COMPLETE ✅ (v2)** — the full pipeline runs and the browser dataset is built + tested (**22/22 checks pass**).
> Run order: `01_build_vocabulary.py` → `05_fetch_usda_nutrition.py` → `02_build_dataset.py` → `03_test_dataset.py` → `04_export_web.py` (curated mappings live in `build/refdata.py`).
>
> **Output:** [`data/dist/green_recipe_dataset.json.gz`](data/dist/green_recipe_dataset.json.gz) — **1,030 ingredients, 59 KB gzipped** (budget ≤ 2 MB). 619 have real impact data + real USDA nutrition; 387 have substitutes. Human-review copy: [`data/processed/canonical_ingredients.csv`](data/processed/canonical_ingredients.csv).
> Example output: `beef → tofu (−96.8% GHG), lentils (−98.2%), eggs (−95.3%), chicken …` · `rice → barley (−73.5%), wheat, corn` · `milk → soy milk (−68.9%)`.
>
> **Real data used:** impacts = Poore & Nemecek 2018 via OWID (GHG / land / water / eutrophication, 38 classes, CC-BY) · categories = FlavorGraph · cuisine frequencies = What's Cooking.
>
> **Honest deviations from the original plan (state these to judges):**
> - **FlavorGraph flavor-fit IS wired in — from the real graph, not the pickle.** The precomputed embeddings ship only as a `.pkl`, and unpickling an externally-downloaded file is a code-execution risk (correctly blocked). So flavor-fit is computed from FlavorGraph's **plain-CSV graph** (`nodes_191120.csv` + `edges_191120.csv`, Apache-2.0): cosine over each ingredient's neighbourhood of **shared flavour compounds + co-occurrence**. 647/839 ingredients map to FlavorGraph nodes; the rest fall back to recipe co-occurrence (`fit_src` records which). The app shows a flavour-match score and can sort alternatives by it. _Example: beef's closest flavour match is **chicken** (0.47), while the greenest are tofu/peas/lentils._
> - **Oils/fats and butter are not impact-ranked** — the OWID-38 subset has no oil class, so they're left unmapped rather than guessed.
> - **Nutrition is now real USDA** — kcal/protein/fibre per 100g from the USDA National Nutrient Database (SR), fetched per impact class by `build/05_fetch_usda_nutrition.py`. (The live FDC API works with `DEMO_KEY` but its real hourly cap is too low for a full pull, so the build uses the Kaggle-hosted SR table.)
> - **Cost is real published US retail price** (USD/kg) compiled from USDA ERS (produce) + US BLS Average Price Data (meat/dairy/grains), ~2024 — national-average, point-in-time, not a live feed. `cost_tier` is derived from it. Both surfaced in the UI (e.g. beef 21 g protein · 131 kcal · ~$12/kg; tofu 16 g · 145 kcal · ~$6.5/kg).
> - **Pesticides excluded** (no clean per-ingredient source), as planned.
>
> **Coverage (v2):** per-cuisine ingredient coverage is now **88–96%** (was 80–89%) after deepening the per-cuisine vocabulary and adding non-Western mappings (dal→lentils, paneer→cheese, basmati→rice, bok choy/daikon/taro, edamame, naan/roti…). Non-Western cuisines are now the *best* covered (Indian 94.8%, Moroccan 95.7%, Thai 94.5%).

## Output schema (for the web app)

The client loads one gzipped JSON. Shape:

```jsonc
{
  "meta":     { "schema_version": 1, "impact_source": "...", "disclaimers": [ ... ] },
  "aliases":  { "ground beef": "beef", "scallions": "green onion", ... },   // parsed-name -> canonical_id
  "ingredients": {
    "beef": {
      "name": "beef", "category": "Meat/Animal Product", "role": "protein",
      "impact_class": "Beef (beef herd)",
      "impact": { "ghg": 99.48, "land": 326.2, "water": 1451.2, "eutroph": 365.3 },
      "impact_source": "Poore & Nemecek 2018 (OWID)",
      "low_impact": false,
      "cost_usd_per_kg": 12.0, "cost_tier": 4, "cost_source": "USDA ERS / US BLS average retail (~2024, US)",
      "nutrition": { "kcal": 131, "protein_g": 21.4, "fiber_g": 0, "source_desc": "Beef, ground, 95% lean..." },
      "nutrition_source": "USDA SR",
      "cuisines": ["southern_us", "british", ...],
      "substitutes": [
        { "id": "tofu", "name": "tofu", "impact_class": "Tofu",
          "ghg_pct": 96.8, "land_pct": 98.1, "water_pct": 95.9, "eutroph_pct": 97.4,
          "composite_pct": 97.1, "fit": 0.22, "fit_src": "flavorgraph",
          "cost_tier": 2, "cuisines": ["chinese","thai",...] }
      ]
    }
  }
}
```

**Runtime flow (client-side):** parse recipe line → look up the name in `aliases` → get `canonical_id` → read `ingredients[id]`. If it has `substitutes`, show them. Default order is greenest-first (`composite_pct`); the app also offers a **"Best flavour match"** sort by `fit` (FlavorGraph flavour compatibility), and tags swaps whose `cuisines` include the user's cuisine. If `low_impact` is true or `substitutes` is empty, show "already a low-impact choice ✓". Always present `impact` as a range/approximate, per the disclaimers.

---

## 1. What we're actually building

One artifact — a **canonical ingredient table** — plus **precomputed substitution lists**. Each canonical ingredient is one row keyed by a stable `canonical_id` (e.g. `green_onion`), with everything the app needs attached:

| Field | Source | Purpose |
|---|---|---|
| `canonical_id`, `display_name` | our vocabulary | stable key |
| `aliases[]` (multilingual) | Open Food Facts taxonomy | match free-text & non-English names |
| `category` / functional role | FlavorDB2 / OFF | "swap within same role" hard filter |
| `impact_class` | hand-mapped → Poore & Nemecek | links ingredient → footprint numbers |
| `ghg`, `land`, `water`, `eutroph` (+ min/max range) | Poore & Nemecek / Agribalyse | the green payload |
| `cost` | USDA Purchase-to-Plate | Equitable co-benefit |
| `nutrition` (kcal, protein…) | USDA FoodData Central | health co-benefit |
| `cuisine_freq{}` | computed from recipe corpora | cuisine-fit filter |
| `substitutes[]` (precomputed, ranked) | FlavorGraph + the filter stack | what the browser displays |

> **Key design move:** the browser does **no graph math and no ML at runtime.** We precompute the `substitutes[]` list offline (build-time, in Python) for every ingredient. At runtime the app just does: parse ingredient → look up `canonical_id` → read its precomputed `substitutes[]` → filter by the user's cuisine → show deltas. This keeps the shipped data tiny and lookups instant — which is also why it scales to far past 10k users with zero server.

---

## 2. Datasets we're using (and what each contributes)

| Source | Contributes to the custom dataset | License |
|---|---|---|
| **FlavorGraph** | flavor-similarity → precomputed `substitutes[]` candidates | Apache-2.0 ✅ |
| **FlavorDB2 + Open Food Facts taxonomy** | functional `category` + multilingual `aliases[]` | free / ODbL ✅ |
| **What's Cooking (Yummly) + RecipeDB + Food.com** | `cuisine_freq{}` (how often each ingredient appears per cuisine) | Kaggle / non-commercial ⚠️ |
| **Poore & Nemecek (OWID)** | impact numbers (GHG/land/water/eutrophication) per `impact_class` | CC-BY ✅ |
| **Agribalyse** _(stretch)_ | finer impact granularity + proper eutrophication | free CSV ✅ |
| **USDA Purchase-to-Plate + FoodData Central** | `cost` + `nutrition` | public domain ✅ |
| **GISMo** _(optional)_ | extra substitution candidate pairs | MIT-style ✅ |
| **`ingredient-parser-nlp`** | build-time tooling to clean ingredient names (not shipped) | MIT ✅ |

---

## 3. The build pipeline (offline / build-time, run in Python)

This runs on a laptop, not in the browser. Output is committed static files.

```
Stage 1  Define canonical vocabulary  ── stratified per-cuisine top-N (see §5)
Stage 2  Entity resolution            ── map every source's names → canonical_id
Stage 3  Attach attributes            ── category, impact, cost, nutrition, cuisine_freq
Stage 4  Precompute substitutes       ── FlavorGraph neighbors ∩ same role ∩ lower impact, ranked
Stage 5  Serialize for browser        ── prune to covered ingredients, JSON + gzip
Stage 6  Validate & test              ── §6
```

- **Stage 2 (entity resolution) is the hard, credibility-critical step.** Approach: normalize (lowercase, singularize, strip prep words like "chopped"), match against OFF synonym lists, fuzzy-match the rest (e.g. `rapidfuzz`), then **manually review the top ~200 most-frequent ingredients** by hand. The top 200 cover the large majority of recipe mentions, so manual review there buys most of the accuracy.
- **Tooling:** Python (`pandas`, `rapidfuzz`, `ingredient-parser-nlp`). Build script is re-runnable and deterministic so the dataset is reproducible.

---

## 4. Browser packaging

Constraint: it ships as a static asset and must load fast on a low-end phone (Universality).

- **Format:** plain **JSON, gzipped**, served via CDN/static host. Lookups are plain JS object access. No DB needed.
- **Size budget:** target **≤ 2–3 MB gzipped** for the initial load. We hit this by:
  - **Pruning to covered ingredients only** (a few hundred to ~2,000, not FlavorGraph's full 8k nodes).
  - **Shipping precomputed neighbor lists, not raw 300-dim embeddings** (the 10 MB pickle never reaches the browser).
  - Lazy-loading heavy detail (full nutrition/ranges) on demand; ship the lookup + top swaps up front.
- **Escalation path if it grows:** if data outgrows a single JSON, move to **SQLite-WASM (`sql.js`) or DuckDB-WASM** for queryable client-side data — still no server. Not needed for the MVP.

---

## 5. Ensuring global diversity (Universality pillar)

Naively taking the global top-N ingredients over-represents Western food. We avoid that deliberately:

1. **Stratified vocabulary:** build the canonical list as the **union of top-N ingredients _per cuisine_**, not global top-N. This guarantees staples like fish sauce, gochujang, miso, plantain, cassava, paneer, and tofu are present.
2. **Diverse sources:** use **RecipeDB (74 countries)** to broaden beyond the US-skewed corpora; weight cuisine coverage rather than raw recipe counts.
3. **Per-cuisine coverage floor:** measure ingredient-resolution and substitution-availability **per cuisine**, and require each demo cuisine to clear a floor (e.g. ≥ 85% of its ingredient mentions resolved). Track this in a **diversity scorecard**.
4. **Confidence flags for data gaps:** many non-Western staples lack precise impact data (P&N's classes are coarse/Western). Map to the nearest `impact_class` and **mark the value as estimated** rather than hiding the gap.
5. **Multilingual matching:** use OFF's multilingual synonyms so non-English ingredient names resolve.
6. **No cultural-erasure swaps:** the role + cuisine filters ensure we never suggest dropping a culturally central ingredient or a Western swap for a non-Western dish.

> Demo cuisines should be picked diverse on purpose — e.g. one East Asian, one South Asian, one Latin American, one European, one African — to *show* Universality, not just claim it.

---

## 6. How we test the dataset

A dataset needs a test suite just like code. Layers, cheapest first:

1. **Schema/structural validation (automated):** every row has required fields; types correct; impact values within plausible bounds (no negative GHG; beef > lentils); `min ≤ max` on ranges.
2. **Coverage tests:** against a **held-out set of real recipes from every target cuisine**, what % of ingredient mentions resolve to a `canonical_id`? Track per cuisine (feeds §5 floor).
3. **Mapping-accuracy audit (manual sample):** sample N resolved ingredients, hand-verify the `canonical_id` and `impact_class` are correct. This is the credibility metric — track precision.
4. **Golden-set substitution tests:** a curated list of known-good swaps (beef→lentils, cow milk→oat milk) that **must** appear, and known-bad swaps (sugar→onion) that **must not**. Assert against it — unit tests for recommendations.
5. **Cross-source consistency:** where two impact datasets cover the same ingredient, do they roughly agree? Flag big discrepancies for review.
6. **Browser/runtime tests:** load the JSON in the browser; measure **file size, load time, and lookup latency on a throttled/low-end device** (Lighthouse / Playwright). Low-bandwidth performance is a Universality concern.
7. **Human eval harness:** feed real recipes from each cuisine through the real lookup and have the team rate the swaps 1–5. This is the ultimate "is it any good" test.

_Browser-level testing can use the Playwright tooling already available in this environment._

---

## 7. Making sure the dataset fits the web-app

Fit = the dataset is shaped by the app's actual runtime query, sized for the client, and proven on a real slice early.

- **Schema follows the access pattern:** the only runtime query is *"given a parsed ingredient + a cuisine, return ranked swaps + deltas."* So the JSON is a lookup keyed by `canonical_id` with precomputed `substitutes[]` — not a generic normalized schema. Design for the query, not for tidiness.
- **Hard size/perf budget** (§4) is a fit requirement, not an afterthought — if it doesn't load fast on a phone, it doesn't fit.
- **Vertical slice first (build order):** before scaling, build a **demo-complete mini-dataset** — a few hundred ingredients covering the demo cuisines — that works **end-to-end** through the real UI lookup. Validate output quality + load speed, *then* expand. A small dataset that works beats a huge one that's half-mapped.
- **Provenance + confidence columns:** store the source and a confidence flag per value, so the app can show "data: P&N global avg" and we can debug and defend numbers to judges.
- **Versioning:** the build script is re-runnable and deterministic; the dataset is a versioned build artifact.

---

## 8. Recommended build order

1. **Pin demo cuisines** (diverse set) — everything downstream depends on this.
2. **Stage 1–3 for a small stratified vocabulary** (a few hundred ingredients) → the data spine.
3. **Stage 4–5** → precompute substitutes, serialize a first JSON.
4. **Wire a thin UI lookup** → run 5 real recipes across cuisines end-to-end (the fit test, §7).
5. **Stand up the test suite** (§6) and the diversity scorecard (§5).
6. **Expand** vocabulary + add Agribalyse/GISMo only once the slice works.

**Open decisions:** demo cuisine list · client-side parsing approach (JS/WASM parser vs precomputed lookup) · exact size budget. (Tracked in [PLAN.md §10](PLAN.md).)

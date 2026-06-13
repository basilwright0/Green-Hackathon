# Verdant — web app

Client-side recipe evaluator. Paste a recipe (or import one link), see each ingredient's
environmental score across four categories, and click an ingredient to expand greener
alternatives ordered most-eco-friendly first.

## Run it

**No build, no server, no backend** — the dataset is bundled in `dataset.js`.

- **Easiest:** double-click `index.html` (opens in your browser via `file://`). Paste / example
  / per-ingredient analysis all work offline.
- **Full features (link import):** serve the folder over HTTP, because browsers block
  cross-site `fetch` from `file://`:
  ```
  python -m http.server 8123 --directory web
  # then open http://localhost:8123/
  ```

## Files
| File | Purpose |
|---|---|
| `index.html` | markup + layout |
| `styles.css` | styling (green theme, responsive, accessible) |
| `app.js` | ingredient matching, scoring, expand logic, link import |
| `dataset.js` | the bundled dataset (`window.GREEN_DATASET`) — generated, do not edit by hand |

## How it works
1. Each recipe line is cleaned (quantities/units/qualifiers stripped) and matched against the
   dataset's `aliases` map → a `canonical_id`.
2. The ingredient's impact (Poore & Nemecek: climate / land / water / nutrient runoff) is shown
   as relative bars + Low/Med/High.
3. Clicking an ingredient reveals its precomputed `substitutes`. A **sort toggle** orders them by
   overall greenness (default) or by **FlavorGraph flavour match**; each shows a flavour-match bar.
4. A cuisine selector tags alternatives that are common in the chosen cuisine.
5. **Quantity-aware totals:** amounts are parsed (g, kg, oz, lb, cups, tbsp, cloves…) so the summary
   shows the whole-recipe footprint and what the greenest swaps would save. Set **Servings** for
   per-serving figures.
6. Real **USDA nutrition** (kcal / protein per 100g) and **USDA-ERS/BLS cost** (USD/kg) are shown on
   each ingredient and each alternative — the health & cost co-benefits.

## Regenerating the dataset
The bundle comes from the build pipeline (see [../DATASET_BUILD.md](../DATASET_BUILD.md)):
```
.venv\Scripts\python.exe build\05_fetch_usda_nutrition.py  # real USDA nutrition (cached)
.venv\Scripts\python.exe build\02_build_dataset.py         # rebuild dataset
.venv\Scripts\python.exe build\04_export_web.py            # refresh web/dataset.js
```

## Link import
Demo scope: **AllRecipes.com**. It reads the page's schema.org `recipeIngredient` data via a
public CORS proxy. This is best-effort (proxies/recipe sites can block it) — if it fails, the
app tells the user to paste instead. Pasting always works.

## Known limits (v2)
- Oils/fats not impact-ranked (no class in the source data); shown as "no data".
- Ingredient matching is English-only for now.
- Flavour-fit uses the real FlavorGraph graph where an ingredient maps to its nodes (most common
  ones); the rest fall back to recipe co-occurrence (each swap records its `fit_src`).
- Quantity → grams uses approximate densities (volume ≈ 1 g/ml; a counted item with no unit ≈ 100 g),
  so whole-recipe totals are estimates, not lab figures.
- Cost is US national-average retail (~2024), point-in-time; nutrition is USDA SR per 100g.

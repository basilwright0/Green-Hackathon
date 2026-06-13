# Datasets — Green Recipe Swap

All candidate data sources by category, with verified license/access notes. See [PLAN.md](PLAN.md) for how they fit together.

_Last verified: 2026-06-13. Prioritize open, freely-downloadable, hackathon-usable sources._

**Legend:** ✅ open & downloadable now · ⚠️ friction (registration / scraping / non-commercial / API-only) · 🔒 gated or commercial

---

## A. Recipes with cuisine / regional labels

| Dataset | Contains | Size | Access | URL |
|---|---|---|---|---|
| **What's Cooking (Yummly)** | Ingredient lists + **cuisine labels** (20 cuisines) | ~40k | ✅ Kaggle | https://www.kaggle.com/c/whats-cooking |
| **RecipeDB** (cosylab, IIIT-Delhi) | **Cuisine/region** (74 countries), 20k+ ingredients, cooking processes, USDA nutrition links, dietary tags, FlavorDB links | ~118k | ⚠️ web/Elastic; companion NER data on [GitHub](https://github.com/cosylabiiit/Recipedb-companion-data); non-commercial | https://cosylab.iiitd.edu.in/recipedb/ |
| **Food.com / GeniusKitchen** (Majumder et al. 2019) | Recipes, steps, **cuisine/occasion tags**, 1M+ reviews | 230k | ✅ Kaggle (account) | https://www.kaggle.com/datasets/shuyangli94/food-com-recipes-and-user-interactions |
| **Epicurious** | Ingredients, **cuisine/origin tags**, ratings, basic nutrition | ~20k | ✅ Kaggle | https://www.kaggle.com/datasets/hugodarwood/epirecipes |
| **RecipeNLG** | Title, ingredients (raw + **parsed/cleaned**), directions; _no cuisine_ | ~2.2M | ✅ Kaggle/HF, non-commercial | https://www.kaggle.com/datasets/paultimothymooney/recipenlg |
| **Recipe1M+** | Ingredients, instructions, 13M images; weak cuisine | ~1M | 🔒 research-gated registration | https://im2recipe.csail.mit.edu/ |
| **TasteAtlas** | Strong regional/origin dish curation | ~10k | 🔒 no API/dump; scraping against ToS | https://www.tasteatlas.com/ |

**Picks:** **What's Cooking** (clean, easy cuisine labels) + **RecipeDB** (richest) + **Food.com** (scale). _Caveat: all Western/US-skewed; "cuisine" tags are often noisy free-tags, not clean taxonomies._

---

## B. Ingredient-type / category / functional-role taxonomies

| Dataset | Contains | Size | Access | URL |
|---|---|---|---|---|
| **Open Food Facts taxonomies** | Hierarchical **ingredient + category taxonomy**, multilingual synonyms, additives, allergens, NOVA, nutrition | 3M+ products; taxonomies separate | ✅ ODbL, daily exports + HF dump + API | https://world.openfoodfacts.org/data |
| **FlavorDB2** (cosylab) | Flavor molecules linked to ingredients in **34 categories** (vegetable, spice, fruit…) | ~936 ingredients / 25k molecules | ✅ free, non-commercial, no login | https://cosylab.iiitd.edu.in/flavordb2/ |
| **USDA FoodData Central** | 300k+ foods with **`foodCategory`** + full nutrient panels | 300k+ | ✅ public domain, free API + bulk CSV | https://fdc.nal.usda.gov/ |
| **CulinaryDB** (cosylab) | Ingredient list w/ categories, recipes by region; **4 CSVs in a zip** (easier export than RecipeDB) | — | ✅ free, non-commercial | https://cosylab.iiitd.edu.in/culinarydb/ |

**Picks:** **Open Food Facts** (most open) + **FlavorDB2** (34 categories, pairs with FlavorGraph) + **USDA FDC** (canonical food list). _OFF is packaged-product-centric; ODbL has share-alike obligations._

---

## C. Ingredient substitution data

| Dataset | Contains | Access | URL |
|---|---|---|---|
| **GISMo / Recipe1M-Subs** (Facebook Research) | **Ranked substitution pairs** + splits + GNN baseline over an ingredient graph — the one real open substitution benchmark | ✅ code MIT-style; pairs usually obtainable without gated Recipe1M images | https://github.com/facebookresearch/gismo · [paper](https://arxiv.org/abs/2302.07960) |
| **Spoonacular API** | `/food/ingredients/{id}/substitutes` + parse/nutrition/cost | ⚠️ freemium API (free quota; no bulk export; caching limited) | https://spoonacular.com/food-api/docs |
| **Edamam API** | Strong ingredient parsing + nutrition; _no first-class substitution endpoint_ | ⚠️ freemium; attribution required; caching prohibited | https://developer.edamam.com/ |
| **TASTEset** (see §D) | `POSSIBLE_SUBSTITUTE` entity tag — bonus substitution mentions | ✅ GitHub | https://github.com/taisti/TASTEset |

**Pick:** **GISMo** as candidate generator (aligns with the FlavorGraph plan). _Its pairs are flavor/recipe-driven, **not** eco-aware — we supply the green ranking._ Keep Spoonacular only as a live-demo fallback, not core data.

---

## D. Ingredient name normalization / NER (free-text → canonical ingredient)

| Dataset / tool | Contains | Access | URL |
|---|---|---|---|
| **`ingredient-parser-nlp`** (strangetom) | Parses NAME / QTY / UNIT / PREPARATION / COMMENT; ships trained model; modern, maintained | ✅ MIT, on PyPI | https://github.com/strangetom/ingredient-parser |
| **NYT `ingredient-phrase-tagger`** | ~178k human-tagged phrases (NAME/QTY/UNIT/COMMENT, BIO tags) | ✅ Apache-2.0; HF mirror | https://github.com/nytimes/ingredient-phrase-tagger |
| **TASTEset / TASTEset-2.0** (taisti) | ~1k recipes, **15 entity types** incl. PROCESS, DIET, POSSIBLE_SUBSTITUTE | ✅ free on GitHub (IEEE copy is gated — use GitHub) | https://github.com/taisti/TASTEset |

**Pick:** **`ingredient-parser-nlp`** (`pip install`, works today), backed by the NYT tagged dataset. _English-only; still need a canonical-ID mapping step after parsing._

---

## E. Environmental impact data (the app's core)

**Dimension coverage reality:** GHG / land / water are **well covered**. Eutrophication (fertilizer-runoff proxy) is **moderately covered** (Agribalyse, Poore & Nemecek, grey-water footprint). **Pesticides are essentially NOT available per-ingredient** — only kg-active-ingredient/hectare/crop, which won't map to a recipe ingredient.

| Tier | Dataset | Dimensions | Granularity / access | URL |
|---|---|---|---|---|
| **Start here** | **Poore & Nemecek 2018** (via Our World in Data) | GHG, land, water, **eutrophication**, scarcity-weighted water | ~40 food classes, global avg. ✅ **CC-BY, one CSV** | https://ourworldindata.org/environmental-impacts-of-food |
| Granularity | **SU-EATABLE LIFE** (Sci. Data 2021) | Carbon + water only | ~300 items. ✅ free figshare | https://www.nature.com/articles/s41597-021-00909-8 |
| Multi-indicator | **Agribalyse** (ADEME) | GHG, land, water, **eutrophication** + ~14 PEF indicators | ~2,500 products, France. ✅ free CSVs (ecoinvent license only if embedded in LCA software) | https://doc.agribalyse.fr/documentation-en/agribalyse-data/data-access |
| Carbon / retail | **CONCITO Big Climate Database** | GHG only | ~500 retail foods, EU. ✅ free CSV | https://denstoreklimadatabase.dk/en |
| Water | **Mekonnen & Hoekstra** (Water Footprint Network) | Green / blue / **grey** water | Per-kg per-country. ✅ free XLS. **Grey water = best open fertilizer/pesticide-runoff proxy** | https://www.waterfootprint.org |
| Authoritative | **HESTIA** (Oxford) + **WRAP FEID** | GHG, land, water stress, eutrophication | Per-product, regional. ⚠️ open for research, attribution; commercial needs license; API not bulk CSV | https://www.hestia.earth · https://www.wrap.ngo |
| Closest concept | **Clark et al. 2022** (PNAS) | GHG, land, water stress, eutrophication | ~57k products (impact-from-ingredient-list method). ⚠️ open version anonymized | https://www.pnas.org/doi/full/10.1073/pnas.2120584119 |
| Context only | **FAOSTAT Emissions** | GHG | National activity-level (wrong granularity for swaps). ✅ free | https://www.fao.org/faostat |
| Derived score | **Open Food Facts Eco-Score / Green-Score** | A–E composite | 750k+ products. ✅ ODbL. _Don't double-count — partly built on Agribalyse_ | https://world.openfoodfacts.org/data |
| Pesticides | **PEST-CHEMGRIDS** (Sci. Data 2019) | Pesticides | 95 active ingr. × ~10 crops, **kg/ha/yr gridded** — NOT per-kg-of-food | https://www.nature.com/articles/s41597-019-0169-4 |
| Messaging only | **EWG Meat Eater's Guide** (2011) | Carbon (~20 proteins) | Dated, no clean download | https://www.ewg.org/meateatersguide |

**Picks:** **Poore & Nemecek/OWID** (start — multi-dimensional, zero friction) → add **Agribalyse** for proper eutrophication + granularity → **Mekonnen & Hoekstra** if you want explicit blue/green/grey water.

---

## F. Cost & nutrition / health

| Dataset | Contains | Access | URL |
|---|---|---|---|
| **USDA National Nutrient DB (SR)** — _used for nutrition_ | kcal / protein / fibre per 100g, ~8.6k foods | ✅ free, via Kaggle (`haithemhermessi/usda-national-nutrient-database`) | https://fdc.nal.usda.gov/ |
| **USDA FoodData Central API** | Live nutrient lookup | ⚠️ `DEMO_KEY` works but hourly cap is very low; personal key for volume | https://fdc.nal.usda.gov/api-key-signup/ |
| **USDA ERS + US BLS average retail price** — _used for cost_ | USD/kg national-average retail (produce = ERS; meat/dairy/grains = BLS Average Price Data) | ✅ free, published tables (compiled, ~2024) | https://www.bls.gov/cpi/data.htm |
| **USDA ERS Purchase-to-Plate** | Price per ingredient (FNDDS-keyed) | ✅ free but heavy Excel mapping | https://www.ers.usda.gov/data-products/purchase-to-plate |

**In the build:** nutrition comes from the USDA SR table (`build/05_fetch_usda_nutrition.py`, one match per impact class); cost is a compiled USD/kg table from USDA ERS + BLS averages (`build/refdata.py`). Both drive the **cost** and **health** co-benefits behind the Equitable score (see [PLAN.md §5](PLAN.md)). _Note: the FDC API `DEMO_KEY` is rate-limited too aggressively for a full pull, hence the SR table route._

---

## Recommended minimal stack

The smallest set that covers all data needs + every judging pillar, with mostly zero-friction open licenses:

| Need | Dataset |
|---|---|
| Cuisine labels | **What's Cooking (Yummly)** |
| Ingredient categories | **FlavorDB2 + Open Food Facts taxonomy** |
| Substitution candidates | **GISMo** |
| Free-text normalization | **`ingredient-parser-nlp`** |
| Environmental impact | **Poore & Nemecek / OWID** |
| Cost + health | **USDA Purchase-to-Plate + FoodData Central** |
| Flavor-fit | **FlavorGraph** (Apache-2.0, ~10MB embeddings) |

---

## Cross-cutting caveats (state these for the judges)

1. **Pesticides have no clean per-ingredient dataset.** Omit, use an organic/conventional flag, or surface grey-water footprint as a runoff proxy. Lead with GHG + land + water; treat fertilizer via eutrophication. Transparency here *helps* the score.
2. **Most values are global/national averages.** Poore & Nemecek's own finding: producer-to-producer variance often exceeds the difference between foods. **Show ranges, not false-precision single numbers** — this also strengthens the Universality story (Rio ≠ Hong Kong sourcing).
3. **Recipe corpora are US/Western-skewed.** Cuisine coverage outside Europe/N. America is thinner and tags are noisy; flag confidence accordingly.
4. **Don't double-count derived scores** (e.g. OFF Eco-Score is built partly on Agribalyse) with the raw datasets they're based on.
5. **The load-bearing engineering task is the join:** fine ingredient → canonical ID → emission class. Budget real time for it (see [PLAN.md §6](PLAN.md)).

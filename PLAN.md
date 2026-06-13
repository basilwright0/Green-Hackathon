# Green Recipe Swap — Project Plan

> A recipe app that parses any recipe and suggests **greener, culturally-appropriate, flavor-compatible** ingredient swaps — while showing the user what they *gain* (lower environmental footprint, lower cost, better nutrition).

_Last updated: 2026-06-13_

---

## 1. The problem & the pitch

Food is one of the largest levers an individual has on the environment, but people don't know which ingredients matter or what to use instead — and generic "eat less meat" advice ignores cost, culture, and whether the swap even works in the dish.

**Our app:** paste or photograph a recipe → we identify the high-impact ingredients → we suggest substitutions that (a) keep the dish coherent, (b) fit the user's cuisine, and (c) lower the environmental footprint — and we show the **co-benefits** (cheaper, healthier) so the advice serves the user, not just the planet.

One-line pitch: **"See the greener version of any recipe — and what you save by cooking it."**

---

## 2. Judging criteria → design decisions

The rubric is four equal pillars (25% each), tiebreak order **Equitable → Scalability → People's Choice**. Every design decision below is chosen to earn points on a specific pillar.

| Pillar | Risk | How the design wins it |
|---|---|---|
| **Equitable** _(first tiebreak — invest most)_ | A footprint app can feel preachy / extractive. | Reframe from "replace your ingredients" to **"here's what you gain."** Show **cost savings + health** alongside the green benefit. Respect cultural foods (offer options, never a guilt score). Be non-extractive ourselves: **free, works offline, no personal-data harvesting.** |
| **Scalability** _(second tiebreak)_ | — (low risk) | Core is a **precomputed lookup + nearest-neighbor** over small data (FlavorGraph embeddings = 10MB). No heavy infra; scales far past 10k users. Recipe parsing is the only compute and it's cheap/cacheable. |
| **Universality** | Footprint data + recipe corpora are global averages and **Western-biased**. | Add a **cuisine layer** so swaps stay in-cuisine (works in Hong Kong *and* Rio). Show **ranges, not false-precision single numbers**, because impact varies by region/producer. Plan for multilingual + low-bandwidth. |
| **User-Friendly** | Charts overwhelm casual users. | One screen: paste recipe → **greener version side-by-side**. Lead with a plain verdict ("swap beef → lentils: ~90% less water, ~£2 cheaper"); data is optional detail. |

---

## 3. Core concept: the substitution engine

For each high-impact ingredient in a parsed recipe, a candidate swap must pass a **filter stack**, then is ranked:

1. **Same functional role** _(hard filter)_ — protein→protein, leafy-green→leafy-green, acid→acid. Keeps the dish coherent. _Source: FlavorDB2 categories / Open Food Facts taxonomy._
2. **Cuisine fit** _(hard filter)_ — candidate must be common in the user's selected cuisine. **This is what delivers cultural relevance** — FlavorGraph alone does not. _Source: cuisine-frequency computed from What's Cooking / RecipeDB / Food.com._
3. **Flavor-fit** _(re-ranker)_ — FlavorGraph cosine similarity, so the swap actually tastes right in the dish.
4. **Lower environmental footprint** _(ranker)_ — the green payload. _Source: Poore & Nemecek / OWID._
5. **Cheaper + healthier** _(ranker / co-benefit)_ — the reciprocal benefit that drives the Equitable score. _Source: USDA Purchase-to-Plate + FoodData Central._

> **Key principle:** FlavorGraph is **one of five signals, not the whole engine.** It supplies flavor-fit, not cultural fit and not green ranking. Framing it this way is also more defensible to a skeptical judge.

**Prior art to build on:** [GISMo](https://github.com/facebookresearch/gismo) (Facebook Research, "Learning to Substitute Ingredients") is an open substitution benchmark built with a GNN over an ingredient graph — i.e. someone already built the substitution-prediction core. We reuse it as a **candidate generator** and add our cuisine + eco + cost ranking on top.

---

## 4. Architecture

```
                ┌─────────────────────────────────────────────┐
   Recipe text  │  1. INGREDIENT NORMALIZATION                 │
   / photo  ───▶│  free-text → (name, qty, unit)               │
                │  ingredient-parser-nlp → canonical ingredient│
                │  ID (USDA FDC + Open Food Facts taxonomy)     │
                └───────────────────────┬─────────────────────┘
                                        │ canonical ingredient IDs
                                        ▼
                ┌─────────────────────────────────────────────┐
                │  2. SUBSTITUTION ENGINE (the filter stack)   │
                │  role filter → cuisine filter →              │
                │  FlavorGraph flavor re-rank →                │
                │  footprint + cost + health ranking          │
                └───────────────────────┬─────────────────────┘
                                        │ ranked swaps + deltas
                                        ▼
                ┌─────────────────────────────────────────────┐
                │  3. UI — "greener version" side-by-side      │
                │  plain verdict + optional detail + ranges    │
                └─────────────────────────────────────────────┘
```

**Data layer (all precomputed, all small):**
- Canonical ingredient table (the join spine — see §6)
- FlavorGraph embeddings (300-dim, ~10MB pickle, Apache-2.0)
- Cuisine-frequency vectors (computed once from recipe corpora)
- Environmental impact table (Poore & Nemecek classes)
- Cost + nutrition columns (USDA)

---

## 5. The reframe that wins Equitable

The original idea ("recommend alternatives / swap this out") is one-directional and risks reading as finger-wagging. The reframe:

- **Lead with what the user gains** — environment **and** cost **and** health, with the user in control.
- **Cost savings are the headline co-benefit** — greener swaps are very often cheaper (beans vs beef), which makes the app *serve* the user.
- **Respect, don't shame** — present options and trade-offs; never a guilt score; let users keep culturally central foods.
- **Don't be extractive ourselves** — free, offline-capable, no personal-data harvesting. That is "reciprocal" in the literal data sense too.

---

## 6. The one hard problem: ingredient name reconciliation

Every dataset names ingredients differently ("scallion" vs "green onion" vs "spring onion"; Poore & Nemecek has ~40 classes, recipes have thousands). **The credibility of the whole app lives in this join: fine ingredient → canonical ID → emission class.**

- **Canonical spine:** USDA FoodData Central + Open Food Facts taxonomy.
- **Free-text parsing:** `ingredient-parser-nlp` (MIT, `pip install`).
- **Mapping up to impact classes:** a hand-checked table from canonical IDs → the ~40 Poore & Nemecek classes.

This is unglamorous but it is where most real engineering time should go. It is also the part hardest to fake in a demo.

---

## 7. Honest limitations (state these — transparency scores well)

- **Pesticides:** no clean per-ingredient dataset exists (only kg/hectare/crop). We **omit it or use a proxy** (organic/conventional flag, or grey-water footprint as a runoff proxy). Lead with GHG + land + water (well-covered) and treat fertilizer via **eutrophication**.
- **Global averages:** most impact values are global/national averages; Poore & Nemecek's own headline is that producer-to-producer variance often exceeds the difference between foods. **We show ranges, not false-precision single numbers.**
- **Western-biased recipe data:** corpora skew US/European, so cuisine coverage outside Europe/N. America is thinner. We flag confidence accordingly.

---

## 8. Build plan (phased)

**Phase 0 — Data spine ✅ DONE — full spec + status in [DATASET_BUILD.md](DATASET_BUILD.md)**
- [x] Canonical ingredient table built (839 ingredients) from What's Cooking + FlavorGraph categories
- [x] Attached: category, cuisine-frequency, Poore & Nemecek impact (GHG/land/water/eutrophication); cost/nutrition as illustrative placeholders
- [x] Mapping → 38 Poore & Nemecek classes (curated rules in `build/refdata.py`)
- [x] Precomputed substitutes + flavor similarity; serialized to 44 KB gzipped JSON; 22/22 tests pass
- [x] Real **FlavorGraph flavor-fit** wired in (from the Apache-2.0 graph CSVs, not the pickle) + UI sort toggle
- [x] Real **USDA nutrition** (SR, per 100g) + real **USDA-ERS/BLS cost** (USD/kg), surfaced in the UI
- [x] Broadened **non-Western coverage** → 88–96% per cuisine (non-Western now best-covered)
- [ ] _Follow-ups:_ region-specific impact factors; second link-import site; photo/OCR input

**Phase 1 — Substitution engine**
- [ ] Wire ingredient parser (`ingredient-parser-nlp`)
- [ ] Implement filter stack (role → cuisine → flavor → footprint/cost/health)
- [ ] Optional: integrate GISMo candidate generation

**Phase 2 — UI / demo ✅ DONE (see [web/](web/README.md))**
- [x] Paste-a-recipe input + link import (AllRecipes, best-effort via CORS proxy)
- [x] Per-ingredient scores across all 4 categories with Low/High ranking
- [x] Click an ingredient → expand greener alternatives, ordered most eco-friendly first
- [x] Cuisine selector (tags cuisine-appropriate swaps)
- [x] Verified live in-browser (Playwright): example recipe → beef → 6 ranked swaps
- [x] **Quantity-aware totals** — whole-recipe footprint + greenest-swap saving + per-serving (Servings input)
- [ ] _Stretch:_ photo/OCR input

**Phase 3 — Polish for judging**
- [ ] Cost + health co-benefits surfaced prominently (Equitable)
- [ ] Range display + region note (Universality)
- [ ] Offline / no-login story (Equitable + Scalability)

---

## 9. Suggested tech stack

Keep it lightweight — 10k users is trivial for a lookup app.

- **Data:** static files (CSV/parquet + FlavorGraph pickle) loaded into memory or a small SQLite/embedded store. No big DB needed.
- **Architecture: client-side only ✅ (decided).** All data + logic run in the browser — no server. This maximizes the **Equitable** story (offline-capable, no personal-data harvesting, no login) and the **Scalability** story (no server cost, scales infinitely via static hosting/CDN).
- **Frontend:** simple responsive web app (works on any device, any age).
- **Data:** ship the small static files (impact table, FlavorGraph embeddings, cuisine vectors) as bundled assets loaded into the browser.
- **Parsing:** since there's no backend, ingredient parsing must run client-side — use a JS/WASM parser, a precomputed lookup, or a lightweight in-browser model. _(The Python `ingredient-parser-nlp` is reference/offline tooling for building the data spine, not a runtime dependency.)_

---

## 10. Open questions / decisions

- [x] ~~Client-side-only vs thin backend?~~ **Decided: client-side only** (see §9) — strengthens Equitable + Scalability.
- [ ] Client-side parsing approach: JS/WASM parser vs precomputed lookup vs in-browser model?
- [ ] Which cuisines do we cover in the demo? (pick a globally-diverse set, not just Western)
- [ ] Photo/OCR input — MVP or stretch?
- [ ] How prominently to show pesticide/fertilizer given data limits?
- [ ] Do we integrate GISMo, or implement the filter stack from scratch?

See [DATASETS.md](DATASETS.md) for all data sources by category.

"""
Stage 1-2: build a frequency-ranked, per-cuisine candidate vocabulary.

Pipeline (see DATASET_BUILD.md):
  1. Download a cuisine-labelled recipe corpus (Kaggle "What's Cooking").
  2. Normalise each ingredient string -> a canonical name (via ingredient-parser-nlp).
  3. Count global + per-cuisine document frequency.
  4. Build a STRATIFIED vocabulary = union of top-N ingredients PER CUISINE
     (so non-Western staples are not crowded out -> Universality).
  5. Write candidate-vocabulary artifacts + a per-cuisine coverage scorecard.

Run:  .venv\\Scripts\\python.exe build\\01_build_vocabulary.py
"""
from __future__ import annotations
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from tqdm import tqdm

# --- config -----------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "whats_cooking"
PROC_DIR = ROOT / "data" / "processed"
KAGGLE_REF = "chitrangadajuneja/whats-cooking-dataset"
TOP_N_PER_CUISINE = 120   # how many top ingredients to take from each cuisine
NORM_CACHE = PROC_DIR / "name_normalization.json"


def download_corpus() -> Path:
    train = RAW_DIR / "train.json"
    if train.exists():
        print(f"[1/5] corpus already present: {train}")
        return train
    print(f"[1/5] downloading {KAGGLE_REF} ...")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi(); api.authenticate()
    api.dataset_download_files(KAGGLE_REF, path=str(RAW_DIR), unzip=True)
    if not train.exists():
        sys.exit(f"ERROR: {train} not found after download. Got: {list(RAW_DIR.iterdir())}")
    return train


def load_recipes(train_path: Path) -> list[dict]:
    with open(train_path, encoding="utf-8") as fh:
        data = json.load(fh)
    print(f"[2/5] loaded {len(data):,} recipes, {len({r['cuisine'] for r in data})} cuisines")
    return data


def build_normaliser(unique_raw: list[str]) -> dict[str, str]:
    """Map each raw ingredient string -> normalised canonical name."""
    if NORM_CACHE.exists():
        cache = json.loads(NORM_CACHE.read_text(encoding="utf-8"))
        if set(cache) >= set(unique_raw):
            print(f"[3/5] using cached normalisation ({len(cache):,} entries)")
            return cache
    print(f"[3/5] parsing {len(unique_raw):,} unique ingredient strings ...")
    from ingredient_parser import parse_ingredient
    mapping: dict[str, str] = {}
    for raw in tqdm(unique_raw, unit="ing"):
        norm = raw.strip().lower()
        try:
            parsed = parse_ingredient(raw)
            if parsed.name:
                norm = parsed.name[0].text.strip().lower()
        except Exception:
            pass  # fall back to the lowercased raw string
        mapping[raw] = norm
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    NORM_CACHE.write_text(json.dumps(mapping, ensure_ascii=False, indent=0), encoding="utf-8")
    return mapping


def count_frequencies(recipes: list[dict], norm: dict[str, str]):
    """Document frequency = number of recipes a normalised ingredient appears in."""
    global_df = Counter()
    per_cuisine_df = defaultdict(Counter)
    cuisine_totals = Counter()
    for r in recipes:
        cuisine = r["cuisine"]
        cuisine_totals[cuisine] += 1
        seen = {norm[i] for i in r["ingredients"]}
        for name in seen:
            global_df[name] += 1
            per_cuisine_df[cuisine][name] += 1
    return global_df, per_cuisine_df, cuisine_totals


def build_stratified_vocab(per_cuisine_df, top_n):
    """Union of the top-N ingredients in EACH cuisine."""
    vocab = set()
    top_in = defaultdict(list)
    for cuisine, counter in per_cuisine_df.items():
        for name, _ in counter.most_common(top_n):
            vocab.add(name)
            top_in[name].append(cuisine)
    return vocab, top_in


def write_outputs(vocab, top_in, global_df, per_cuisine_df, cuisine_totals):
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    import csv

    # 1) candidate vocabulary
    vocab_path = PROC_DIR / "vocabulary_candidates.csv"
    rows = sorted(vocab, key=lambda n: global_df[n], reverse=True)
    with open(vocab_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["normalized_name", "global_doc_freq", "n_cuisines_top", "top_cuisines"])
        for name in rows:
            w.writerow([name, global_df[name], len(top_in[name]),
                        ";".join(sorted(top_in[name]))])

    # 2) long-format per-cuisine frequency (only for vocab ingredients)
    freq_path = PROC_DIR / "cuisine_ingredient_freq.csv"
    with open(freq_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["cuisine", "normalized_name", "doc_freq", "share_of_cuisine"])
        for cuisine, counter in per_cuisine_df.items():
            total = cuisine_totals[cuisine]
            for name, cnt in counter.items():
                if name in vocab:
                    w.writerow([cuisine, name, cnt, round(cnt / total, 4)])

    # 3) per-cuisine coverage scorecard: what % of ingredient mentions in each
    #    cuisine are covered by the stratified vocabulary (Universality check).
    score_path = PROC_DIR / "cuisine_coverage_scorecard.csv"
    with open(score_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["cuisine", "recipes", "mention_coverage_pct"])
        scorecard = []
        for cuisine, counter in per_cuisine_df.items():
            total_mentions = sum(counter.values())
            covered = sum(c for n, c in counter.items() if n in vocab)
            pct = round(100 * covered / total_mentions, 1) if total_mentions else 0.0
            scorecard.append((cuisine, cuisine_totals[cuisine], pct))
        for row in sorted(scorecard, key=lambda x: x[2]):
            w.writerow(row)
    return vocab_path, freq_path, score_path, scorecard


def main():
    train_path = download_corpus()
    recipes = load_recipes(train_path)
    unique_raw = sorted({i for r in recipes for i in r["ingredients"]})
    norm = build_normaliser(unique_raw)

    print("[4/5] counting frequencies ...")
    global_df, per_cuisine_df, cuisine_totals = count_frequencies(recipes, norm)
    vocab, top_in = build_stratified_vocab(per_cuisine_df, TOP_N_PER_CUISINE)

    print("[5/5] writing outputs ...")
    vocab_path, freq_path, score_path, scorecard = write_outputs(
        vocab, top_in, global_df, per_cuisine_df, cuisine_totals)

    print("\n=== SUMMARY ===")
    print(f"recipes:                 {len(recipes):,}")
    print(f"cuisines:                {len(cuisine_totals)}")
    print(f"unique raw ingredients:  {len(unique_raw):,}")
    print(f"unique normalised names: {len(set(norm.values())):,}")
    print(f"stratified vocab size:   {len(vocab):,}  (top {TOP_N_PER_CUISINE}/cuisine, unioned)")
    print("\nper-cuisine mention coverage (lowest first):")
    for cuisine, n, pct in sorted(scorecard, key=lambda x: x[2])[:8]:
        print(f"  {cuisine:14} {pct:5.1f}%   ({n:,} recipes)")
    print("\nwrote:")
    for p in (vocab_path, freq_path, score_path):
        print("  ", p.relative_to(ROOT))


if __name__ == "__main__":
    main()

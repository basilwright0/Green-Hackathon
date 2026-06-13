"""
Stage 5b: export the built dataset as a JS file the browser can load without fetch().
Wrapping it as `window.GREEN_DATASET = {...}` means the site works even when opened
directly (file://) — no server, no CORS — which suits the client-side-only design.

Run:  .venv\\Scripts\\python.exe build\\04_export_web.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = ROOT / "data" / "dist" / "green_recipe_dataset.json"
dest = ROOT / "web" / "dataset.js"
dest.parent.mkdir(parents=True, exist_ok=True)

payload = src.read_text(encoding="utf-8")
dest.write_text(f"window.GREEN_DATASET = {payload};\n", encoding="utf-8")
print(f"wrote {dest.relative_to(ROOT)}  ({dest.stat().st_size/1024:.0f} KB)")

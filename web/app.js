/* Verdant — client-side recipe evaluator. Zero dependencies. */
(function () {
  "use strict";
  const DATA = window.GREEN_DATASET;
  const ING = DATA.ingredients;
  const ALIAS = DATA.aliases;

  const METRICS = [
    { key: "ghg",     label: "Climate", unit: "kg CO₂e/kg" },
    { key: "land",    label: "Land",    unit: "m²/kg" },
    { key: "water",   label: "Water",   unit: "L/kg" },
    { key: "eutroph", label: "Nutrient runoff", unit: "g PO₄e/kg" },
  ];

  // per-metric maxima (for relative bars / ranking)
  const MAX = {};
  METRICS.forEach(m => { MAX[m.key] = 0; });
  Object.values(ING).forEach(v => {
    if (v.impact) METRICS.forEach(m => { MAX[m.key] = Math.max(MAX[m.key], v.impact[m.key]); });
  });

  // ui state
  let sortMode = "green";            // "green" | "fit"
  const openIds = new Set();         // expanded ingredient ids (persist across re-sort)
  let lastDisplay = null, lastCuisine = "";
  const FIT_FULL = 0.7;              // cosine value that fills the flavour-match bar

  // ---- ingredient matching ----------------------------------------------
  const UNITS = new Set(["cup","cups","tablespoon","tablespoons","tbsp","tbsps","teaspoon",
    "teaspoons","tsp","tsps","g","gram","grams","kg","oz","ounce","ounces","lb","lbs","pound",
    "pounds","ml","l","liter","litre","liters","litres","pinch","pinches","clove","cloves","can",
    "cans","package","packages","pkg","slice","slices","stick","sticks","quart","quarts","pint",
    "pints","dash","dashes","handful","piece","pieces","bunch","bunches","sprig","sprigs","head",
    "heads","jar","jars","tin","tins","fl"]);
  const QUALIFIERS = new Set(["fresh","dried","ground","whole","large","small","medium","extra",
    "virgin","unsalted","salted","kosher","sea","table","low","fat","lowfat","nonfat","reduced",
    "free","light","lite","raw","cooked","frozen","canned","jarred","boneless","skinless","lean",
    "all","purpose","plain","ripe","organic","fine","finely","coarse","crushed","minced","chopped",
    "sliced","shredded","grated","diced","peeled","seedless","pitted","halves","package","pure",
    "natural","prepared","instant","quick","old","fashioned","warm","cold","hot","boiling","soft",
    "hard","firm","smooth","creamy","thick","thin","good","quality","best","of","to","taste",
    "for","and","or","into","cut","optional","approximately","about","approx","plus","more","such",
    "as","needed","room","temperature","skin","on","off","bone","in","thinly","roughly","freshly"]);
  const PLURAL_KEEP = new Set(["molasses","couscous","hummus","asparagus","watercress"]);

  function singularLast(toks) {
    if (!toks.length) return toks;
    const out = toks.slice();
    let w = out[out.length - 1];
    if (PLURAL_KEEP.has(w) || w.length <= 3) return out;
    if (w.endsWith("ies")) w = w.slice(0, -3) + "y";
    else if (w.endsWith("oes")) w = w.slice(0, -2);
    else if (w.endsWith("s") && !w.endsWith("ss")) w = w.slice(0, -1);
    out[out.length - 1] = w;
    return out;
  }
  function cleanTokens(line) {
    let s = line.toLowerCase();
    s = s.replace(/\([^)]*\)/g, " ");
    s = s.replace(/[¼½¾⅓⅔⅛⅜⅝⅞⅕⅖⅗⅘⅙]/g, " ");
    s = s.replace(/[0-9]+([.,/][0-9]+)?/g, " ");
    s = s.replace(/[^a-z\s-]/g, " ");
    return s.split(/[\s\-]+/).filter(Boolean).filter(t => !UNITS.has(t) && !QUALIFIERS.has(t));
  }
  function matchIngredient(line) {
    const toks = cleanTokens(line);
    if (!toks.length) return null;
    const tryPhrase = (arr) => {
      const p = arr.join(" ");
      if (ALIAS[p]) return ALIAS[p];
      const sp = singularLast(arr).join(" ");
      if (ALIAS[sp]) return ALIAS[sp];
      return null;
    };
    let hit = tryPhrase(toks);
    if (hit) return hit;
    const n = toks.length;
    for (let len = n; len >= 1; len--) {
      for (let i = 0; i + len <= n; i++) {
        hit = tryPhrase(toks.slice(i, i + len));
        if (hit) return hit;
      }
    }
    return null;
  }

  // ---- quantity parsing (grams) -----------------------------------------
  const FRAC = { "½": .5, "¼": .25, "¾": .75, "⅓": 1/3, "⅔": 2/3, "⅛": .125,
    "⅜": .375, "⅝": .625, "⅞": .875, "⅕": .2, "⅖": .4, "⅗": .6, "⅘": .8, "⅙": 1/6 };
  const UNIT_G = { g:1, gram:1, grams:1, gr:1, kg:1000, kilogram:1000, kilograms:1000,
    oz:28.35, ounce:28.35, ounces:28.35, lb:453.6, lbs:453.6, pound:453.6, pounds:453.6,
    ml:1, milliliter:1, milliliters:1, l:1000, liter:1000, litre:1000, liters:1000, litres:1000,
    cup:240, cups:240, tbsp:15, tablespoon:15, tablespoons:15, tsp:5, teaspoon:5, teaspoons:5,
    clove:5, cloves:5, can:400, cans:400, tin:400, tins:400, slice:30, slices:30,
    stick:113, sticks:113, pinch:.5, handful:30, bunch:100, sprig:3 };
  const DEFAULT_ITEM_G = 100;  // a counted item with no unit (rough)

  function parseQty(line) {
    let s = line.toLowerCase().replace(/\([^)]*\)/g, " ").trim();
    s = s.replace(/(\d+)\s*([½¼¾⅓⅔⅛⅜⅝⅞⅕⅖⅗⅘⅙])/g, (_, i, f) => (parseInt(i) + FRAC[f]).toString());
    s = s.replace(/([½¼¾⅓⅔⅛⅜⅝⅞⅕⅖⅗⅘⅙])/g, (_, f) => FRAC[f].toString());
    let qty = null, rest = s, m;
    if ((m = s.match(/^\s*(\d+)\s+(\d+)\/(\d+)\s*(.*)$/))) { qty = +m[1] + +m[2] / +m[3]; rest = m[4]; }
    else if ((m = s.match(/^\s*(\d+)\/(\d+)\s*(.*)$/))) { qty = +m[1] / +m[2]; rest = m[3]; }
    else if ((m = s.match(/^\s*(\d+(?:\.\d+)?)\s*(.*)$/))) { qty = parseFloat(m[1]); rest = m[2]; }
    if (qty == null) return null;
    const toks = rest.split(/[\s,]+/).filter(Boolean);
    for (let i = 0; i < Math.min(toks.length, 2); i++) {
      const u = toks[i].replace(/\.$/, "");
      if (UNIT_G[u] != null) return qty * UNIT_G[u];
    }
    return qty * DEFAULT_ITEM_G;  // counted item, no unit
  }

  function fmtKg(v) { return v >= 10 ? Math.round(v).toLocaleString() : v.toFixed(1); }

  // ---- rendering ---------------------------------------------------------
  function level(key, val) {
    const r = MAX[key] ? val / MAX[key] : 0;
    if (r >= 0.20) return "high";
    if (r >= 0.05) return "med";
    return "low";
  }
  function barWidth(key, val) {
    const r = MAX[key] ? val / MAX[key] : 0;
    return Math.max(3, Math.min(100, Math.round(Math.pow(r, 0.45) * 100)));
  }
  function fmt(v) {
    if (v >= 1000) return Math.round(v).toLocaleString();
    if (v >= 100) return Math.round(v);
    if (v >= 10) return v.toFixed(1);
    return v.toFixed(2);
  }
  function pretty(s) { return s.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase()); }
  function nutriCostLine(item) {
    const p = [];
    if (item.nutrition) {
      if (item.nutrition.protein_g != null) p.push(`${Math.round(item.nutrition.protein_g)}g protein`);
      if (item.nutrition.kcal != null) p.push(`${Math.round(item.nutrition.kcal)} kcal`);
    }
    if (item.cost_usd_per_kg != null) p.push(`~$${item.cost_usd_per_kg}/kg`);
    return p.join(" · ");
  }

  function metricsHtml(impact) {
    return `<div class="metrics">` + METRICS.map(m => {
      const v = impact[m.key], lv = level(m.key, v);
      return `<div class="metric">
        <div class="mlabel"><span>${m.label}</span><span class="mval">${fmt(v)}</span></div>
        <div class="bar lvl-${lv}"><span style="width:${barWidth(m.key, v)}%"></span></div>
        <div class="mlabel" style="margin-top:2px"><span>${m.unit}</span><span>${lv.toUpperCase()}</span></div>
      </div>`;
    }).join("") + `</div>`;
  }

  function subsHtml(item, cuisine) {
    const subs = (item.substitutes || []).slice().sort((a, b) =>
      sortMode === "fit"
        ? (b.fit - a.fit) || (b.composite_pct - a.composite_pct)
        : (b.composite_pct - a.composite_pct) || (b.fit - a.fit));
    if (!subs.length) {
      if (item.low_impact) return `<div class="no-swap">✅ Already a low-impact choice — no swap needed.</div>`;
      return `<div class="no-swap">No greener same-type alternative in our data yet (we only suggest swaps where they make culinary sense).</div>`;
    }
    let rows = subs.map((s, i) => {
      const deltas = [["Climate", s.ghg_pct], ["Land", s.land_pct], ["Water", s.water_pct], ["Runoff", s.eutroph_pct]]
        .filter(d => d[1] != null && d[1] > 0)
        .map(d => `<span>${d[0]} <b>−${Math.round(d[1])}%</b></span>`).join("");
      const matchPct = Math.max(4, Math.min(100, Math.round((s.fit / FIT_FULL) * 100)));
      const matchTitle = s.fit_src === "flavorgraph" ? "FlavorGraph flavour compatibility" : "estimated from recipe co-occurrence";
      const nc = nutriCostLine(ING[s.id] || {});
      const tags = [];
      if (cuisine && (s.cuisines || []).includes(cuisine))
        tags.push(`<span class="tag cuisine">common in ${pretty(cuisine)}</span>`);
      if (item.cost_usd_per_kg && s.cost_usd_per_kg && s.cost_usd_per_kg < item.cost_usd_per_kg * 0.85)
        tags.push(`<span class="tag cost-down">💰 usually cheaper</span>`);
      return `<div class="sub">
        <div class="sub-name"><span class="rank">${i + 1}</span>${pretty(s.name)}</div>
        <div class="mid">
          <div class="deltas">${deltas || "lower overall impact"}</div>
          ${nc ? `<div class="submeta">${nc}</div>` : ""}
        </div>
        <div class="right">
          <div class="match" title="${matchTitle}">
            <div class="match-label"><span>flavour match</span><span>${matchPct}%</span></div>
            <div class="mbar"><span style="width:${matchPct}%"></span></div>
          </div>
          <div class="tags">${tags.join("")}</div>
        </div>
      </div>`;
    }).join("");
    const heading = sortMode === "fit"
      ? "Alternatives — ordered by FlavorGraph flavour match"
      : "Greener alternatives — ordered most eco-friendly first";
    return `<h4>${heading}</h4>${rows}`;
  }

  function ingredientCard(line, id, cuisine) {
    const item = id ? ING[id] : null;
    if (!item) {
      return `<div class="ing"><div class="ing-head nodata">
        <div class="ing-title"><span class="ing-name">${pretty(line.trim()).slice(0,60)}</span>
        <span class="badge nodata">no data</span></div></div></div>`;
    }
    const badges = [];
    if (item.low_impact) badges.push(`<span class="badge low">low impact ✅</span>`);
    else if (item.impact && level("ghg", item.impact.ghg) === "high") badges.push(`<span class="badge high">high impact</span>`);
    const nsub = (item.substitutes || []).length;
    if (nsub) badges.push(`<span class="badge swaps">${nsub} greener swap${nsub > 1 ? "s" : ""}</span>`);

    const isOpen = openIds.has(id);
    const head = `<div class="ing-head" role="button" tabindex="0" aria-expanded="${isOpen}">
      <div class="ing-title"><span class="ing-name">${pretty(item.name)}</span>${badges.join("")}</div>
      <span class="chevron">▾</span>
      ${item.impact ? metricsHtml(item.impact) : `<div style="grid-column:1/-1;color:var(--muted);font-size:.85rem">No environmental data for this ingredient.</div>`}
      ${nutriCostLine(item) ? `<div class="nutricost">${nutriCostLine(item)} <span class="src">· USDA</span></div>` : ""}
    </div>`;
    const body = `<div class="subs${isOpen ? "" : " hidden"}">${subsHtml(item, cuisine)}</div>`;
    return `<div class="ing${isOpen ? " open" : ""}" data-id="${id}">${head}${body}</div>`;
  }

  function summaryHtml(matched, cuisine, totals, servings) {
    const withImpact = matched.filter(m => m.item && m.item.impact);
    const withSwaps = matched.filter(m => m.item && m.item.substitutes && m.item.substitutes.length);
    let headline = "Here's the environmental breakdown of your recipe.";
    let topSwap = null, topIng = null;
    withImpact.forEach(m => { if (!topIng || m.item.impact.ghg > topIng.item.impact.ghg) topIng = m; });
    if (topIng && topIng.item.substitutes && topIng.item.substitutes.length) {
      topSwap = topIng.item.substitutes.slice().sort((a, b) => b.ghg_pct - a.ghg_pct)[0];
      headline = `<strong>${pretty(topIng.item.name)}</strong> is this recipe's biggest footprint — switching to <strong>${pretty(topSwap.name)}</strong> could cut about <strong>${Math.round(topSwap.ghg_pct)}%</strong> of its climate impact.`;
    }
    let footprint = "", recipeSavePct = null;
    if (totals && totals.anyQty) {
      const div = servings > 0 ? servings : 1, per = servings > 0;
      recipeSavePct = totals.now.ghg > 0 ? Math.round(100 * (totals.now.ghg - totals.swap.ghg) / totals.now.ghg) : 0;
      footprint = `<div class="footprint">
        <div class="fp-row">
          <span class="fp-lbl">This recipe${per ? " (per serving)" : ""}</span>
          <span class="fp-now">${fmtKg(totals.now.ghg / div)} kg CO₂e</span>
          <span class="fp-sub">${fmtKg(totals.now.water / div)} L water · ${fmtKg(totals.now.land / div)} m² land</span>
        </div>
        <div class="fp-row swap">
          <span class="fp-lbl">With the greenest swaps</span>
          <span class="fp-new">${fmtKg(totals.swap.ghg / div)} kg CO₂e</span>
          <span class="fp-save">−${recipeSavePct}%</span>
        </div>
      </div>`;
    }
    const savingTile = (totals && totals.anyQty)
      ? `<div class="stat"><span class="num">−${recipeSavePct}%</span><span class="lbl">whole-recipe CO₂e saving</span></div>`
      : (topSwap ? `<div class="stat"><span class="num">−${Math.round(topSwap.ghg_pct)}%</span><span class="lbl">biggest single saving</span></div>` : "");
    const stats = `<div class="stats">
      <div class="stat"><span class="num">${matched.filter(m => m.item).length}</span><span class="lbl">ingredients recognised</span></div>
      <div class="stat"><span class="num">${withSwaps.length}</span><span class="lbl">have greener swaps</span></div>
      ${savingTile}
    </div>`;
    return `<h2>Recipe analysis</h2><p class="headline">${headline}</p>${footprint}${stats}`;
  }

  // ---- orchestration ----------------------------------------------------
  function renderResults(scroll) {
    const display = lastDisplay, cuisine = lastCuisine;
    if (!display) return;
    const recognised = display.filter(m => m.item);
    if (!recognised.length) {
      document.getElementById("summary").innerHTML =
        `<h2>Hmm — no ingredients recognised</h2><p class="headline">Try pasting one ingredient per line (e.g. "500g beef mince").</p>`;
      document.getElementById("ingredient-list").innerHTML = "";
    } else {
      const servings = parseInt(document.getElementById("servings").value) || 0;
      const totals = computeTotals(recognised);
      document.getElementById("summary").innerHTML = summaryHtml(display, cuisine, totals, servings);
      document.getElementById("ingredient-list").innerHTML =
        display.map(m => ingredientCard(m.line, m.id, cuisine)).join("");
    }
    const anySubs = recognised.some(m => m.item.substitutes && m.item.substitutes.length);
    document.querySelector(".sort-bar").style.display = anySubs ? "" : "none";
    const unrec = display.filter(m => !m.item).length;
    document.getElementById("data-note").textContent = unrec
      ? `${unrec} line(s) weren't recognised and are shown as "no data".` : "";
    const results = document.getElementById("results");
    results.classList.remove("hidden");
    if (scroll) results.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function computeTotals(recognised) {
    const t = { now: { ghg: 0, land: 0, water: 0, eutroph: 0 },
                swap: { ghg: 0, land: 0, water: 0, eutroph: 0 }, anyQty: false, excluded: 0 };
    recognised.forEach(m => {
      const it = m.item;
      if (!it.impact) return;
      if (m.grams == null) { t.excluded++; return; }
      t.anyQty = true;
      const kg = m.grams / 1000;
      const best = (it.substitutes || []).slice().sort((a, b) => b.composite_pct - a.composite_pct)[0];
      const swapImp = (best && ING[best.id] && ING[best.id].impact) ? ING[best.id].impact : it.impact;
      METRICS.forEach(k => {
        t.now[k.key] += it.impact[k.key] * kg;
        t.swap[k.key] += (swapImp[k.key] != null ? swapImp[k.key] : it.impact[k.key]) * kg;
      });
    });
    return t;
  }

  function analyze(text) {
    const cuisine = document.getElementById("cuisine").value;
    const lines = text.split(/\n+/).map(l => l.trim()).filter(Boolean);
    const matched = lines.map(line => ({ line, id: matchIngredient(line), grams: parseQty(line) }))
      .map(m => ({ ...m, item: m.id ? ING[m.id] : null }));
    const seen = new Set();
    const display = [];
    matched.forEach(m => {
      if (m.id) { if (seen.has(m.id)) return; seen.add(m.id); }
      display.push(m);
    });
    lastDisplay = display; lastCuisine = cuisine; openIds.clear();
    renderResults(true);
  }
  document.getElementById("servings").addEventListener("input", () => { if (lastDisplay) renderResults(false); });

  function setSort(mode) {
    if (sortMode === mode) return;
    sortMode = mode;
    document.getElementById("sort-green").classList.toggle("active", mode === "green");
    document.getElementById("sort-fit").classList.toggle("active", mode === "fit");
    renderResults(false);
  }
  document.getElementById("sort-green").onclick = () => setSort("green");
  document.getElementById("sort-fit").onclick = () => setSort("fit");

  // expand/collapse (event delegation)
  document.addEventListener("click", e => {
    const head = e.target.closest(".ing-head:not(.nodata)");
    if (!head) return;
    const card = head.closest(".ing");
    const body = card.querySelector(".subs");
    const open = card.classList.toggle("open");
    const id = card.getAttribute("data-id");
    if (open) openIds.add(id); else openIds.delete(id);
    head.setAttribute("aria-expanded", open ? "true" : "false");
    if (body) body.classList.toggle("hidden", !open);
  });
  document.addEventListener("keydown", e => {
    if ((e.key === "Enter" || e.key === " ") && e.target.classList && e.target.classList.contains("ing-head")) {
      e.preventDefault(); e.target.click();
    }
  });

  // ---- link import ------------------------------------------------------
  async function fetchViaProxy(url) {
    const proxies = [
      u => `https://corsproxy.io/?url=${encodeURIComponent(u)}`,
      u => `https://api.allorigins.win/raw?url=${encodeURIComponent(u)}`,
    ];
    for (const p of proxies) {
      try {
        const r = await fetch(p(url));
        if (r.ok) { const t = await r.text(); if (t && t.length > 200) return t; }
      } catch (_) { /* try next */ }
    }
    throw new Error("fetch failed");
  }
  function extractIngredients(html) {
    const doc = new DOMParser().parseFromString(html, "text/html");
    const scripts = doc.querySelectorAll('script[type="application/ld+json"]');
    for (const sc of scripts) {
      let data;
      try { data = JSON.parse(sc.textContent); } catch (_) { continue; }
      const nodes = Array.isArray(data) ? data : (data["@graph"] || [data]);
      for (const node of nodes) {
        const t = node && node["@type"];
        const isRecipe = t === "Recipe" || (Array.isArray(t) && t.includes("Recipe"));
        if (isRecipe && Array.isArray(node.recipeIngredient) && node.recipeIngredient.length)
          return node.recipeIngredient;
      }
    }
    return null;
  }
  async function importFromLink() {
    const url = document.getElementById("recipe-url").value.trim();
    const btn = document.getElementById("btn-analyze");
    if (!url) return;
    if (!/allrecipes\.com/i.test(url)) {
      alert("This demo's link import supports AllRecipes.com. For other sites, paste the recipe instead.");
      return;
    }
    btn.textContent = "Importing…"; btn.disabled = true;
    try {
      const html = await fetchViaProxy(url);
      const ings = extractIngredients(html);
      if (!ings) throw new Error("no recipe found");
      document.getElementById("recipe-text").value = ings.join("\n");
      switchTab("paste");
      analyze(ings.join("\n"));
    } catch (err) {
      alert("Couldn't import that link from the browser (recipe sites often block cross-site fetches). Please paste the ingredients instead.");
    } finally {
      btn.textContent = "Analyze recipe →"; btn.disabled = false;
    }
  }

  // ---- tabs + buttons ---------------------------------------------------
  function switchTab(which) {
    const paste = which === "paste";
    document.getElementById("tab-paste").classList.toggle("active", paste);
    document.getElementById("tab-link").classList.toggle("active", !paste);
    document.getElementById("tab-paste").setAttribute("aria-selected", paste);
    document.getElementById("tab-link").setAttribute("aria-selected", !paste);
    document.getElementById("panel-paste").classList.toggle("hidden", !paste);
    document.getElementById("panel-link").classList.toggle("hidden", paste);
  }
  document.getElementById("tab-paste").onclick = () => switchTab("paste");
  document.getElementById("tab-link").onclick = () => switchTab("link");

  const EXAMPLE = ["500g beef mince","1 onion, chopped","2 cloves garlic, minced","400g canned tomatoes",
    "2 tbsp olive oil","200g spaghetti","50g parmesan cheese","1 carrot, diced","1 tsp salt","black pepper to taste"].join("\n");
  document.getElementById("btn-example").onclick = () => {
    switchTab("paste");
    document.getElementById("recipe-text").value = EXAMPLE;
    analyze(EXAMPLE);
  };
  document.getElementById("btn-analyze").onclick = () => {
    if (!document.getElementById("panel-link").classList.contains("hidden")) return importFromLink();
    const text = document.getElementById("recipe-text").value.trim();
    if (text) analyze(text);
  };

  // populate cuisine dropdown
  (function () {
    const set = new Set();
    Object.values(ING).forEach(v => (v.cuisines || []).forEach(c => set.add(c)));
    const sel = document.getElementById("cuisine");
    [...set].sort().forEach(c => {
      const o = document.createElement("option");
      o.value = c; o.textContent = pretty(c); sel.appendChild(o);
    });
  })();
})();

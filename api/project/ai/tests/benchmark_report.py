"""Render benchmark_results/results.jsonl as a single self-contained HTML report.

    python -m ai.tests.benchmark_report [--out report.html]

Stdlib only, and the emitted HTML embeds its own data, styles, and scripts — no
CDN, no build step. The report opens on an air-gapped host.
"""

from __future__ import annotations

import argparse
import json
import statistics as stats
from collections import defaultdict
from pathlib import Path

RESULTS = Path(__file__).parent / "benchmark_results" / "results.jsonl"

# Ordinal — a quant tier's position in this list is its position on the x-axis.
#
# M2-I2-02: q5_K_M added (prop-grounding-0709/P4.2). This list is not merely
# cosmetic ordering — `quant_of` matches against it and returns "default" for
# anything absent, so a tier missing here is silently mislabelled rather than
# rejected: `mistral-7b-q5_K_M` would report quant="default" and collide with
# the base `mistral-7b` card in both the report x-axis and matrix_runner's
# `--quant` filter / `quant` cell column. Keep in sync with
# `catalog.ALLOWED_QUANT_TIERS` (this list must stay a subset; pinned by
# test_model_card_schema.py).
QUANT_ORDER = ["q3_K_M", "q4_K_M", "q5_K_M", "q6_K", "q8_0", "fp16"]

# Families carry the categorical hue slots; order here is the slot order, which is
# the CVD-safety mechanism (validated light + dark, all-pairs). Do not reorder.
FAMILY_ORDER = [
    "phi4 (14B)",
    "Llama 3.1 8B",
    "Llama 3.2 3B",
    "Mistral 7B",
    "Other open",
]
CLOUD_FAMILY = "Claude Haiku (cloud)"

# The model the fork actually ships as default_model in config/ai.yml.
SHIPPED_DEFAULT = "phi4-q4_K_M"


def family_of(model: str) -> str:
    if model.startswith("phi4-mini"):
        return "Other open"
    if model.startswith("phi4") or model == "ollama-phi4":
        return "phi4 (14B)"
    if "llama-3_1-8b" in model:
        return "Llama 3.1 8B"
    if "llama-3_2-3b" in model:
        return "Llama 3.2 3B"
    if "mistral-7b" in model:
        return "Mistral 7B"
    if "claude" in model:
        return CLOUD_FAMILY
    return "Other open"


def quant_of(model: str) -> str:
    for tier in QUANT_ORDER:
        if model.endswith("-" + tier):
            return tier
    return "default"


def build_payload(path: Path) -> dict:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if not rows:
        raise SystemExit(f"no runs found in {path}")

    total_q = rows[0]["total"]
    by_model: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_model[r["model"]].append(r)

    models = []
    for name, runs in by_model.items():
        route = [r["route_score"] for r in runs]
        models.append(
            {
                "model": name,
                "family": family_of(name),
                "quant": quant_of(name),
                "n": len(runs),
                "route_mean": round(stats.mean(route), 2),
                "route_min": min(route),
                "route_max": max(route),
                "route_runs": route,
                "param_mean": round(stats.mean(r["param_score"] for r in runs), 2),
                "ms_mean": round(stats.mean(r["avg_ms"] for r in runs)),
                "pct": round(stats.mean(route) / total_q * 100, 1),
            }
        )
    models.sort(key=lambda m: -m["route_mean"])

    # Per-category accuracy, per model — the diagnostic grid.
    categories: list[str] = [q["category"] for q in rows[0]["queries"]]
    cell: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])
    for r in rows:
        for q in r["queries"]:
            key = (r["model"], q["category"])
            cell[key][1] += 1
            if q["correct"]:
                cell[key][0] += 1
    heat = {
        m["model"]: [
            round(cell[(m["model"], c)][0] / cell[(m["model"], c)][1] * 100)
            if cell[(m["model"], c)][1]
            else None
            for c in categories
        ]
        for m in models
    }

    # Category difficulty across every run of every model — where routing breaks.
    cat_overall = []
    for i, c in enumerate(categories):
        ok = sum(1 for r in rows for q in r["queries"] if q["category"] == c and q["correct"])
        n = sum(1 for r in rows for q in r["queries"] if q["category"] == c)
        cat_overall.append(
            {
                "category": c,
                "expected": rows[0]["queries"][i]["expected"],
                "pct": round(ok / n * 100, 1),
                "ok": ok,
                "n": n,
            }
        )
    cat_overall.sort(key=lambda c: c["pct"])

    return {
        "generated_from": str(path),
        "runs": len(rows),
        "models": models,
        "n_models": len(models),
        "total_q": total_q,
        "categories": categories,
        "heat": heat,
        "cat_overall": cat_overall,
        "quant_order": QUANT_ORDER,
        "family_order": FAMILY_ORDER,
        "cloud_family": CLOUD_FAMILY,
        "shipped_default": SHIPPED_DEFAULT,
    }


def render(payload: dict) -> str:
    blob = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    return _TEMPLATE.replace("__DATA__", blob)


_TEMPLATE = r"""<!doctype html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Malcolm AI — Routing Benchmark Report</title>
<style>
  :root{
    --page:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --muted:#898781;
    --grid:#e1e0d9; --axis:#c3c2b7; --ring:rgba(11,11,11,.10);
    --s1:#2a78d6; --s2:#1baf7a; --s3:#eda100; --s4:#008300; --s5:#e34948;
    --seq1:#cde2fb; --seq2:#9ec5f4; --seq3:#6da7ec; --seq4:#3987e5; --seq5:#2a78d6;
    --seq6:#256abf; --seq7:#184f95; --seq8:#0d366b;
    --good:#0ca30c; --critical:#d03b3b;
    color-scheme:light;
  }
  :root[data-theme="dark"]{
    --page:#0d0d0d; --surface:#1a1a19; --ink:#fff; --ink2:#c3c2b7; --muted:#898781;
    --grid:#2c2c2a; --axis:#383835; --ring:rgba(255,255,255,.10);
    --s1:#3987e5; --s2:#199e70; --s3:#c98500; --s4:#008300; --s5:#e66767;
    --good:#0ca30c; --critical:#d03b3b;
    color-scheme:dark;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--page);color:var(--ink);
    font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;}
  .wrap{max-width:1180px;margin:0 auto;padding:32px 24px 72px}
  header{display:flex;align-items:flex-start;justify-content:space-between;gap:24px;margin-bottom:8px}
  h1{font-size:26px;font-weight:650;margin:0 0 4px;letter-spacing:-.01em}
  .sub{color:var(--ink2);margin:0}
  .card{background:var(--surface);border:1px solid var(--ring);border-radius:12px;
    padding:24px;margin-top:24px}
  h2{font-size:17px;font-weight:640;margin:0 0 3px;letter-spacing:-.005em}
  .note{color:var(--ink2);margin:0 0 20px;max-width:74ch}
  .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin-top:24px}
  .kpi{background:var(--surface);border:1px solid var(--ring);border-radius:12px;padding:16px 18px}
  .kpi .l{color:var(--ink2);font-size:12px;margin-bottom:6px}
  .kpi .v{font-size:26px;font-weight:640;letter-spacing:-.01em}
  .kpi .d{font-size:12px;color:var(--ink2);margin-top:3px}
  .hero{background:var(--surface);border:1px solid var(--ring);border-radius:12px;
    padding:26px 28px;margin-top:24px;display:flex;align-items:center;gap:32px;flex-wrap:wrap}
  .hero .fig{font-size:52px;font-weight:660;line-height:1;letter-spacing:-.02em}
  .hero .txt{max-width:60ch;color:var(--ink2)}
  .hero .txt b{color:var(--ink);font-weight:600}
  button{font:inherit;color:var(--ink2);background:var(--surface);
    border:1px solid var(--ring);border-radius:7px;padding:5px 11px;cursor:pointer}
  button:hover{color:var(--ink)}
  .head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px}
  .legend{display:flex;gap:16px;flex-wrap:wrap;margin:0 0 14px;padding:0;list-style:none;
    color:var(--ink2);font-size:12.5px}
  .legend li{display:flex;align-items:center;gap:6px}
  .sw{width:11px;height:11px;border-radius:3px;flex:none}
  .swd{width:10px;height:10px;border-radius:50%;flex:none}
  svg{display:block;width:100%;height:auto;overflow:visible}
  .gl{stroke:var(--grid);stroke-width:1}
  .ax{stroke:var(--axis);stroke-width:1}
  .tk{fill:var(--muted);font-size:11px;font-variant-numeric:tabular-nums}
  .lb{fill:var(--ink2);font-size:11.5px}
  .vl{fill:var(--ink);font-size:11.5px;font-weight:600;font-variant-numeric:tabular-nums}
  .hit{fill:transparent;cursor:pointer}
  .tbl{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:6px}
  .tbl th{text-align:left;color:var(--ink2);font-weight:600;padding:6px 10px;
    border-bottom:1px solid var(--axis);white-space:nowrap}
  .tbl td{padding:5px 10px;border-bottom:1px solid var(--grid);
    font-variant-numeric:tabular-nums;white-space:nowrap}
  .tbl td.t{font-variant-numeric:normal}
  .hidden{display:none}
  .tip{position:fixed;pointer-events:none;z-index:60;background:var(--surface);
    border:1px solid var(--ring);border-radius:8px;padding:8px 11px;font-size:12.5px;
    box-shadow:0 4px 18px rgba(0,0,0,.16);opacity:0;transition:opacity .1s;max-width:280px}
  .tip .tv{font-weight:660;font-size:14px}
  .tip .tl{color:var(--ink2)}
  .tip .key{display:inline-block;width:12px;height:2px;border-radius:1px;
    vertical-align:middle;margin-right:6px}
  .chip{display:inline-block;font-size:10.5px;font-weight:600;padding:1px 7px;
    border-radius:999px;border:1px solid currentColor;margin-left:8px;vertical-align:1px}
  .chip.now{color:var(--critical)} .chip.rec{color:var(--good)}
  .grid2{display:grid;grid-template-columns:1fr 1fr;gap:28px}
  @media(max-width:860px){.grid2{grid-template-columns:1fr}}
  .cap{color:var(--muted);font-size:12px;margin-top:14px}
  footer{color:var(--muted);font-size:12px;margin-top:40px;text-align:center}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Malcolm AI — routing benchmark</h1>
      <p class="sub" id="sub"></p>
    </div>
    <button id="theme">Dark mode</button>
  </header>

  <div class="kpis" id="kpis"></div>

  <div class="hero">
    <div class="fig" id="heroFig"></div>
    <div class="txt" id="heroTxt"></div>
  </div>

  <section class="card">
    <div class="head">
      <div><h2>Leaderboard — mean routing accuracy</h2>
      <p class="note">Bar is the mean across every run of that model; the whisker spans its
        best and worst run. A model with a wide whisker is not reliable, however good its mean.</p></div>
      <button data-t="lb">Table</button>
    </div>
    <div id="lb"></div>
    <div id="lb-t" class="hidden"></div>
  </section>

  <section class="card">
    <div class="head">
      <div><h2>Accuracy vs. latency</h2>
      <p class="note">Up and to the left is better. The line traces the Pareto frontier — the
        models where you cannot get more accuracy without paying more latency. Everything below
        the line is dominated: some other model is both faster and more accurate.</p></div>
      <button data-t="sc">Table</button>
    </div>
    <ul class="legend" id="sc-leg"></ul>
    <div id="sc"></div>
    <div id="sc-t" class="hidden"></div>
  </section>

  <section class="card">
    <div class="head">
      <div><h2>What quantization actually costs</h2>
      <p class="note">The same model at heavier quantization. Accuracy is close to flat across
        tiers; latency is not. Two charts, not one with two axes — the scales are unrelated.</p></div>
      <button data-t="qz">Table</button>
    </div>
    <ul class="legend" id="qz-leg"></ul>
    <div class="grid2">
      <div><div id="qzA"></div></div>
      <div><div id="qzB"></div></div>
    </div>
    <div id="qz-t" class="hidden"></div>
  </section>

  <section class="card">
    <div class="head">
      <div><h2>Where routing breaks — accuracy by query category</h2>
      <p class="note">Darker is more correct. Read this by column: a pale column is a category
        that every model fails, which points at the prompt and the corpus rather than the model.</p></div>
      <button data-t="hm">Table</button>
    </div>
    <div id="hm"></div>
    <div id="hm-t" class="hidden"></div>
  </section>

  <section class="card">
    <div class="head">
      <div><h2>Run-to-run variance, against the acceptance gate</h2>
      <p class="note">Every individual run, plotted. The line is the 10/14 gate the LangGraph
        migration was accepted against. Models whose runs straddle that line did not
        reliably pass it — they passed it on average.</p></div>
      <button data-t="vr">Table</button>
    </div>
    <div id="vr"></div>
    <div id="vr-t" class="hidden"></div>
  </section>

  <footer id="foot"></footer>
</div>

<div class="tip" id="tip" role="status" aria-live="polite"></div>
<script type="application/json" id="data">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const SVG = 'http://www.w3.org/2000/svg';
const TOTAL = D.total_q;
const SEQ = ['--seq1','--seq2','--seq3','--seq4','--seq5','--seq6','--seq7','--seq8'];
const SLOT = ['--s1','--s2','--s3','--s4','--s5'];
const famColor = f => {
  const i = D.family_order.indexOf(f);
  return i < 0 ? 'var(--muted)' : `var(${SLOT[i]})`;
};
const el = (n, a = {}) => {
  const e = document.createElementNS(SVG, n);
  for (const k in a) e.setAttribute(k, a[k]);
  return e;
};
const pct = m => (m.route_mean / TOTAL * 100);

/* ---- tooltip: values lead, labels follow; textContent only ---- */
const tip = document.getElementById('tip');
function showTip(ev, value, label, color) {
  tip.replaceChildren();
  const v = document.createElement('div');
  v.className = 'tv';
  if (color) { const k = document.createElement('span'); k.className = 'key';
    k.style.background = color; v.appendChild(k); }
  v.appendChild(document.createTextNode(value));
  const l = document.createElement('div'); l.className = 'tl';
  l.textContent = label;
  tip.append(v, l);
  tip.style.opacity = 1;
  const r = tip.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY - r.height - 12;
  if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
  if (y < 8) y = ev.clientY + 18;
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
const hideTip = () => { tip.style.opacity = 0; };
function hoverable(node, value, label, color) {
  node.addEventListener('pointermove', e => showTip(e, value, label, color));
  node.addEventListener('pointerleave', hideTip);
  node.setAttribute('tabindex', '0');
  node.addEventListener('focus', e => {
    const b = node.getBoundingClientRect();
    showTip({ clientX: b.left + b.width / 2, clientY: b.top }, value, label, color);
  });
  node.addEventListener('blur', hideTip);
}

/* ---- table views (the relief channel for sub-3:1 hues + the a11y twin) ---- */
function table(host, cols, rows) {
  const t = document.createElement('table'); t.className = 'tbl';
  const hr = document.createElement('tr');
  cols.forEach(c => { const th = document.createElement('th'); th.textContent = c; hr.appendChild(th); });
  t.createTHead().appendChild(hr);
  const tb = t.createTBody();
  rows.forEach(r => {
    const tr = document.createElement('tr');
    r.forEach((c, i) => {
      const td = document.createElement('td');
      if (i === 0) td.className = 't';
      td.textContent = c;
      tr.appendChild(td);
    });
    tb.appendChild(tr);
  });
  host.replaceChildren(t);
}
document.querySelectorAll('button[data-t]').forEach(b => {
  b.addEventListener('click', () => {
    const k = b.dataset.t;
    const chart = document.getElementById(k) || document.getElementById(k + 'A');
    const tbl = document.getElementById(k + '-t');
    const leg = document.getElementById(k + '-leg');
    const on = tbl.classList.toggle('hidden');
    const wrap = k === 'qz' ? document.querySelector('.grid2') : chart;
    wrap.classList.toggle('hidden', !on);
    if (leg) leg.classList.toggle('hidden', !on);
    b.textContent = on ? 'Table' : 'Chart';
  });
});

/* ---- header, KPIs, hero ---- */
const shipped = D.models.find(m => m.model === D.shipped_default);
const openM = D.models.filter(m => m.family !== D.cloud_family);
const best = openM[0];
document.getElementById('sub').textContent =
  `${D.runs} runs · ${D.n_models} models · ${TOTAL}-query suite · single-mode routing`;
document.getElementById('foot').textContent =
  `Generated from ${D.generated_from}. Every value here is also in the table view of its chart.`;

const kpis = [
  ['Benchmark runs', D.runs, `${D.n_models} distinct models`],
  ['Best open model', best.pct + '%', `${best.model} · ${best.ms_mean} ms`],
  ['Shipped default', shipped ? shipped.pct + '%' : '—',
    shipped ? `${shipped.model} · ${shipped.ms_mean} ms` : ''],
  ['Hardest category', D.cat_overall[0].pct + '%', D.cat_overall[0].category],
];
document.getElementById('kpis').replaceChildren(...kpis.map(([l, v, d]) => {
  const c = document.createElement('div'); c.className = 'kpi';
  const a = document.createElement('div'); a.className = 'l'; a.textContent = l;
  const b = document.createElement('div'); b.className = 'v'; b.textContent = v;
  const e = document.createElement('div'); e.className = 'd'; e.textContent = d;
  c.append(a, b, e); return c;
}));

if (shipped) {
  const t = document.getElementById('heroTxt');
  t.replaceChildren();
  const strong = (s) => { const b = document.createElement('b'); b.textContent = s; return b; };
  const zeroVar = shipped.route_min === shipped.route_max;
  if (shipped.model === best.model) {
    // The shipped default is now the benchmark leader among local models — the
    // upgrade already happened. Celebrate the number rather than a zero gap.
    document.getElementById('heroFig').textContent = shipped.pct + '%';
    t.append(
      document.createTextNode('The shipped default, '),
      strong(shipped.model),
      document.createTextNode(
        `, is the most accurate local model on the suite — ${shipped.pct}% across ` +
        `${shipped.n} runs` + (zeroVar ? ' with zero run-to-run variance' : '') +
        `, at ${shipped.ms_mean} ms. Only the cloud model scores higher.`)
    );
  } else {
    // Shipped default trails the best local model — show the upgrade headroom.
    const gap = (best.pct - shipped.pct).toFixed(1);
    document.getElementById('heroFig').textContent = '+' + gap + 'pp';
    t.append(
      document.createTextNode('available by changing one line of config. '),
      strong(best.model), document.createTextNode(
        ` routes ${best.pct}% of the suite correctly across ${best.n} runs` +
        (best.route_min === best.route_max ? ' with zero run-to-run variance' : '') +
        `, at ${best.ms_mean} ms. The model we currently ship as default, `),
      strong(shipped.model), document.createTextNode(
        ` , routes ${shipped.pct}% at ${shipped.ms_mean} ms.`)
    );
  }
}

/* ================= 1. LEADERBOARD ================= */
(function () {
  const M = D.models, W = 1080, rowH = 26, padL = 210, padR = 92, padT = 8;
  const H = padT + M.length * rowH + 30;
  const x = v => padL + (v / 100) * (W - padL - padR);
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img',
    'aria-label': 'Mean routing accuracy by model, with best and worst run' });

  for (let g = 0; g <= 100; g += 25) {
    s.appendChild(el('line', { class: 'gl', x1: x(g), x2: x(g), y1: padT, y2: padT + M.length * rowH }));
    const t = el('text', { class: 'tk', x: x(g), y: H - 12, 'text-anchor': 'middle' });
    t.textContent = g + '%'; s.appendChild(t);
  }

  M.forEach((m, i) => {
    const y = padT + i * rowH, cy = y + rowH / 2, bh = 14;
    const isNow = m.model === D.shipped_default, isRec = m.model === best.model;

    const nm = el('text', { class: 'lb', x: padL - 12, y: cy + 4, 'text-anchor': 'end' });
    nm.textContent = m.model;
    if (isNow || isRec) nm.setAttribute('style', 'fill:var(--ink);font-weight:640');
    s.appendChild(nm);

    // 4px rounded data-end, square at the baseline.
    const w = Math.max(x(pct(m)) - padL, 1);
    s.appendChild(el('path', {
      d: `M${padL},${cy - bh / 2} H${padL + w - 4} a4,4 0 0 1 4,4 v${bh - 8} a4,4 0 0 1 -4,4 H${padL} Z`,
      fill: 'var(--s1)'
    }));

    // whisker: worst → best run, 2px surface ring so it reads over the bar
    if (m.n > 1 && m.route_min !== m.route_max) {
      const a = x(m.route_min / TOTAL * 100), b = x(m.route_max / TOTAL * 100);
      s.appendChild(el('line', { x1: a, x2: b, y1: cy, y2: cy,
        stroke: 'var(--surface)', 'stroke-width': 5 }));
      s.appendChild(el('line', { x1: a, x2: b, y1: cy, y2: cy,
        stroke: 'var(--ink2)', 'stroke-width': 1.5 }));
      [a, b].forEach(px => s.appendChild(el('line', { x1: px, x2: px, y1: cy - 4, y2: cy + 4,
        stroke: 'var(--ink2)', 'stroke-width': 1.5 })));
    }

    const v = el('text', { class: 'vl', x: x(pct(m)) + 10, y: cy + 4 });
    v.textContent = m.pct + '%';
    s.appendChild(v);
    const nlab = el('text', { class: 'tk', x: W - 30, y: cy + 4, 'text-anchor': 'end' });
    nlab.textContent = 'n=' + m.n;
    s.appendChild(nlab);

    const hit = el('rect', { class: 'hit', x: 0, y: y, width: W, height: rowH });
    hoverable(hit, `${m.pct}%  (${m.route_mean}/${TOTAL})`,
      `${m.model} · ${m.n} run${m.n > 1 ? 's' : ''}, worst ${m.route_min} best ${m.route_max} · ${m.ms_mean} ms`,
      'var(--s1)');
    s.appendChild(hit);
  });
  document.getElementById('lb').replaceChildren(s);

  const cap = document.createElement('p'); cap.className = 'cap';
  cap.textContent = 'Claude Haiku has n=1 — a single clean run, not a reliable mean. Treat it as indicative only.';
  document.getElementById('lb').appendChild(cap);

  table(document.getElementById('lb-t'),
    ['Model', 'Family', 'Runs', 'Accuracy', 'Mean route', 'Worst', 'Best', 'Params', 'Latency (ms)'],
    M.map(m => [m.model, m.family, m.n, m.pct + '%', `${m.route_mean}/${TOTAL}`,
      m.route_min, m.route_max, `${m.param_mean}/${TOTAL}`, m.ms_mean]));
})();

/* ================= 2. ACCURACY vs LATENCY ================= */
(function () {
  const M = D.models, W = 1080, H = 460, padL = 56, padR = 28, padT = 16, padB = 48;
  const maxMs = Math.max(...M.map(m => m.ms_mean)) * 1.06;
  const x = v => padL + (v / maxMs) * (W - padL - padR);
  const y = v => padT + (1 - v / 100) * (H - padT - padB);
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img',
    'aria-label': 'Mean routing accuracy against mean latency, by model' });

  for (let g = 0; g <= 100; g += 20) {
    s.appendChild(el('line', { class: 'gl', x1: padL, x2: W - padR, y1: y(g), y2: y(g) }));
    const t = el('text', { class: 'tk', x: padL - 10, y: y(g) + 4, 'text-anchor': 'end' });
    t.textContent = g + '%'; s.appendChild(t);
  }
  s.appendChild(el('line', { class: 'ax', x1: padL, x2: W - padR, y1: y(0), y2: y(0) }));
  for (let g = 0; g <= maxMs; g += 500) {
    const t = el('text', { class: 'tk', x: x(g), y: H - padB + 20, 'text-anchor': 'middle' });
    t.textContent = g.toLocaleString(); s.appendChild(t);
  }
  const xl = el('text', { class: 'lb', x: (padL + W - padR) / 2, y: H - 6, 'text-anchor': 'middle' });
  xl.textContent = 'mean latency per query (ms) — lower is better'; s.appendChild(xl);

  // Pareto frontier: no other model is both faster AND more accurate.
  const front = M.filter(m => !M.some(o => o !== m && o.ms_mean <= m.ms_mean && pct(o) >= pct(m)
    && (o.ms_mean < m.ms_mean || pct(o) > pct(m))))
    .sort((a, b) => a.ms_mean - b.ms_mean);
  if (front.length > 1) {
    s.appendChild(el('polyline', {
      points: front.map(m => `${x(m.ms_mean)},${y(pct(m))}`).join(' '),
      fill: 'none', stroke: 'var(--axis)', 'stroke-width': 2,
      'stroke-linejoin': 'round', 'stroke-linecap': 'round'
    }));
  }

  M.forEach(m => {
    const cx = x(m.ms_mean), cy = y(pct(m)), cloud = m.family === D.cloud_family;
    const col = cloud ? 'var(--muted)' : famColor(m.family);
    // surface ring keeps overlapping dots legible; cloud takes a diamond, not a 6th hue
    const ring = cloud
      ? el('rect', { x: cx - 7, y: cy - 7, width: 14, height: 14, transform: `rotate(45 ${cx} ${cy})`,
          fill: 'none', stroke: 'var(--surface)', 'stroke-width': 2 })
      : el('circle', { cx, cy, r: 6, fill: 'none', stroke: 'var(--surface)', 'stroke-width': 2 });
    const dot = cloud
      ? el('rect', { x: cx - 5, y: cy - 5, width: 10, height: 10, transform: `rotate(45 ${cx} ${cy})`, fill: col })
      : el('circle', { cx, cy, r: 5, fill: col });
    s.append(ring, dot);

    const hit = el('circle', { class: 'hit', cx, cy, r: 14 });
    hoverable(hit, `${m.pct}%  ·  ${m.ms_mean} ms`, `${m.model} — ${m.family}, n=${m.n}`, col);
    s.appendChild(hit);
  });

  // Direct labels last, so they sit above every mark. Collision-aware: try offsets in
  // order, keep the first that doesn't overlap an already-placed label, and draw a
  // leader line whenever the label has been pushed off its default seat — a label
  // nudged away from its dot without a connector reads as noise (marks-and-anatomy).
  const overlaps = (a, b) => !(a.x2 < b.x1 || b.x2 < a.x1 || a.y2 < b.y1 || b.y2 < a.y1);
  // Every dot is an obstacle too — a label that dodges other labels but lands on a dot
  // is still ambiguous about which point it names.
  const placed = M.map(m => {
    const cx = x(m.ms_mean), cy = y(pct(m));
    return { x1: cx - 7, x2: cx + 7, y1: cy - 7, y2: cy + 7 };
  });
  const CAND = [[0, -14], [0, 20], [-58, -14], [58, -14], [0, -30], [0, 36],
                [-58, 20], [58, 20], [0, -46], [0, 52]];
  M.filter(m => front.includes(m) || m.model === D.shipped_default)
   .sort((a, b) => pct(b) - pct(a))
   .forEach(m => {
      const cx = x(m.ms_mean), cy = y(pct(m));
      const isNow = m.model === D.shipped_default;
      const w = m.model.length * (isNow ? 6.4 : 5.9), h = 13;
      const boxAt = ([dx, dy]) => ({
        x1: cx + dx - w / 2 - 3, x2: cx + dx + w / 2 + 3,
        y1: cy + dy - h, y2: cy + dy + 3
      });
      let k = CAND.findIndex(c => !placed.some(p => overlaps(boxAt(c), p)));
      if (k < 0) k = CAND.length - 1;
      const seat = CAND[k], [dx, dy] = seat;
      placed.push(boxAt(seat));
      if (k > 0) {   // displaced — connect it back to its dot, or it reads as noise
        s.appendChild(el('line', {
          x1: cx + Math.sign(dx) * 6, y1: cy + (dy > 0 ? 7 : -7),
          x2: cx + dx, y2: cy + dy + (dy > 0 ? -9 : 3),
          stroke: 'var(--axis)', 'stroke-width': 1
        }));
      }
      const t = el('text', { class: 'lb', x: cx + dx, y: cy + dy, 'text-anchor': 'middle' });
      // surface halo keeps the label legible where it crosses the frontier line or a dot
      t.setAttribute('style',
        'paint-order:stroke;stroke:var(--surface);stroke-width:3.5px;stroke-linejoin:round'
        + (isNow ? ';fill:var(--ink);font-weight:640' : ''));
      t.textContent = m.model;
      s.appendChild(t);
    });
  document.getElementById('sc').replaceChildren(s);

  const leg = document.getElementById('sc-leg');
  leg.replaceChildren(...[...D.family_order, D.cloud_family].map(f => {
    const li = document.createElement('li');
    const sw = document.createElement('span');
    sw.className = 'swd';
    sw.style.background = f === D.cloud_family ? 'var(--muted)' : famColor(f);
    if (f === D.cloud_family) sw.style.borderRadius = '2px';
    li.append(sw, document.createTextNode(f));
    return li;
  }));

  table(document.getElementById('sc-t'), ['Model', 'Family', 'Accuracy', 'Latency (ms)', 'On frontier'],
    [...M].sort((a, b) => a.ms_mean - b.ms_mean)
      .map(m => [m.model, m.family, m.pct + '%', m.ms_mean, front.includes(m) ? 'yes' : '—']));
})();

/* ================= 3. QUANTIZATION ================= */
(function () {
  const fams = D.family_order.filter(f => f !== 'Other open');
  const Q = D.quant_order;
  const series = fams.map(f => ({
    family: f,
    pts: Q.map(q => D.models.find(m => m.family === f && m.quant === q) || null)
  })).filter(sr => sr.pts.filter(Boolean).length > 1);

  function panel(host, title, val, fmt, maxY, unit) {
    const W = 520, H = 300, padL = 50, padR = 96, padT = 26, padB = 42;
    const x = i => padL + (i / (Q.length - 1)) * (W - padL - padR);
    const y = v => padT + (1 - v / maxY) * (H - padT - padB);
    const s = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': title });
    const ti = el('text', { class: 'lb', x: 0, y: 12 });
    ti.setAttribute('style', 'fill:var(--ink);font-weight:620;font-size:12.5px');
    ti.textContent = title; s.appendChild(ti);

    const steps = 4;
    for (let i = 0; i <= steps; i++) {
      const v = maxY / steps * i;
      s.appendChild(el('line', { class: 'gl', x1: padL, x2: W - padR, y1: y(v), y2: y(v) }));
      const t = el('text', { class: 'tk', x: padL - 8, y: y(v) + 4, 'text-anchor': 'end' });
      t.textContent = fmt(v); s.appendChild(t);
    }
    Q.forEach((q, i) => {
      const t = el('text', { class: 'tk', x: x(i), y: H - padB + 18, 'text-anchor': 'middle' });
      t.textContent = q; s.appendChild(t);
    });

    series.forEach(sr => {
      const col = famColor(sr.family);
      const pts = sr.pts.map((m, i) => m ? { m, i } : null).filter(Boolean);
      s.appendChild(el('polyline', {
        points: pts.map(p => `${x(p.i)},${y(val(p.m))}`).join(' '),
        fill: 'none', stroke: col, 'stroke-width': 2,
        'stroke-linejoin': 'round', 'stroke-linecap': 'round'
      }));
      pts.forEach(p => {
        const cx = x(p.i), cy = y(val(p.m));
        s.appendChild(el('circle', { cx, cy, r: 6, fill: 'none', stroke: 'var(--surface)', 'stroke-width': 2 }));
        s.appendChild(el('circle', { cx, cy, r: 4.5, fill: col }));
        const hit = el('circle', { class: 'hit', cx, cy, r: 14 });
        hoverable(hit, fmt(val(p.m)) + unit, `${p.m.model} · ${Q[p.i]}`, col);
        s.appendChild(hit);
      });
      // direct label at the line end — mandatory at 4 series, not a courtesy
      const last = pts[pts.length - 1];
      const t = el('text', { class: 'lb', x: x(last.i) + 12, y: y(val(last.m)) + 4 });
      t.textContent = sr.family; s.appendChild(t);
    });
    host.replaceChildren(s);
  }

  panel(document.getElementById('qzA'), 'Routing accuracy',
    m => m.route_mean / TOTAL * 100, v => Math.round(v) + '%', 100, '');
  const maxMs = Math.ceil(Math.max(...series.flatMap(sr =>
    sr.pts.filter(Boolean).map(m => m.ms_mean))) / 500) * 500;
  panel(document.getElementById('qzB'), 'Latency per query',
    m => m.ms_mean, v => Math.round(v).toLocaleString(), maxMs, ' ms');

  const leg = document.getElementById('qz-leg');
  leg.replaceChildren(...series.map(sr => {
    const li = document.createElement('li');
    const sw = document.createElement('span');
    sw.className = 'sw'; sw.style.background = famColor(sr.family);
    li.append(sw, document.createTextNode(sr.family));
    return li;
  }));

  const rows = [];
  series.forEach(sr => sr.pts.forEach((m, i) => {
    if (m) rows.push([m.model, sr.family, Q[i], m.pct + '%', m.ms_mean]);
  }));
  table(document.getElementById('qz-t'),
    ['Model', 'Family', 'Quant tier', 'Accuracy', 'Latency (ms)'], rows);
})();

/* ================= 4. CATEGORY HEATMAP ================= */
(function () {
  const M = D.models, C = D.categories;
  const cw = 58, ch = 22, padL = 210, padT = 92, W = padL + C.length * cw + 60;
  const H = padT + M.length * ch + 16;
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img',
    'aria-label': 'Routing accuracy by model and query category' });
  // sequential: one hue, light→dark. 8 steps.
  const step = v => v == null ? 'var(--grid)' : `var(${SEQ[Math.min(7, Math.floor(v / 12.5))]})`;

  C.forEach((c, j) => {
    const cx = padL + j * cw + cw / 2;
    const t = el('text', { class: 'lb', x: cx, y: padT - 10,
      transform: `rotate(-42 ${cx} ${padT - 10})`, 'text-anchor': 'start' });
    t.textContent = c; s.appendChild(t);
  });

  M.forEach((m, i) => {
    const y = padT + i * ch;
    const nm = el('text', { class: 'lb', x: padL - 12, y: y + ch / 2 + 4, 'text-anchor': 'end' });
    nm.textContent = m.model;
    if (m.model === D.shipped_default) nm.setAttribute('style', 'fill:var(--ink);font-weight:640');
    s.appendChild(nm);
    D.heat[m.model].forEach((v, j) => {
      const x = padL + j * cw;
      // 2px surface gap does the separating — never a stroke around the cell
      const r = el('rect', { x: x + 1, y: y + 1, width: cw - 2, height: ch - 2,
        rx: 3, fill: step(v) });
      s.appendChild(r);
      if (v != null) {
        const t = el('text', { x: x + cw / 2, y: y + ch / 2 + 4, 'text-anchor': 'middle',
          'font-size': 10.5, 'font-variant-numeric': 'tabular-nums',
          fill: v >= 62.5 ? '#fff' : 'var(--ink)' });
        t.textContent = v; s.appendChild(t);
      }
      const hit = el('rect', { class: 'hit', x, y, width: cw, height: ch });
      hoverable(hit, (v == null ? '—' : v + '% correct'), `${m.model} · ${C[j]}`, step(v));
      s.appendChild(hit);
    });
  });
  document.getElementById('hm').replaceChildren(s);

  const cap = document.createElement('p'); cap.className = 'cap';
  const worst = D.cat_overall.slice(0, 3).map(c => `${c.category} (${c.pct}%)`).join(', ');
  cap.textContent = `Weakest columns across all ${D.runs} runs: ${worst}. `
    + `A category every model fails is a prompt/corpus defect, not a model defect.`;
  document.getElementById('hm').appendChild(cap);

  table(document.getElementById('hm-t'), ['Category', 'Expected tool', 'Correct', 'Of', 'Accuracy'],
    D.cat_overall.map(c => [c.category, c.expected, c.ok, c.n, c.pct + '%']));
})();

/* ================= 5. VARIANCE vs GATE ================= */
(function () {
  const M = D.models.filter(m => m.n > 1);
  const W = 1080, rowH = 26, padL = 210, padR = 40, padT = 26;
  const H = padT + M.length * rowH + 34;
  const x = v => padL + (v / TOTAL) * (W - padL - padR);
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img',
    'aria-label': 'Individual run scores per model against the 10 of 14 acceptance gate' });

  for (let g = 0; g <= TOTAL; g += 2) {
    s.appendChild(el('line', { class: 'gl', x1: x(g), x2: x(g), y1: padT, y2: padT + M.length * rowH }));
    const t = el('text', { class: 'tk', x: x(g), y: H - 12, 'text-anchor': 'middle' });
    t.textContent = g; s.appendChild(t);
  }
  const GATE = 10;
  s.appendChild(el('line', { x1: x(GATE), x2: x(GATE), y1: padT - 12, y2: padT + M.length * rowH,
    stroke: 'var(--critical)', 'stroke-width': 2 }));
  const gl = el('text', { x: x(GATE), y: padT - 18, 'text-anchor': 'middle',
    'font-size': 11.5, 'font-weight': 600, fill: 'var(--critical)' });
  gl.textContent = 'acceptance gate — 10/14'; s.appendChild(gl);

  M.forEach((m, i) => {
    const y = padT + i * rowH, cy = y + rowH / 2;
    const nm = el('text', { class: 'lb', x: padL - 12, y: cy + 4, 'text-anchor': 'end' });
    nm.textContent = m.model;
    if (m.model === D.shipped_default) nm.setAttribute('style', 'fill:var(--ink);font-weight:640');
    s.appendChild(nm);

    s.appendChild(el('line', { x1: x(m.route_min), x2: x(m.route_max), y1: cy, y2: cy,
      stroke: 'var(--grid)', 'stroke-width': 2 }));

    const seen = {};
    m.route_runs.forEach(v => {
      seen[v] = (seen[v] || 0) + 1;
      const jit = (seen[v] - 1) * 3 - 1;   // fan duplicates so overlap is visible
      const cx = x(v), yy = cy + jit;
      s.appendChild(el('circle', { cx, cy: yy, r: 5, fill: 'none',
        stroke: 'var(--surface)', 'stroke-width': 2 }));
      s.appendChild(el('circle', { cx, cy: yy, r: 3.5, fill: 'var(--s1)', 'fill-opacity': .85 }));
    });
    const mean = el('line', { x1: x(m.route_mean), x2: x(m.route_mean), y1: cy - 8, y2: cy + 8,
      stroke: 'var(--ink)', 'stroke-width': 2 });
    s.appendChild(mean);

    const hit = el('rect', { class: 'hit', x: 0, y, width: W, height: rowH });
    hoverable(hit, `mean ${m.route_mean}/${TOTAL}`,
      `${m.model} — runs: ${m.route_runs.join(', ')}`, 'var(--s1)');
    s.appendChild(hit);
  });
  document.getElementById('vr').replaceChildren(s);

  const straddle = M.filter(m => m.route_min < GATE && m.route_max >= GATE).map(m => m.model);
  const cap = document.createElement('p'); cap.className = 'cap';
  cap.textContent = 'Vertical rule is the mean; dots are individual runs. '
    + (straddle.length
      ? `${straddle.length} models straddle the gate — passing on some runs, failing on others: ${straddle.join(', ')}.`
      : 'No model straddles the gate.');
  document.getElementById('vr').appendChild(cap);

  table(document.getElementById('vr-t'), ['Model', 'Runs', 'Individual scores', 'Mean', 'Spread'],
    M.map(m => [m.model, m.n, m.route_runs.join(', '), `${m.route_mean}/${TOTAL}`,
      `${m.route_min}–${m.route_max}`]));
})();

/* ---- theme toggle: dark is a selected palette, not an inverted one ---- */
const btn = document.getElementById('theme');
btn.addEventListener('click', () => {
  const dark = document.documentElement.dataset.theme === 'dark';
  document.documentElement.dataset.theme = dark ? 'light' : 'dark';
  btn.textContent = dark ? 'Dark mode' : 'Light mode';
});
if (matchMedia('(prefers-color-scheme: dark)').matches) btn.click();
</script>
</body>
</html>
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=RESULTS)
    ap.add_argument("--out", type=Path, default=Path("benchmark_report.html"))
    args = ap.parse_args()

    payload = build_payload(args.results)
    args.out.write_text(render(payload))
    print(
        f"wrote {args.out}  ({args.out.stat().st_size // 1024} KB) — "
        f"{payload['runs']} runs, {payload['n_models']} models"
    )


if __name__ == "__main__":
    main()

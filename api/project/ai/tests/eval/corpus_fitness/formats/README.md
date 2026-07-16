# Corpus-fitness format variants (M2-I1-02)

This directory holds the **corpus-format sweep config**: one `<id>.yml` per
format variant, deterministically rendered by
`corpus_fitness_renderer.render_corpus_variant` into the **grounding-index
doc shapes** the N × M corpus-fitness sweep (M2-I1-04) ingests and scores
against the M2-I1-01 gold set (`../gold.jsonl`).

A "format" is *how a dashboard becomes an embedded / BM25-searchable doc*. The
sweep holds the model axis (M) and the query set constant and varies the format
(N) to find which corpus shape retrieves the gold UUIDs best.

## What a format renders (the reconciled target)

The iteration plan cited `build_dashboard_topics_str` / `render_tool_prompt`
(`llm/prompts.py`). That citation is **stale**: `build_dashboard_topics_str`
was removed by M1-I1 and `render_tool_prompt` now injects the always-loaded
Tier-0 block — neither is a "corpus shape." The real target is the Tier-1 doc
shape produced by `rag.ingest_grounding_corpus`:

- **Tier-1** (one per dashboard): `{"tier":"1", "uuid", "title", "text",
  "keywords"}`. Today `text` = first-sentence hint, `keywords` = the
  `#### Fields` list joined. An `embedding` of `title + keywords + text` is
  added **at ingest** (not by this renderer).
- **Tier-2** (per `#### Visualizations` panel, only when a format opts in):
  `{"tier":"2", "uuid", "title":<panel>, "text":"<panel> (<dashboard>)"}`, no
  embedding (Tier-2 is fetched by `term uuid:X`, not vector search).

The renderer emits these shapes **without the `embedding` field**. The
embedding is a pure function of the shape, so varying the shape is sufficient.

### embed_text contract (for the sweep, M2-I1-04)

At ingest, compute the vector exactly as `ingest_grounding_corpus` does:

```
embed_text = " ".join(p for p in (doc["title"], doc["keywords"], doc["text"]) if p)
embedding  = get_embedding(embed_text)
```

For `baseline` this is byte-for-byte today's `title + keywords + hint`, so the
baseline cell measures the current corpus. For other formats the same formula
picks up the varied `text` / `keywords` automatically.

### format_id (additive, the sweep tags records — not this module)

Each format's `id` (matching its filename stem) **is** the `format_id`. The
sweep appends `format_id`-tagged records to its own JSONL output *additively*,
mirroring how `run_index` was added to the shared record (`benchmark_models.py`)
— no schema break, and this module does **not** modify the runner or the
shared record. The rendered docs themselves carry no `format_id` (so `baseline`
stays byte-identical to today's ingest shape).

## Curated axis budget (N = 6)

Only axes that map to the **embedded-doc shape** post-M1-I2 are swept. The
budget is one `baseline`, four **single-axis** ablations off it (so each cell
attributes cleanly to one axis), and one combined `rich` corner:

| id             | verbosity | fields | viz→keywords | tier_scope | Tier-1 | Tier-2 | total |
|----------------|-----------|--------|--------------|------------|--------|--------|-------|
| `baseline`     | terse     | on     | off          | t1         | 85     | 0      | 85    |
| `verbose`      | verbose   | on     | off          | t1         | 85     | 0      | 85    |
| `no_fields`    | terse     | off    | off          | t1         | 85     | 0      | 85    |
| `viz_keywords` | terse     | on     | on           | t1         | 85     | 0      | 85    |
| `tiered`       | terse     | on     | off          | t1+t2      | 85     | 795    | 880   |
| `rich`         | verbose   | on     | on           | t1+t2      | 85     | 795    | 880   |

(85 dashboards; 84 carry a `#### Fields` list — one has none, so its `keywords`
is empty even when `fields=on`; 795 panels total across all 85 dashboards.
Counts are asserted in `test_corpus_fitness_renderer.py`.)

### The four swept axes (all map to the doc shape)

1. **verbosity** — `text` = first-sentence hint (`terse`) ↔ full lead paragraph
   (`verbose`). High-signal: changes the embedded prose directly.
2. **fields_of_interest** — include the `#### Fields` vocabulary in `keywords`
   (on) or omit it (off). Ablation of the field-name term signal.
3. **viz_panels_in_keywords** — fold the `#### Visualizations` panel names into
   `keywords` (on) or not (off). This is the plan's "chunk granularity" axis
   realized for Tier-1: panel names as term expansion. Folded into `keywords`
   (not `text`) so `text` stays the clean verbosity axis.
4. **tier_scope** — `t1` (nav docs only) ↔ `t1_t2` (also emit per-panel Tier-2
   docs). Directly targets the gold queries whose `tier_expected == "2"`.

### Spec axes deliberately NOT swept (out of scope, by design)

The iteration spec listed six axes. Two do **not** map to an embedded-doc shape
after M1-I2 and are therefore excluded (no doc-shape realization is fabricated
for them):

- **anti-examples** — a Tier-0 **prompt-block** concept (negative exemplars in
  the always-loaded prompt), not a property of an embedded grounding doc.
- **pivot-affordances** — likewise a Tier-0 prompt-block / tool-hint concept,
  not part of the `{title, text, keywords}` doc that gets embedded / BM25-ed.

Both belong to the prompt-rendering path (`render_tool_prompt`), which this
iteration's correction explicitly re-targets away from. If a future iteration
sweeps prompt-block shapes, they'd live in a *separate* sweep, not here.

## Adding a format

Drop a new `<id>.yml` here with the `FormatSpec` keys (`id`, `verbosity`,
`fields_of_interest`, `viz_panels_in_keywords`, `tier_scope`; `id` must equal
the filename stem). `list_formats()` globs `*.yml`, so it appears with no code
change. Update the table above and the test's expected-count map.

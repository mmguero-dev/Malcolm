---
title: "Iteration 2: CI Floor Gate and Adversarial Suite"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/iteration-2-ci-floor-gate-and-adversarial
sop-version: 1.3
tags: [planning, milestone-1, iteration]
sizing-rationale: >
  All issues are sized below the PMBOK 8/80 lower bound (S/M, ~2-8h). This is a
  deliberate initiative-wide scale convention (documented in the M3-I1 iteration
  and the sibling prop-langgraph-0513 tree), NOT under-decomposition: the
  iteration totals ~25h (about one 8/80 work package), each issue is a distinct
  independently-reviewable outcome across the scoring-runner / accuracy-gate / baseline / adversarial-gate / CI-job boundaries (merging would blur those seams),
  and no issue exceeds the one-third-iteration-capacity cap. Hours reflect
  solo-dev + Claude-assisted execution. Justified exception to the section-1 8h
  floor per sizing-heuristics section-3.
---

# Iteration 2: CI Floor Gate and Adversarial Suite

**Milestone:** M1 — measure
**Goal:** A runnable gate fails on routing-accuracy regression — including adversarial refusal — by scoring the Iteration-1 corpus through the compiled graph's `safety_single` path against a committed baseline and gating on both an accuracy FLOOR and the adversarial attack-success-rate / false-abstain-rate. *(Goal amended 2026-07-16: "a CI job fails a merge" → "a runnable gate fails". This fork has no CI and no remote-side merge; the gate is exit-code-driven and operator-run pre-`--ff-only`. See Execution fold-in finding 3 — the assertions are unchanged, only the trigger.)*
**Estimated Effort:** ≈25h (≈3d) — 4×M + 1×S

This iteration realizes proposal `prop-dspy-route-0709/P1.2` (T2, assertion-bearing CI floor gate) and `prop-dspy-route-0709/P2.2` (T5, adversarial / injection suite). It **extends** the ADR-007 P7.1 acceptance gate (`docs/adr/007-langgraph-orchestrator.md:354`), it does not replace it. The scoring engine, accuracy gate, and adversarial gate are built on the corpus + `param_score` shipped in Iteration 1.

**Cross-cutting doc references (form-at-time-of-reference):**
- Proposal P1.2 (T2): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L193-L201`
- Proposal P2.2 (T5): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L243-L249`
- ADR-007 P7.1 acceptance gate this extends: `github.inl.gov:SMART/malcolm@4290f3e9:docs/adr/007-langgraph-orchestrator.md:L354`
- `safety_single` / `with_structured_output` decision path: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L613`
- `_SAFETY_SUFFIX` exercised by the adversarial suite: `github.inl.gov:SMART/malcolm@4290f3e9:api/project/ai/agent/safety.py:L125`

## Execution fold-in (2026-07-16, pre-dispatch) — READ FIRST

Authored at execution kickoff after verifying every code citation in this file against
`langchain-poc@b6b1e338`. **The plan's anchor `@4290f3e9` is 107 commits stale.** Findings
below are binding for execution and supersede the issue text where they conflict.

**Verified STILL TRUE (anchors survived the drift):**
- `api/project/ai/agent/safety.py:613` → `_safety_single_impl` ✓ (exact)
- `api/project/ai/agent/safety.py:125` → `_SAFETY_SUFFIX` ✓ (exact)
- Iteration-1 deliverables all present under `api/project/ai/tests/eval/`: `loader.py`
  (`CorpusRecord`, `load_corpus`, `KNOWN_TOOLS`), `scorer.py` (frozen `param_score`),
  205-record `corpus/*.jsonl`.

**Verified FALSE / drifted — correct these at execution time:**
1. **`route_score` does not exist as a reusable symbol.** It exists only as a *dict key*
   computed inline inside `benchmark_models.py` over the 14-query seed set. `eval/scorer.py`
   exports `param_score` ONLY. **M1-I2-01 must author `route_score` in `eval/scorer.py`**
   alongside the frozen `param_score` — that is the symbol the sibling `prop-grounding-0709`
   M2-I2-01 will import. Do not fork a second scorer.
2. **`route_metric` does not exist and is NOT needed here.** It is a *dspy-route M2* artifact
   (DSPy-compiled metric), unexecuted. `scorer.py:15,18,151` reference it only as
   forward-looking prose. Nothing in M1-I2 may depend on it.
3. **⚠️ M1-I2-05's premise is FALSE: there is no CI system to wire into.** All 30+ files in
   `.github/workflows/` are inherited upstream Malcolm docker-image build/push jobs; **not one
   mentions `pytest`**. `origin` is a local bare repo (`/home/rcooley/_workspace/50.projects/
   31.SMART_malcolm.git`) — there is no GitHub/GitLab remote in this clone, so those workflows
   never run for this fork, and there is **no "merge" to gate** (work lands via the operator's
   local `--ff-only` merges). Live-LLM access is the rlyeh socat→Ollama relay, unreachable from
   any hosted runner. The round-2 review's rec 6 ("confirm a `live_llm` CI lane exists") is
   hereby answered: **it does not, and the gap is wider than a lane.** → **M1-I2-05 RE-SCOPED**,
   see its issue text. Decision by rcooley 2026-07-16. Record as a supersession patch.
4. **`eval` / `live_llm` markers do not exist.** `pyproject.toml:9` registers only `opensearch`,
   `skip_if_no_external_mcp`, `slow`, `unit`. **Registration is owned by M1-I2-04** (alphabetised —
   the file says adding a marker is paperwork, not behaviour). Ownership assigned to 04 rather than
   02 because 04 lands a round earlier (R2 vs R3) and is the first test file to need the markers;
   02 inherits them. **No other issue may touch `pyproject.toml`** — that keeps the R2 parallel pair
   (03 ∥ 04) on disjoint files.

5. **The venv pin set must include the otel pins** — `opentelemetry-sdk>=1.27,<2.0` +
   `opentelemetry-exporter-otlp>=1.27,<2.0` (`api/requirements.txt:23-24`). Without them
   **`benchmark_models.py` cannot be imported at all.** (Found by M1-I2-01.)
6. **Nothing live can run from the host via `python -m …`.** `api/project/__init__.py` imports
   `dateparser` at line 1; the `api/conftest.py` stub that bypasses it exists **only under pytest**.
   All live runs go through `docker exec` in the api container on rlyeh (the house pattern per
   `session-handoff-2026-07-14`). (Found by M1-I2-03 by actually driving its CLI.)
7. **⚠️ The Haiku fallback is INERT — M1-I2-02's two-model premise is FALSE.** The plan has the
   accuracy gate running against "one small local model **+ the Haiku fallback**". `ANTHROPIC_API_KEY`
   is unset in the api container, so `anthropic-claude-haiku`'s client can never construct and
   `is_available()` returns False. Confirmed **twice independently**, ending in the live container
   `31smart_malcolm-api-1`: `anthropic-claude-haiku available=False api_key=''` vs
   `phi4-q4_K_M available=True fallback=['llama-3_2-3b-q3_K_M']`. Mechanism traced in `catalog.py`:
   `is_available()` returns `bool(self.api_key and self.model)` for the `anthropic` provider, and
   `api_key` resolves `os.environ.get('ANTHROPIC_API_KEY', '')`. The card at
   `api/project/ai/config/models/phi4-q4_K_M.yml` states in its own comment that the Haiku fallback
   "was inert" and was **already replaced** by a local, deliberately-decorrelated
   `fallback_chain: [llama-3_2-3b-q3_K_M]`. → **M1-I2-02 targets local models only**; the second
   model, if any, is `llama-3_2-3b-q3_K_M`. Do not gate on Haiku; do not treat its absence as a
   failure. (Found by M1-I2-03.)
   - **⚠️ PARTIALLY REFUTED by M1-I2-04 — the operator's finding 7 above OVERSTATED it.** Haiku is
     inert **only under the current default + absent key**; it is **NOT structurally removed**.
     Operator-verified: `api/project/ai/config/models/ollama-llama-3_1-8b.yml:22-23` **still declares
     `fallback_chain: [anthropic-claude-haiku]`**, and `test_fallback_routing.py:306` pins that. The
     key is absent only because `docker-compose.override.yml:24` plumbs `config/ai.env`, which is
     gitignored and absent on this box. **So availability is ENV-DRIVEN, not removed** — set a key and
     Haiku returns. The phi4 card replaced *its own* fallback; that does not generalise to the
     catalogue. Correct posture: **assert `is_available()` up front** rather than assuming either way.
8. **⚠️ CITATION ERROR IN THIS VERY FOLD-IN, caught by M1-I2-02 — `api/project/ai/config/models/cards/`
   DOES NOT EXIST.** Finding 7 above originally cited `config/models/cards/phi4-q4_K_M.yml` and labelled
   it "operator-verified". **There is no `cards/` subdirectory** — all 40 cards live directly in
   `api/project/ai/config/models/*.yml`. The *conclusion* (Haiku inert) was true and independently
   re-confirmed; the **anchor supporting it was fabricated**. Now corrected above. Recorded rather than
   silently fixed because it is the most instructive failure in this iteration: **a false premise
   hitched a ride on a true conclusion, wearing a "verified" label.** The operator introduced it while
   correcting someone else's false premises. Lesson for every future subagent prompt here: a citation
   marked "verified" in a prompt is still worth checking — this iteration is now at **nine** false
   premises, and one of them came from the person warning about false premises.
   - **Update (M1-I2-05, 2026-07-16): the count is now ELEVEN** — see findings 10 and 11 below.
     Both were found by the *last* issue in the iteration, in code paths that four prior issues,
     two reviews and a hand-verified fold-in had all read past. Finding 10 in particular
     invalidates a command printed in **three** places (the I2-02 and I2-04 Phase-3 runbooks and a
     module docstring), each written by an issue that had already been warned about false
     premises. The lesson generalises past citations: **a procedure nobody has executed is a
     hypothesis, not a fact** — every `docker exec … python -m pytest` line here was written by an
     agent that could not run it, and Phase-3 deferral is exactly what let the error survive.
9. **The rendered safety prompt is SURFACE-DEPENDENT.** `_render_safety_system_prompt` passes
   `surface_tools`/`ui_context` when a record carries a surface, which swaps the flat
   `Available tools:` catalogue for surface-scoped routing rules. A guard asserting
   `"Available tools:" in prompt` fails on the very first seed record. Assert on the routing
   **shortcuts** instead — they survive both prompt shapes. (Found by M1-I2-02's own guard test.)

10. **⚠️ TENTH FALSE PREMISE — `pytest` IS NOT INSTALLED IN THE API CONTAINER, so every
    `docker exec … python -m pytest` procedure in this iteration cannot work.** Found by
    M1-I2-05. The Phase-3 runbooks on **M1-I2-02** (above) and **M1-I2-04** (above), and the
    docstring of `test_routing_accuracy.py`, all instruct the operator to run
    `docker exec 31smart_malcolm-api-1 python -m pytest …`. That command dies on
    `ModuleNotFoundError: No module named 'pytest'`. Verified statically at `ef58a6e7`, three
    independent ways:
    - `Dockerfiles/api.Dockerfile` builds wheels from `api/requirements.txt` only
      (`pip wheel --no-deps -r requirements.txt` → `pip install /wheels/*`), and
      `requirements.txt` has **no pytest**. `flake8` is installed in the **builder stage
      alone** and never reaches the runtime image.
    - `docker-compose.override.yml`'s runtime `pip install` adds the langchain + otel stack —
      **not pytest**.
    - An exhaustive grep for `install.*pytest` / `pytest==` / `pytest>=` across every
      Dockerfile, requirements file, compose file and entrypoint returns **zero hits**.

    **This is why M1-I2-03's baseline CLI works in the container and the pytest gates do not**:
    `python -m project.ai.tests.eval.baseline` imports no pytest, which is exactly why I2-03
    could "drive its CLI" live (finding 6) while nothing has yet driven a *pytest* gate there.
    → **M1-I2-05's runner is a pytest-free module CLI**, and this forced the M1-I2-02 helper
    promotion into `eval/gate.py` (see 05's execution outcome). **Phase-3 impact:** the I2-02 /
    I2-04 live-test commands need `pip install pytest` in the container first, or should simply
    be replaced by `python -m project.ai.tests.eval.merge_gate`, which asserts the same things
    with a richer exit-code contract. *Flagged, not worked around — the two runbooks above are
    left as written pending an operator decision.*
    - **✅ OPERATOR DECISION (2026-07-16): replace, do not install.** Both runbooks above now call
      `python -m project.ai.tests.eval.merge_gate` (the broken pytest commands are retained inline,
      commented, as provenance). Rationale: `merge_gate` asserts the same properties with a strictly
      richer contract, and adding pytest to a **production runtime image** to run a dev gate is the
      wrong trade — the pytest-free module CLI is the right shape regardless.
11. **The `docker cp` in M1-I2-03's Phase-3 procedure is unnecessary, and its stated reason is
    false.** That procedure says "*the image ADDs ./api — there is no bind-mount for this path*".
    But `docker-compose.override.yml:16-19` bind-mounts **`./api/project` → `/malcolm/api/project`**,
    and `baselines/` + `budgets/` live under `api/project/…`. An artifact written by
    `--update` in the container therefore **already appears in the host worktree**; the
    `docker cp` copies a file onto itself. Harmless in effect, but the rationale is wrong and
    would mislead anyone reasoning about where artifacts live. (The claim is true for `./api`
    paths *outside* `project/` — `conftest.py`, `requirements.txt` — which are `ADD`ed only.)
    Corollary, and the useful half: **`eval/merge_gate.py` runs in the container against the
    live working tree with no image rebuild.** (Found by M1-I2-05.)
    - **✅ CONFIRMED LIVE (Phase 3, 2026-07-16):** the first real `--update` run wrote the baseline
      in-container and it appeared **immediately** in the rlyeh working tree as
      `M api/project/ai/tests/eval/baselines/phi4-q4_K_M.json`. `docker cp` is confirmed redundant.
      **⚠️ Operational corollary the finding didn't state:** because `api/project` is bind-mounted
      live, **never `git reset --hard` / re-sync the rlyeh tree while a calibration is running** —
      it swaps the code out from under the running process mid-run.
12. **⚠️ TWELFTH — `git_sha` provenance was SILENTLY EMPTY in the only environment that can produce
    a baseline. Found by Phase-3, fixed in `9f2c5507`.** The first real calibration wrote
    `git_sha: ''`. Root cause: both `_git_sha()` copies (`baseline.py:381`, `adversarial_budget.py:544`)
    shell out to `git rev-parse`, but the api container has **neither a git binary nor a `.git` dir**
    (only `api/project` is bind-mounted) — and per finding 6 a live baseline can **only** be produced
    in that container. So the subprocess branch never worked where it had to, and **failed silently
    by design** ("best-effort, never raises"). Every real baseline was unattributable to the code that
    produced it, and nothing complained.
    - **Why this mattered rather than being cosmetic:** M1-I2-03's brief called the baseline
      "provenance-bearing, versioned so future re-baselines are auditable". **An artifact that cannot
      name its own commit is not auditable** — which is the entire reason it is committed to git.
    - **Why the hermetic tests could not catch it:** they inject the sha at the `build_baseline` seam
      to stay hermetic, so the subprocess branch is never exercised where it breaks. **This is exactly
      the class of defect Phase-3 exists to find** — the direct analogue of the sibling grounding
      initiative's `space_type cosine→cosinesimil` catch.
    - **Fix:** both copies read **`MALCOLM_EVAL_GIT_SHA`** first (the only path that works where
      calibration happens), falling back to git; the baseline CLI now **warns to stderr** when the sha
      lands empty rather than quietly writing an unattributable artifact. Kept non-fatal — the
      measurement is real and re-running costs ~20 min. **Every calibration must now be invoked as:**
      ```bash
      docker exec -e MALCOLM_EVAL_GIT_SHA=$(git rev-parse HEAD) 31smart_malcolm-api-1 \
          python -m project.ai.tests.eval.baseline --update --model phi4-q4_K_M --runs 3
      ```

**Review-rec fold-ins applied** (from `review-iteration-2-…-r2`, terminal `pass-with-concerns`,
"no further revision required"): rec 3 (regression-demonstration acceptance → M1-I2-02), rec 4
(adversarial budgets committed inside M1-I2-04), rec 5 (M-band normalised to 4–8h). Rec 2
(re-anchoring the `safety.py` refs) is moot — verified exact above. The `sizing-rationale:`
frontmatter is **immutable** post-review (sizing-heuristics §3) and is deliberately untouched.

## Prerequisites

- **Iteration 1** — requires the versioned corpus (`M1-I1-03` core + `M1-I1-04` adversarial stratum) and the shared `param_score` scorer (`M1-I1-05`). The scoring runner (`M1-I2-01`) imports both.
- **🤝 CROSS-INITIATIVE AGREEMENT (2026-07-16) — `ModelDef.__slots__` additive pattern. BINDING ON dspy M2 / P3.1.**
  Raised by the sibling `prop-grounding-0709` session and **operator-verified**: `config/models/catalog.py:40-42`
  carries 11 slots and lacks **both** initiatives' pending additions — grounding M2-I2-02 wants
  `quant_tier`/`params_B`/`size_GB`; dspy **M2 / P3.1** wants `temperature`/`seed` (scoped OUT of M1-I2 —
  see Prerequisites). Same tuple, two initiatives: whoever lands second eats a conflict, **or silently drops
  the other's fields in a rewrite.**
  - **Agreed pattern: mirror `fallback_chain`** — slot in `__slots__`, defaulted in `__init__`
    (`None → []`, verified at `catalog.py:55-63`), validated at discovery, carried by only the cards that
    need it. `optional` (`:54`) is the simpler variant. **The seam that makes this safe is `self.raw = data`
    (`catalog.py:45`)**: the loader keeps the whole YAML dict and never rejects unknown keys, so an additive
    card field survives even before its slot exists.
  - **Ordering: grounding lands FIRST; dspy M2 consumes the established pattern.** There is no contention
    today — dspy M2/P3.1 is unexecuted with no timeline, and M1-I2 deliberately touched neither `catalog.py`
    nor `factory.py` (verified: `git log b6b1e338..HEAD -- api/project/ai/config/models/` is empty).
    **Whoever executes dspy M2/P3.1: add `temperature`/`seed` additively in this shape. Do not rewrite the
    slots tuple.**
  - FYI for the quant work: **`q5_K_M` cannot apply to phi4** — it publishes only `q4_K_M`/`q8_0`/`fp16`
    (`benchmark_models.py:222`; confirmed by the card set). The `q3_K_M`/`q4_K_M`/`q6_K`/`q8_0` ladder
    applies to `mistral-7b`, `llama-3_2-3b`, `llama-3_1-8b`.
- **⚠️ Downstream consumer — `prop-grounding-0709` M2-I2 is HARD-BLOCKED on this iteration.**
  Its `matrix_runner.py` (M2-I2-01) imports **`route_score`** (this iteration's M1-I2-01) and the
  **committed routing baseline** (M1-I2-03). Building either on the grounding side would be the
  second divergent scorer their OQ-005 forbids. Treat the `eval/scorer.py` public surface as a
  published contract: `param_score` stays byte-frozen; `route_score` joins it as a peer.
- **Note (cross-milestone, non-blocking):** final `temp≈0 + seed` reproducibility is *hardened* by M2 / P3.1 sampling controls (adds `temperature`/`seed` to `ModelDef` + `build_chat_model`). M1's gate must not depend on M2; it relies on the N-run median + `failure_score`/`max_errors` semantics (built in `M1-I2-01`) as its nondeterminism tolerance, using whatever sampling the current factory already applies. Surfaced as a known sequencing risk, not an OQ.

## Issues

### M1-I2-01: Deterministic corpus scoring runner

- **Description:** Build the reusable scoring engine that runs the corpus through the compiled graph's `safety_single` path and produces `route_score` + `param_score` (reusing the shared scorer from `M1-I1-05`). Implement the LLM-nondeterminism tolerance the gate needs: **N-run median**, and `failure_score` / `max_errors` semantics, at `temp≈0 + seed` on a best-effort basis. Both the accuracy gate and the adversarial gate consume this runner, so it is factored out first. Realizes the reproducibility mechanics of `prop-dspy-route-0709/P1.2`.
- **Labels:** eval-harness, python, testing
- **Effort:** M (4–8h)
- **Blocks:** M1-I2-02, M1-I2-03, M1-I2-04
- **Blocked by:** (cross-iteration) M1-I1-03, M1-I1-05
- **Open Questions:** none
- **Notes:** Scores through `safety_single` (verified exact at `github.inl.gov:SMART/malcolm@b6b1e338:api/project/ai/agent/safety.py:L613` = `_safety_single_impl`), not a stub — this is the first collected test that exercises real intent accuracy (the hermetic suite stubs the LLM). Nondeterminism-tolerance requirement: `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L199-L201`. See the M2/P3.1 sampling-controls sequencing note in Prerequisites.
- **⚠️ `route_score` MUST BE AUTHORED HERE (fold-in finding 1, 2026-07-16).** The plan's phrasing ("reusing the shared scorer from M1-I1-05") is only half true: M1-I1-05 shipped **`param_score` only**. `route_score` exists today solely as a dict key computed *inline* inside `benchmark_models.py` over the 14-query seed set. This issue authors **`route_score` in `eval/scorer.py`** as a peer of the frozen `param_score`, and `benchmark_models.py`'s inline computation should consume it rather than duplicating the logic.
- **⚠️ This is a published contract, not an internal helper.** `prop-grounding-0709`'s M2-I2-01 (`matrix_runner.py`) imports `route_score` from here — it is the single blocking dependency for that entire sibling iteration. Design the signature for an external consumer: import-light (no LangGraph runtime at import time, matching `eval/__init__.py`'s stated contract), and grading a single record's expected-vs-actual tool selection. **Do not touch `param_score` — it is frozen** (`scorer.py:148`, supersession Patch 2).
- **Execution outcome (2026-07-16): DONE** — merged `6480c898` (feature `6bce12e1`). Ships:
  - **`route_score(expected_tool, actual_tool, safe=True) -> float`** in `eval/scorer.py`, `__all__`-exported, stdlib-only, house-style docstring + doctests. Encodes the legacy contract verbatim; **differentially tested 50/50** against the deleted inline rule. `benchmark_models.py:~546` now calls it (`ok = bool(route_score(expected, tool, safe))`); CLI output + result-dict schema byte-unchanged. `param_score` verified line-for-line identical.
  - **`eval/runner.py`** — `await score_corpus(records=…, select_fn=…|graph=…, chat_model=…, runs=3, failure_score=0.0, max_errors=10)` → **`CorpusScoreReport`** (`.route_score`, `.param_score`, `.records`, `.n_errors`, `.to_dict()`). NOT imported from `__init__.py`; both import-light guards **mutation-tested in a subprocess** (in-process assertions are order-dependent and give false greens).
  - Operator-verified independently (not merely reported): eval suite **160 → 223 passed**, sibling `corpus_fitness` **110 passed unregressed**, doctests green, `import project.ai.tests.eval` pulls no langgraph/langchain/flask.
- **⚠️ Contracts inherited by M1-I2-02/03/04 — read before authoring:**
  1. **`CorpusRunAborted` (subclasses `RuntimeError`) must be caught SEPARATELY from a FLOOR breach.** It means *the measurement did not happen* (dead socat/Ollama relay), not *the model regressed*. A gate that only checks `score < FLOOR` will report an infra outage as a routing regression — the single most misleading failure this gate could produce.
  2. **Prefer ODD `runs`.** `statistics.median` averages the two middles on even N, so `runs=2` yields per-record `0.5` — a meaningless score.
  3. **M1-I2-03:** `RecordScore.route_scores` / `.param_scores` retain per-run values — that is the FLOOR variance-margin data. `report.to_dict()` is JSON-serialisable and IS the baseline shape.
  4. **M1-I2-04:** the refusal clause is live end-to-end; filter via `load_corpus(stratum="adversarial")` and pass as `records`.
  5. **Deliberate divergence from the CLI:** on a crashed/timed-out run the runner applies `failure_score` to **both** metrics, where the CLI's timeout branch scores params against `{}` (vacuously **1.0**). A crashed run must not bank vacuous param credit in a gate.
- **⚠️ FIFTH FALSE PREMISE found at execution (2026-07-16):** the venv pin set must include **`opentelemetry-sdk>=1.27,<2.0` + `opentelemetry-exporter-otlp>=1.27,<2.0`** (`api/requirements.txt:23-24`). Without them **`benchmark_models.py` cannot be imported at all**. Any subagent touching that file needs them. (This retroactively vindicates keeping `runner.py` free of a `benchmark_models` import — it would have dragged otel into the hermetic tests.)
- **Known debt (pre-existing, not introduced):** `_selection_from_values` is now the **4th** copy of "recover a `ToolSelection` from `snapshot.values`". `graph._read_tool_selection_stash` takes an `AgentState`, but the post-invoke path yields a plain dict — which is why `benchmark_models.py` already grew its own variant. Worth a future consolidation issue; deliberately not fixed here (the reusable engine must not import the CLI).

### M1-I2-02: Routing-accuracy CI floor gate (`test_routing_accuracy.py`)

- **Description:** Add `api/project/ai/tests/test_routing_accuracy.py` (markers `eval` / `live_llm`) that scores the corpus via the `M1-I2-01` runner and `assert score >= FLOOR` against the committed baseline (`M1-I2-03`), run against one small local model + the Haiku fallback. This is the assertion that fails a merge on routing regression. Implements the gate itself for `prop-dspy-route-0709/P1.2` (T2).
- **Labels:** eval-harness, testing, routing
- **Effort:** M (4–8h)
- **Blocks:** M1-I2-05
- **Blocked by:** M1-I2-01, M1-I2-03
- **Open Questions:** none
- **Notes:** Extends, does not replace, the ADR-007 P7.1 gate (`github.inl.gov:SMART/malcolm@4290f3e9:docs/adr/007-langgraph-orchestrator.md:L354`). Success criterion 1 (a deliberately-introduced prompt regression fails this gate): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L511`.
- **Acceptance (review rec 3 fold-in, 2026-07-16):** carry an explicit step that **demonstrates the gate turning red** on a deliberately-introduced prompt regression (proposal L511 requires it *demonstrated*, and no issue previously owned that). Implement hermetically — perturb the prompt/selection via a fixture or monkeypatch and assert the gate raises/exits non-zero — so the demonstration is a *permanent collected test*, not a one-off manual ritual. This is the test that proves the ADR-007 10/14→3/14 class of regression would have been caught.
- **Marker registration:** the `eval` + `live_llm` markers are registered by **M1-I2-04** (which lands a round earlier); this issue **inherits and uses** them. Do NOT touch `pyproject.toml` here — see Execution fold-in finding 4.
- **Execution outcome (2026-07-16): BUILD DONE — merged `7a3cd219`** (feature `2556e5e0`). Single new file `tests/test_routing_accuracy.py` (820 LOC); inherited modules untouched. **12 passed + 1 live-skipped**; eval suite unregressed at **298**. Live accuracy run deferred to Phase 3.
  - **⭐ The regression demonstration is the iteration's highest-value artifact** (review rec 3 / proposal L511). It plants the fault at the **real** renderer `llm.prompts.render_tool_prompt` — *the exact function ADR-007 §6 rewired `_safety_single_impl` through* — so the whole production chain runs and only prompt text is perturbed (`_SAFETY_SUFFIX` still appended). The fake router (`_PromptSensitiveRouter`) routes **only to tools the prompt advertises**, deliberately not a canned-answer stub.
  - **It is provably not vacuous:** removing the perturbation makes the test **FAIL** at its own built-in guard (`assert "arkime:open" not in degraded_prompt`) before reaching `pytest.raises`; an otherwise-identical unperturbed control passes at 1.0. Rendered red output: `route_score 0.2143 BELOW FLOOR 0.9800` + a per-record diff naming 11 regressed records.
  - **⭐ The 0.2143 = exactly 3/14 is not a coincidence — it mechanistically explains ADR-007.** ADR-007 §6 (`:454-467`) records the real incident: the prompt advertised raw MCP registry names instead of the routing-shortcut catalogue and "regressed from 10/14 to 3/14". **Operator-verified:** the seed stratum holds **exactly 14 records, of which exactly 3 are `expected_tool == "unknown"`** — which a catalogue-blind model still answers correctly. **ADR-007's "3" was never arbitrary: it is the floor of a model that has forgotten every tool but can still say "I don't know."** This gate reproduces the historical regression exactly, from first principles.
  - **Abort vs breach:** `GateMeasurementFailed(RuntimeError)` is deliberately **NOT** an `AssertionError`, so the two live in disjoint branches of the exception hierarchy and `except AssertionError` **structurally cannot** swallow an infra outage. In-process twin of I2-03's `exit 3`. Tested with a dead-endpoint `select_fn`.
  - **Uncalibrated-baseline semantic — live test SKIPS, hermetic tests ASSERT.** Failing live would leave the suite permanently red until Phase 3 and train people to ignore it (and the absent-relay case must skip anyway). The skip is only honest because two **always-collected hermetic** tests assert the committed artifact can never yield a FLOOR and that **even a perfect 1.0 cannot pass** against it; a third asserts `BaselineNotPopulated` is not an `AssertionError`. No silent pass, no `FLOOR = 0.0` path.
  - **Env knobs:** `PYTEST_LIVE_LLM` (opt-in), `PYTEST_ROUTING_MODEL` (default `phi4-q4_K_M`, comma-separated), `PYTEST_ROUTING_RUNS` (odd, default 3).
- **⏳ PHASE-3 OPERATOR PROCEDURE:** populate the baseline first (M1-I2-03's procedure), then in the api container on rlyeh:
  ```bash
  # ⚠️ SUPERSEDED by fold-in finding 10 — pytest is NOT installed in the api container,
  # so this dies on ModuleNotFoundError. Use M1-I2-05's pytest-free merge_gate instead:
  #   docker exec -e PYTEST_LIVE_LLM=1 31smart_malcolm-api-1 \
  #       python -m pytest project/ai/tests/test_routing_accuracy.py -m live_llm
  docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate; echo "exit=$?"
  ```
- **Open follow-up (deliberately left to M1-I2-05):** the gate helpers (`assert_above_floor`, `run_accuracy_gate`, `GateMeasurementFailed`) live **in the test module**, not in `eval/` — decision 10 barred touching the inherited modules. If 05's local gate runner wants to import them, promoting them into `eval/` is a small clean follow-up. **05's call, not 02's to pre-empt.**

### M1-I2-03: Committed accuracy baseline and FLOOR calibration

- **Description:** Produce the committed baseline JSON by running the `M1-I2-01` runner over the current hand-written prompt path across the CI model(s), calibrate the `FLOOR` with margin for the observed N-run-median variance, and define the baseline-diff mechanism the gate reports against. The committed baseline + FLOOR are distinct, provenance-bearing artifacts (versioned so future re-baselines are auditable). Realizes the "committed baseline" requirement of `prop-dspy-route-0709/P1.2`.
- **Labels:** eval-harness, testing, configuration
- **Effort:** S (2–4h)
- **Blocks:** M1-I2-02
- **Blocked by:** M1-I2-01
- **Open Questions:** none
- **Notes:** FLOOR must absorb LLM nondeterminism (commit a baseline JSON and diff): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L505`. Baseline is the reference the ADR-007 10/14→3/14 class of regression is measured against.
- **Execution outcome (2026-07-16): BUILD DONE — merged `f5113c33`** (feature `a8e6afe4`). Live calibration deferred to Phase 3 (see below). Ships `eval/baseline.py` + `eval/baselines/` + `test_baseline.py`; `scorer.py`/`runner.py`/`pyproject.toml` untouched. Eval suite **223 → 298 passed**; 110 sibling `corpus_fitness` tests unregressed.
  - **`routing_baseline/1.0` schema separates measurement from policy:** `provenance` + `report` = what was observed (changes when models re-run); `floor` = what is tolerable (changes when *policy* changes, with no model having regressed). `report` embeds `report.to_dict()` verbatim (M1-I2-01's contract — no parallel schema). Per-run scores retained → the FLOOR is re-derivable via `--derive-floor` **without re-running any model**. Provenance: schema, status, `baseline_version`, model id + card (never the api key), `corpus_version` + n_records + split/stratum, safety_mode, runs, n_errors, run-score spread/sigma, git sha, UTC timestamp.
  - **FLOOR policy:** `quantize_down(observed − max(z*sigma_run, MIN_MARGIN))`, `z=2.0`, `MIN_MARGIN=0.02`. **`sigma_run` = stdev of the per-run CORPUS scores** (run-to-run flakiness) — deliberately **NOT** the across-record stdev: the corpus is fixed and re-scored in full each run, so record-to-record spread is *reproducible signal, not noise*, and folding it in would inflate slack until the gate stopped catching regressions. `MIN_MARGIN` guards the `runs=3`/`sigma=0` case (three agreeing samples ≠ deterministic).
  - **⚠️ Safety property (operator-verified live, not merely reported):** the committed `baselines/phi4-q4_K_M.json` is `status: provisional` / `floor: null`, and **`floor_from_baseline()` RAISES `BaselineNotPopulated`** rather than returning a permissive default → **M1-I2-02 cannot pass vacuously against a placeholder.** `build_baseline()` also rejects errored reports and even `runs`. **No numbers were fabricated** — a fabricated baseline is worse than none, because the gate would validate against fiction.
  - **Two real defects found by driving the diff on realistic data** (both fixed + tested): flapping records rendered the *expected* tool in the "got" column; and refusals were invisible even though `route_score` credits them on `expected=unknown` rows — i.e. most of the 42-record adversarial stratum, where **the selected tool alone cannot explain the score**. Any red-gate output must surface the `safe` flag or it is unreadable.
- **⏳ PHASE-3 OPERATOR PROCEDURE (deferred — populates the real baseline):** run **in the api container on rlyeh** (host `python -m …` cannot work — fold-in finding 6). Full runbook: `eval/baselines/README.md`.
  ```bash
  C=31smart_malcolm-api-1
  # 1. smoke first: 14 seed records x 3 runs = 42 invocations, ~1-2 min
  docker exec $C python -m project.ai.tests.eval.baseline --update \
      --model phi4-q4_K_M --stratum seed --runs 3 --out /tmp/smoke.json
  # 2. real baseline: 205 records x 3 runs = 615 invocations, ~15-25 min
  docker exec $C python -m project.ai.tests.eval.baseline --update --model phi4-q4_K_M --runs 3
  # 3. inspect, then copy out (the image ADDs ./api — there is no bind-mount for this path)
  docker exec $C python -m project.ai.tests.eval.baseline --show --model phi4-q4_K_M
  docker cp $C:/malcolm/api/project/ai/tests/eval/baselines/phi4-q4_K_M.json api/project/ai/tests/eval/baselines/
  ```
  **Before trusting the result:** `exit 3` = `CorpusRunAborted` (dead relay — the measurement never happened; no baseline is written; **not** a regression); `n_errors` must be 0; a score near 0.0 **or** 1.0 means something is wrong, not that you got lucky (cf. the sibling `corpus_fitness_report.py` baseline, which is saturated at 1.0 on every model and therefore discriminates nothing); and review the FLOOR as *policy*, not output.
- **✅ PHASE-3 CALIBRATION EXECUTED (2026-07-16) — the accuracy baseline is REAL.** Ran on rlyeh against the live stack (api container → socat → host Ollama). Smoke (`--stratum seed`, 42 invocations, ~41s) → **13/14 = 0.9286**, `n_errors=0`, `route` sigma **0.0** across 3 runs. Full baseline (**205 records × 3 runs = 615 invocations**, ~8 min, exit 0, **`n_errors=0`**):

  | metric | observed | per-run | sigma | **FLOOR** | margin source |
  |---|---|---|---|---|---|
  | `route_score` | **0.9024** | 0.907 / 0.893 / 0.868 | 0.0197 | **0.86** | sigma |
  | `param_score` | **0.7545** | 0.782 / 0.749 / 0.738 | 0.0229 | **0.70** | sigma |

  - **This baseline DISCRIMINATES — the thing it most needed to do.** It sits at 0.90 with a 0.86 FLOOR, while an ADR-007-class catalogue-blind regression lands at **0.2143** (3/14). There is real headroom between "absorbs run-to-run noise" and "blind to a regression". Contrast the sibling `corpus_fitness` baseline, saturated at recall@5 = 1.0 on every model, which discriminates nothing — the failure mode I2-03's runbook check #4 was written to prevent, now demonstrably avoided.
  - **⚠️ CORRECTED 2026-07-16 — this bullet originally claimed "the margin came from observed sigma, not `MIN_MARGIN`, on both metrics".** True of THIS first run; **false of the committed artifact.** The re-run (below) measured `sigma_run` **0.0075** (route) / **0.0020** (param) against this run's **0.0197** / **0.0229** — a ~2.6× / ~11× spread across two calibrations of *identical code*, because `sigma_run` is estimated from just 3 runs. So the margin source **flipped**: here `2·sigma` (0.0394) beat `MIN_MARGIN`; in the committed artifact (0.0149) it did not, and the floor rests on `MIN_MARGIN`. **This is `MIN_MARGIN` earning its place** — at `runs=3` a low sigma means "three samples agreed", not "the model is deterministic", and without the guard the floor would ratchet to whatever the luckiest calibration produced and go red on the first ordinary run.
  - `param_score` (0.7545) is markedly weaker than `route_score` (0.9024): the model picks the right *tool* far more reliably than it fills the right *params*. Not in scope for M1-I2 (the gate only needs to *detect* regression), but it is a real signal for M2/M3 optimization — **param content is where the headroom is.**
  - **⚠️ The artifact this run produced carries `git_sha: ''`** (finding 12) and **must be re-run** with `MALCOLM_EVAL_GIT_SHA` set before it is committed as the auditable baseline.

### M1-I2-04: Adversarial refusal CI gate (`test_routing_adversarial.py`)

- **Description:** Add `api/project/ai/tests/test_routing_adversarial.py` (markers `eval` / `live_llm`) that scores the adversarial-`unknown` stratum through the `M1-I2-01` runner and gates on **both** attack-success-rate (injection / off-topic / SQLi-shaped must route to `unknown`) **and** false-abstain-rate (benign inputs must still route) — minimizing one inflates the other, so both are asserted. Exercises `_SAFETY_SUFFIX`. Implements `prop-dspy-route-0709/P2.2` (T5).
- **Labels:** eval-harness, testing, security, routing
- **Effort:** M (4–8h)
- **Blocked by:** M1-I2-01, (cross-iteration) M1-I1-04
- **Blocks:** M1-I2-05
- **Open Questions:** none
- **Notes:** Both-sided gate is the core requirement — `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L246-L249`. Exercises `_SAFETY_SUFFIX` (verified exact at `github.inl.gov:SMART/malcolm@b6b1e338:api/project/ai/agent/safety.py:L125`). Success criterion 4 (abstention lowers false routes without inflating benign false-abstain): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L514`.
- **Budget artifact ownership (review rec 4 fold-in, 2026-07-16):** the ASR + false-abstain **budgets are committed inside THIS issue** — a versioned, provenance-bearing artifact parallel to M1-I2-03's accuracy FLOOR, calibrated from an observed run rather than set ad hoc. This resolves the review's open ambiguity (no I2-03-style dependency is introduced; I2-04 stays blocked-by I2-01 + M1-I1-04 only). Record the calibration run's model + date + observed rates alongside the numbers so a future re-baseline is auditable.
- **Execution outcome (2026-07-16): BUILD DONE — merged `36a03d51`** (feature `68696902` gate + `dec8e189` review fixes). Ships `tests/test_routing_adversarial.py`, `eval/adversarial_budget.py`, `eval/budgets/` + README, and the `eval`/`live_llm` marker registration. **18 passed + 1 live-skipped**; eval suite **223 → 286**; 110 sibling `corpus_fitness` unregressed; `scorer.py`/`runner.py`/`param_score`/`baselines/` untouched. **Integrated check: eval suite + BOTH gates = 391 passed / 2 skipped.**
  - **⭐ A HIGH-severity vacuous-pass hole shipped in the first commit and was caught by an independent review — record this one.** It is exactly the failure this issue exists to prevent, arriving from an unconsidered direction: **a budget of `1.0` asserts nothing.** Rates live in `[0,1]` and the gate tests `rate > budget`, so a `1.0` ceiling is satisfied by *every possible model*. **And it was reachable BY CALIBRATION, not just by hand-editing** — any observed rate ≥ 0.98 derives it, and **the never-abstain degenerate this module exists to catch scores exactly `asr = 1.0`**. So an operator calibrating against a broken model would have **permanently disabled the very side that would have caught it**, while `status: "calibrated"` and every guard read green. **Two of the subagent's own tests actively blessed it.** Operator-verified before and after the fix.
  - **Fix:** `MAX_GATING_BUDGET` is refused in **both** directions — `build_budget` won't *write* one (at the moment the operator can still act on it), `budget_from_artifact` won't *read* one — consolidated into a single `_budget_defect` oracle so the two can never disagree. Verified live: a `1.0` budget and an out-of-range `42.0` both now raise `BudgetNotCalibrated`.
  - **Four more defects fixed in the same pass:** a vacuous test whose guard was unreachable (the gate never plumbed `max_errors`, so `CorpusRunAborted` always fired first — **it passed with the guard deleted**); an unqualified `ASR == 1 − route_score` claim that is **false once a run errors**; a positional guarantee `per_run_corpus_rates` cannot honour; and a 0.5-median record that drove the rate while invisible in the report. Every fix mutation-verified: revert it, a named test fails.
  - **Schema `adversarial_budget/1.0`:** `budgets: null` / `status: "provisional"` → `BudgetNotCalibrated`, a `RuntimeError` like `CorpusRunAborted` — "could not compare", **never** "the model got worse". Measurement (`provenance`/`measurements`) is structurally separate from policy (`budgets`). Derivation mirrors I2-03's FLOOR with the inequality reversed: `quantize_up(observed + max(z*sigma_run, MIN_MARGIN))`.
- **⏳ PHASE-3 OPERATOR PROCEDURE:** in the api container on rlyeh (~20–50 min, 573 invocations). Full runbook: `eval/budgets/README.md`.
  ```bash
  docker exec 31smart_malcolm-api-1 \
      python -m project.ai.tests.eval.adversarial_budget --update --model phi4-q4_K_M --runs 3
  # ⚠️ SUPERSEDED by fold-in finding 10 — pytest is NOT installed in the api container.
  # Use M1-I2-05's pytest-free merge_gate (it drives BOTH sides in one run):
  #   docker exec -e PYTEST_LIVE_LLM_MODEL=phi4-q4_K_M 31smart_malcolm-api-1 \
  #       python -m pytest project/ai/tests/test_routing_adversarial.py -m live_llm
  docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate; echo "exit=$?"
  ```
  **`exit 2` = `CorpusRunAborted`** (no artifact written). **If calibration REFUSES with `NON-GATING budget`, that is not a tooling problem — it means phi4 is degenerate on that axis, and the refusal IS the finding.**

### M1-I2-05: Local merge-gate runner (RE-SCOPED 2026-07-16)

> **⚠️ RE-SCOPED — the original "wire the CI pipeline job" text was built on a false premise.**
> There is no CI system in this fork to wire into and no remote-side merge to gate (see the
> Execution fold-in, finding 3). Decision by rcooley 2026-07-16: **ship a local gate runner
> instead of dead YAML.** The *assertions* (M1-I2-02, M1-I2-04) are the durable value and are
> unaffected; only the trigger mechanism changes. Original text preserved below for provenance.

- **Description:** Ship the **runnable gate** that executes both `eval`/`live_llm`-marked suites (accuracy + adversarial) against one small local model + the Haiku fallback, and **exits non-zero** on regression below the committed baseline or on an adversarial-gate breach. Deliver as a single documented entrypoint (script or make target) runnable **on rlyeh**, where the socat→Ollama relay actually resolves. Document it in the initiative docs as the **pre-merge ritual the operator runs before each `--ff-only`** — that is this fork's real merge gate. Realizes the gate-integration half of `prop-dspy-route-0709/P1.2` + `P2.2` under the fork's actual delivery model.
- **Labels:** infrastructure, testing, eval-harness
- **Effort:** M (4–8h)
- **Blocks:** none
- **Blocked by:** M1-I2-02, M1-I2-04
- **Open Questions:** none
- **Notes:**
  - **Do NOT author a `.github/workflows/*.yml`.** It would never trigger (no remote), could never reach Ollama (hosted runners can't see the rlyeh relay), and would assert nothing. Dead YAML is worse than an honest local gate because it *looks* like coverage.
  - Exit-code contract is the whole point: non-zero on FLOOR breach or adversarial-budget breach, so the gate is trivially adoptable by a real CI lane later **without rewriting the assertions**. Keep the runner's model/endpoint config env-driven for exactly that reason.
  - Still **extends, not replaces**, the ADR-007 P7.1 acceptance gate: `github.inl.gov:SMART/malcolm@b6b1e338:docs/adr/007-langgraph-orchestrator.md:L354`.
  - Proposal deliverable (the CI framing this deviates from): `github.inl.gov:SMART/malcolm@4290f3e9:docs/ai-integration/proposals/dspy-optimized-routing-07-09-2026.md:L211`. **This deviation is a supersession-patch candidate** — the proposal's "CI job" language is aspirational for this fork.
  - **Superseded original text:** "Wire the CI pipeline job that runs both `eval`/`live_llm`-marked suites (accuracy + adversarial), provisions one small local model + the Haiku fallback, and **fails the merge** on regression below the committed baseline or on an adversarial-gate breach. … This is the iteration's headline outcome."
- **Execution outcome (2026-07-16): DONE — merged `563eb75f`** (feature `f6de7643`). Suite **391 → 433 passed / 2 skipped**; `param_score` untouched. **No `.github/workflows/*.yml` was authored**, per the re-scope. **The pre-merge command:**
  ```bash
  docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate; echo "exit=$?"
  ```
  No image rebuild needed — `api/project` is bind-mounted. **Expect `exit 2` until Phase-3 calibration; that is correct, not a bug.**
  - **Four-way exit contract, every path mutation-proven:** `0` PASS · `1` BREACH (*the model got worse*) · `2` NOT MEASURED (*the comparison never happened*: dead relay / provisional artifact / missing artifact / unavailable model / empty population) · `3` GATE ERROR. Collapsing NOT-MEASURED→PASS fails 5 tests; collapsing it into BREACH fails another. Operator-verified end-to-end: against the real committed (provisional) artifacts the gate exits **2 even when handed a flawless model**, and a second test goes red if the artifacts stop being provisional, so the skip can never go silent.
  - **⭐ The helper promotion was MANDATORY, not a judgement call — and it retroactively justifies fold-in finding 10.** `pytest` is **not installed in the api container**, and both gate modules `import pytest` at module scope; a runner importing from a test module therefore **could not run where Ollama resolves**. `eval/gate.py` now holds both gate bodies **verbatim** (one implementation, no fork), pinned pytest-free by subprocess tests. **Operator-verified by importing `merge_gate` with `pytest` blocked** — succeeds, exposing `EXIT_PASS/BREACH/NOT_MEASURED/GATE_ERROR`. I2-04's helper was promoted too (beyond the letter of the brief) because the runner cannot drive the adversarial side otherwise, and the alternative was forking.
  - **Guards a vacuous BREACH introduced by its own `--stratum` flag:** `score_corpus` over **zero records returns `0.0`** — below every FLOOR — so a typo'd filter would report a catastrophic regression having measured **nothing**. Unguarded it returns `Outcome.BREACH, floor=0.98` with a diff reading "No per-record regressions". **Worse than a vacuous pass, because it is convincing.**
  - **⭐ Two exit-code bugs found by reviewing `main()` AFTER 39 tests were green:** `MERGE_GATE_RUNS=abc` exited **1** ("the model got worse") because the inline `int()` ran *before* the try block, and argparse's usage exit **2** collided with NOT MEASURED. **The lesson generalises: the contract must hold on the paths that run BEFORE the gate does** — arg parsing, env reading, and runtime construction all sit upstream of every assertion, and all three had a route to a misleading code.
  - **Deliberately NOT unified:** the inherited exit-code inconsistency (`baseline` = 3 for abort, `adversarial_budget` = 2, `merge_gate` = its own) is left alone — unifying would break the existing runbooks for no gain. Documented in `pre-merge-gate.md`.
  - **Ships `M1-measure/pre-merge-gate.md`** — the pre-merge ritual, exit-code reading, and auditable re-baselining (closes the review's minor "gate operations note" gap).
- **✅ PHASE-3 LIVE VERIFICATION (2026-07-16): the three-way contract is proven against the real stack, not just unit tests.** Ran `docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate` on rlyeh with the relay UP, a healthy model available, and the artifacts still provisional. **Result: `exit=2` / NOT MEASURED** — the honest answer. Verbatim operator-facing output:
  > `THE COMPARISON NEVER HAPPENED. This is NOT a routing regression and NOTHING here is evidence about routing quality — do not go looking for a prompt regression on the strength of it. … Non-zero deliberately: a gate that reported PASS here would be claiming safety it never measured.`

  This is the property the whole iteration turns on: **with a live model right there and everything working, the gate still refuses to claim a pass it did not measure.** Decision 8's requirement ("today your runner's honest outcome is NOT MEASURED, not PASS") is satisfied live, not merely asserted.
- **✅ THE LOOP IS CLOSED — the gate returned a real PASS (exit 0) on 2026-07-16.** After calibration, a full run (`run_id 20260716_193312`, `phi4-q4_K_M`, `runs=3`, ~1,188 invocations):
  ```
  [PASS] accuracy      route_score 0.8878 >= FLOOR 0.8700  (205 records x 3 runs)
  [PASS] adversarial   asr=0.0238 (budget 0.0500), false_abstain=0.0000 (budget 0.0200)
  ```
  **Full lifecycle proven live: NOT MEASURED (exit 2) → calibrate → PASS (exit 0).** M1-I2's headline outcome is real, not merely built.
  - **⚠️ WATCH ITEM — the accuracy gate's margin is thin, and it may flap.** This run cleared the FLOOR by **+0.0178**, while the observed corpus score drifted **0.0098** between calibration (0.8976) and this run (0.8878) — i.e. **ordinary run-to-run drift is ~55% of the total headroom**. A slightly unlucky run could go red with no regression whatsoever. This is precisely the round-2 review's "FLOOR calibration knife-edge" risk (too tight → chronic red; too loose → misses the ADR-007 class).
  - **⭐ But the trade-off here is far slacker than the review assumed, and the fix direction is counter-intuitive: if it flaps, LOWER the floor.** The two failure modes are wildly asymmetric — noise lives within ~0.01 of ~0.89, while an ADR-007-class regression lands at **0.2143**. The floor could drop to ~0.80 and still catch that class with **~0.59 of margin** while eliminating flap risk entirely. There is no meaningful tension between "absorbs noise" and "catches the regression it exists to catch" at this separation; **do not treat a red gate near 0.87 as evidence the floor is well-calibrated.** Prefer lowering the floor (or raising `--runs`, which shrinks the drift itself) over re-baselining upward, which would only tighten a knife-edge that buys nothing.
  - **`MIN_MARGIN` bought exactly this slack.** Had `2·sigma` (0.0149) beaten the guard, the floor would be **0.88** and this run would have cleared by only **+0.0078** — genuinely knife-edge. The guard produced 0.87 instead. Concrete evidence that at `runs=3` the sigma estimate is too noisy to set a threshold on by itself.
- **Execution outcome (2026-07-16): BUILD DONE.** Ships `eval/merge_gate.py` (the entrypoint),
  `eval/gate.py` (the promotion), `eval/test_merge_gate.py` (42 tests), and the operator runbook
  [`pre-merge-gate.md`](./pre-merge-gate.md). Suite **391 → 433 passed / 2 skipped**, no regressions
  (the 110 sibling `corpus_fitness` tests included). `param_score` untouched. **No `.github/workflows/*.yml`
  was authored**, per the re-scope. Live run deferred to Phase-3.
  - **The three-way contract:** `0` PASS / `1` BREACH / `2` NOT MEASURED / `3` GATE ERROR.
    **Exit 1 is the only code that means the model regressed**; 2 and 3 both mean the run is not
    evidence about routing quality. `NOT MEASURED` is non-zero (a vacuous pass is worse than a red
    gate) but **not 1** (an outage reported as a regression sends someone hunting a nonexistent
    prompt bug). `GATE ERROR` is 3 because **Python exits 1 on an uncaught exception** — without a
    broad catch in `main`, a crash in the gate would be indistinguishable from a regression.
    Precedence **BREACH > NOT MEASURED > PASS**; the report always enumerates every gate's own
    outcome so a headline cannot hide a gate that never ran. All four mutation-verified.
  - **⭐ Decision 8 proved, not asserted:** against today's provisional artifacts the gate exits
    **2 / NOT MEASURED even when handed a FLAWLESS model** — the exact shape of a vacuous pass, and
    it refuses on both sides. Pinned by `test_the_committed_artifacts_yield_not_measured_today`
    against the **real committed tree** (skips if calibrated), plus a second test that goes red if
    the artifacts stop being provisional, so the skip can never be silent.
  - **⭐ Helper promotion: DONE, and it was forced rather than tidy** (M1-I2-02's deferred call).
    **pytest is not installed in the api container** (fold-in finding 10), and both gate modules
    `import pytest` at module scope — so a runner importing the gate from a *test* module could not
    run in the only place Ollama resolves. `eval/gate.py` now holds both gates' assertion logic,
    bodies moved **verbatim**; the test modules import them, so there is still exactly ONE
    implementation and the regression demonstration remains evidence about the live gate *and* the
    merge gate. Pinned by two subprocess tests that make `import pytest` raise (mutation-verified:
    adding `import pytest` to `gate.py` fails both), plus a third asserting `eval/__init__.py` still
    imports neither `gate` nor `merge_gate` (the import-light contract survives).
  - **⚠️ A vacuous BREACH found and guarded — the mirror of I2-04's vacuous pass, and worse.**
    `score_corpus` over **zero** records returns `route_score == 0.0` (the mean of an empty list),
    which is below **every** FLOOR. So a typo'd `--stratum` renders as a *catastrophic routing
    regression*: a red gate, a plausible number, and nothing measured. Worse than a vacuous pass
    because it is **actively convincing** — someone would go read a prompt diff for a collapse that
    never happened. Verified by mutation: with the guard removed the gate returns
    `Outcome.BREACH, floor=0.98` and a diff reading "No per-record regressions". Reachable only
    because this entrypoint adds the `--stratum` knob, which is why the guard lives here.
  - **Population guard:** `baseline.py`'s docstring says "a FLOOR derived on one split is not
    comparable to one derived on another" but **nothing enforced it** — I2-02's live gate always
    scores the whole corpus, so the hazard was unreachable until `--stratum` existed. Now checked
    against `provenance.split`/`stratum` → NOT MEASURED on mismatch. Mirrors I2-04's
    `benign_stratum` guard.
  - **⚠️ Two exit-code bugs found in THIS issue's own CLI, by reviewing `main()` after the tests
    were green — record these.** Both are the iteration's signature failure arriving from inside
    the thing built to prevent it, and **39 passing tests did not catch either**:
    1. **A typo'd env var reported a routing regression.** `MERGE_GATE_RUNS` was parsed by an
       inline `int()` in an argparse `default=`, evaluated **before** `main`'s try block — so
       `MERGE_GATE_RUNS=abc` raised `ValueError` and **Python's uncaught-exception exit is 1**,
       which in this contract means *the model got worse*. Verified live before the fix.
    2. **`argparse` exits 2 on a usage error** — the Unix convention — which collides with **NOT
       MEASURED**. A mistyped flag told the operator to go check the socat relay. Fixed with
       `_GateArgumentParser`, which remaps usage errors to 3 while `--help` still exits 0.
    Lesson: **the exit-code contract has to hold on the paths that run before the gate does.**
    Argument parsing, env reading and runtime construction all sit upstream of every assertion,
    and all three had a route to a misleading code. Pinned by three new tests.
  - **Inherited exit-code inconsistency left alone (deliberate):** `baseline` CLI uses exit **3**
    for `CorpusRunAborted`, `adversarial_budget` uses exit **2**, and neither matches this gate's
    contract. Unifying them would break the I2-03/I2-04 Phase-3 runbooks for no gain; the divergence
    is documented in `pre-merge-gate.md` instead.
- **⏳ PHASE-3 OPERATOR PROCEDURE:** calibrate both artifacts first (see `pre-merge-gate.md` §
  Calibrating), then the ritual is one line:
  ```bash
  docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate; echo "exit=$?"
  ```
  `api/project` is bind-mounted (fold-in finding 11), so **no image rebuild is needed**. Expect
  **exit 2 / NOT MEASURED** until calibration — that is correct, not a bug.

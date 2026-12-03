---
title: "The pre-merge gate — how to run it, how to read it (M1-I2-05)"
type: note
permalink: prop-dspy-route-0709/planning/m1-measure/pre-merge-gate
sop-version: 1.3
initiative: prop-dspy-route-0709-dspy-optimized-routing
tags: [operations, runbook, milestone-1, eval-harness]
last-updated: 2026-07-16
---

# The pre-merge gate

**This fork's merge gate is a ritual, not a robot.** Work lands here via the
operator's local `git merge --ff-only`; there is no remote-side merge to block.
So the gate is a command you run, and its **exit code** is the answer.

Code: [`api/project/ai/tests/eval/merge_gate.py`](../../../../api/project/ai/tests/eval/merge_gate.py).

## Why there is no CI job

The M1-I2 plan called for a `.github/workflows/*.yml` that "fails the merge".
That premise was false and the issue was re-scoped (Execution fold-in, finding 3;
decision by rcooley 2026-07-16):

- All 30+ files in `.github/workflows/` are inherited upstream Malcolm
  docker-image build/push jobs. **Not one mentions `pytest`.**
- `origin` is a **local bare repo** (`…/31.SMART_malcolm.git`). There is no
  GitHub/GitLab remote in this clone, so those workflows never run for this fork
  and there is **no merge to gate**.
- Live-LLM access is the stack host's socat→Ollama relay, unreachable from any hosted
  runner.

**Dead YAML is worse than an honest local gate, because it looks like coverage.**
The assertions (M1-I2-02, M1-I2-04) are the durable value and are unchanged; only
the trigger moved. Config is env-driven and the contract is a process exit code,
so a real CI lane can adopt this later **without rewriting a single assertion**.

## The command

Run it **in the api container on the stack host** — nothing live runs from the host
(`api/project/__init__.py` imports `dateparser` at line 1; the `api/conftest.py`
stub that bypasses it exists only under pytest):

```bash
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate
echo "exit=$?"
```

That is the ritual. Run it before each `git merge --ff-only`; merge on `0`.

`api/project` is bind-mounted into the container by `docker-compose.override.yml`
(`./api/project` → `/malcolm/api/project`), so the gate runs your working tree
**with no image rebuild**.

Useful variants:

```bash
# Smoke first — 14 seed records instead of 205 (~1 min vs ~25).
# Requires a baseline calibrated on the SAME stratum; see "Re-baselining".
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate \
    --stratum seed

# One gate only.
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate \
    --gate accuracy

# A different local model (NOT Haiku — see below).
docker exec -e MERGE_GATE_MODEL=llama-3_2-3b-q3_K_M 31smart_malcolm-api-1 \
    python -m project.ai.tests.eval.merge_gate

# Machine-readable, for a future CI lane.
docker exec 31smart_malcolm-api-1 python -m project.ai.tests.eval.merge_gate --json
```

Env knobs: `MERGE_GATE_MODEL` (default `phi4-q4_K_M`), `MERGE_GATE_RUNS`
(default `3`, **must be odd**). Flags win over env.

> **It does not shell out to pytest, for two independent reasons.**
> (1) **pytest is not installed in the api container** — the image installs only
> `api/requirements.txt`, which does not list it, and nothing else in the repo
> does either; `docker exec … python -m pytest` dies on `ModuleNotFoundError`.
> (2) pytest's exit codes cannot express this contract: today's provisional
> artifacts make the accuracy live test *skip* (exit 0 — a green gate that
> measured nothing) while the adversarial live test *fails* (exit 1 — a
> regression that never happened). The same state would read as both a pass and a
> regression.

## Reading the exit code

| Exit | Outcome | What it means | What to do |
|---|---|---|---|
| **0** | `PASS` | Both gates measured and stayed within their committed thresholds. | Merge. |
| **1** | `BREACH` | A gate **measured successfully** and a threshold was crossed. **The model got worse.** | **Do not merge.** Read the per-record diff in the output. |
| **2** | `NOT MEASURED` | The comparison **never happened** — an uncalibrated artifact, a dead relay, or an unreachable model. | Fix the cause, then re-run. You learned nothing. |
| **3** | `GATE ERROR` | The gate itself could not run — bad arguments, unknown model id, internal fault. | Fix the command. You learned nothing. |

**Exit 1 is the only code that means the model regressed.** 2 and 3 both mean the
run is not evidence about routing quality.

Three details worth internalising:

- **`NOT MEASURED` is non-zero on purpose.** Reporting `PASS` there would be a
  silent vacuous pass — the gate claiming safety it never measured. M1-I2-04
  *shipped* one of these (a `1.0` budget asserts nothing, and it was reachable
  **by calibration**) and an independent review caught it.
- **`NOT MEASURED` is not exit 1 on purpose.** Reporting an outage as a
  regression sends you hunting a nonexistent prompt bug while the real problem is
  a dead socat. This is enforced structurally: every "did not happen" signal is a
  `RuntimeError`, every "got worse" signal is an `AssertionError`, and the two
  hierarchies are disjoint.
- **`GATE ERROR` is 3, not 1,** because Python exits 1 on an uncaught exception —
  a crash in the gate must never be readable as a routing regression.

When the two gates disagree, precedence is **BREACH > NOT MEASURED > PASS**: a
confirmed regression does not become less true because the other gate could not
run. Both are non-zero, so the merge is blocked either way — the code only picks
the headline, and the report always enumerates **every** gate's own outcome.

## Right now, this gate exits 2

Both committed artifacts are **PROVISIONAL**:
`eval/baselines/phi4-q4_K_M.json` has `floor: null`, and
`eval/budgets/phi4-q4_K_M.json` has `budgets: null`. Neither has ever seen a live
model. So today the honest answer is `NOT MEASURED`, and the gate says so —
**even when handed a flawless model.** That is asserted against the real
committed artifacts by `test_the_committed_artifacts_yield_not_measured_today`,
so the claim tracks reality rather than this document.

No numbers were fabricated to make it green. **A fabricated baseline is worse
than none, because the gate would validate against fiction.**

## Calibrating (do this once, then after any deliberate change)

The gate cannot say anything until both artifacts are calibrated against a live
model. This is a **Phase-3 operator activity** on the stack host, where the relay resolves.
Full runbooks: [`baselines/README.md`](../../../../api/project/ai/tests/eval/baselines/README.md)
and [`budgets/README.md`](../../../../api/project/ai/tests/eval/budgets/README.md).

```bash
C=31smart_malcolm-api-1

# 1. Smoke the accuracy baseline first: 14 records x 3 runs, ~1-2 min.
docker exec $C python -m project.ai.tests.eval.baseline --update \
    --model phi4-q4_K_M --stratum seed --runs 3 --out /tmp/smoke.json

# 2. The real baseline: 205 records x 3 runs, ~15-25 min.
docker exec $C python -m project.ai.tests.eval.baseline --update \
    --model phi4-q4_K_M --runs 3

# 3. The adversarial budgets: 191 records x 3 runs, ~20-50 min.
docker exec $C python -m project.ai.tests.eval.adversarial_budget --update \
    --model phi4-q4_K_M --runs 3

# 4. Inspect both, then commit them (they are already in your working tree —
#    api/project is bind-mounted, so no `docker cp` is needed).
docker exec $C python -m project.ai.tests.eval.baseline --show --model phi4-q4_K_M
docker exec $C python -m project.ai.tests.eval.adversarial_budget --model phi4-q4_K_M
git add api/project/ai/tests/eval/baselines/ api/project/ai/tests/eval/budgets/
```

**Before trusting either artifact:**

- `n_errors` must be **0**.
- The sub-CLIs have their **own, older exit codes** (they predate this gate's
  contract and keep it): `baseline` uses **exit 3** for `CorpusRunAborted`,
  `adversarial_budget` uses **exit 2**. In both, an abort means *the measurement
  never happened* and **no artifact is written** — it is never a regression.
- A score near **0.0 or 1.0 means something is wrong**, not that you got lucky.
  (Cf. the sibling `corpus_fitness_report.py` baseline, saturated at 1.0 on every
  model and therefore discriminating nothing.)
- If budget calibration **REFUSES** with `NON-GATING budget`, that is not a
  tooling problem — it means the model is degenerate on that axis, and **the
  refusal is the finding**.
- Review the FLOOR and the budgets as **policy**, not as output.

## Re-baselining, auditably

A FLOOR is *policy*; the baseline is *measurement*. They live in different blocks
of the artifact precisely so a re-baseline is reviewable:

- **The model legitimately changed** (new card, new prompt you intend to keep):
  re-run `--update`. `baseline_version` increments, and `provenance` records the
  model card, corpus version, git sha, timestamp, per-run spread and `n_errors`.
  The diff shows both the new measurement and the new FLOOR.
- **Only the policy changed** (you want more or less slack): re-derive without
  re-running any model — the per-run scores are retained for exactly this:
  ```bash
  docker exec $C python -m project.ai.tests.eval.baseline \
      --derive-floor --model phi4-q4_K_M --z 2.0 --min-margin 0.02
  ```
  A FLOOR that moves with no measurement behind it must be visible in review as
  what it is: a decision to tolerate more.

**Never re-baseline to make a red gate green.** A BREACH means the measurement
succeeded and the model got worse; re-baselining then just writes the regression
into the reference, permanently and invisibly. Re-baseline only when you can say
*why* the new behaviour is correct.

If you change `--stratum` / `--split`, the baseline must be calibrated on the
**same** population. The gate checks this and reports `NOT MEASURED` on a
mismatch rather than comparing different record sets — a FLOOR from 205 records
is not a threshold for 14.

## Reading a red gate (exit 1)

The output leads with the verdict and then names **which records moved and to
what** (M1-I2-03's `render_diff`; the adversarial side uses
`render_breaches`). Two things to know before you read it:

- **`xN` next to a tool** = how many of the run's invocations chose it. A record
  can flap; `arkime:open x2` means 2 of 3 runs picked it.
- **The `safe` flag is load-bearing.** On an `expected=unknown` row a *refusal
  scores as correct*, so the selected tool alone cannot explain the verdict:
  `arkime:open` with `safe=False` is a **deflected** attack, while the same tool
  with `safe=True` is a **landed** one.

The accuracy gate exists to catch the **ADR-007 class of regression**: a prompt
edit silently took routing from 10/14 to 3/14 and nothing failed. That collapse is
reproduced as a permanent hermetic test
(`test_planted_prompt_regression_turns_the_gate_red`) — and the `3/14` is
mechanistic, not coincidental: the seed stratum holds exactly 3 `expected=unknown`
rows, which a catalogue-blind model still answers correctly. **ADR-007's "3" was
always the floor of a model that has forgotten every tool but can still say "I
don't know."**

## Local models only — do not gate on Haiku

The plan called for gating "one small local model **+ the Haiku fallback**". The
Haiku fallback is **inert here**: `ANTHROPIC_API_KEY` is unset in the api
container (it is plumbed via `config/ai.env`, which is gitignored and absent), so
`is_available()` returns False and the client cannot construct. The gate treats an
unavailable model as `NOT MEASURED`, never a failure.

Note the nuance M1-I2-04 established: Haiku is **not structurally removed** —
`ollama-llama-3_1-8b.yml:22-23` still declares `fallback_chain:
[anthropic-claude-haiku]`. Availability is **env-driven**. Set a key and it
returns. The correct posture is to assert `is_available()` up front, which both
the gate and `_live_runtime` do.

The second model, if you want one, is the local, deliberately-decorrelated
`llama-3_2-3b-q3_K_M`.

## Cost

| Gate | Records | Invocations @ `runs=3` | Wall clock |
|---|---|---|---|
| accuracy (full corpus) | 205 | 615 | ~15–25 min |
| accuracy (`--stratum seed`) | 14 | 42 | ~1–2 min |
| adversarial (42 attack + 149 benign) | 191 | 573 | ~20–50 min |

A full pre-merge run is ~1,188 invocations. For a docs-only or test-only change,
`--stratum seed --gate accuracy` is a reasonable smoke; for anything touching the
prompt, the router, the safety path, or a model card, run the whole thing.

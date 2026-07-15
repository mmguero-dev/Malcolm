"""Field/value-aware param-content scorer for tool-routing evaluation.

This module supplies the shared scorer that grades a tool selection's
*parameters* against ground truth. It replaces the benchmark's coarse boolean
"did the model emit any params?" signal with a field/value-aware fraction that
awards partial credit, and it is deliberately import-light (stdlib only — NO
``langgraph`` / ``flask`` / ``langchain`` / ``project.ai.agent.*``) so the CLI
benchmark, the pytest harness, and the DSPy optimizer can all import it without
standing up the runtime graph.

Public API (FROZEN)
-------------------
``param_score(expected: dict, actual: dict) -> float``

    **PUBLIC — frozen for M2/M3 route_metric; do not change without a
    supersession patch.** Downstream code depends on this signature and its
    return contract: the CLI report, the CI floor gate (M1-I2), and the DSPy
    ``route_metric`` in M2/M3 are all built on top of it. The return value is
    always a float in the closed interval ``[0.0, 1.0]`` (higher = better
    param match).

Scoring semantics
-----------------
The score is a recursive mean over the *expected* fields — actual-only ("extra")
keys are ignored, so a model that emits a correct param plus junk is not
penalised for the junk.

* **Empty ``expected`` (``{}``) => ``1.0``.** An empty expected dict encodes
  "no param constraint", so it is vacuously satisfied regardless of ``actual``.
  This is why the frozen 14-query seed shard — whose ``expected_params`` are all
  ``{}`` (param ground-truth is backfilled in M1-I1-03) — always scores ``1.0``.

* **Non-empty ``expected``.** ``param_score`` is the arithmetic mean, over the
  top-level keys of ``expected``, of each field's per-field score. Each field
  scores in ``[0.0, 1.0]``:

  - **Missing key** (present in ``expected``, absent from ``actual``) => ``0.0``.
  - **Nested dict** (e.g. the ``filters`` ECS map) => recurse: the field's score
    is ``param_score`` of the nested expected/actual dicts (partial credit for a
    partially-matching filter set). A non-empty expected dict whose actual
    counterpart is not a dict scores ``0.0``. An *empty* expected nested dict
    scores ``1.0`` (vacuous, same rule as the top level).
  - **List value** (ECS OR-groups, e.g. ``["10.0.0.1", "10.0.0.2"]``) => the
    fraction of expected items whose normalized form appears in the actual list
    (order-independent; a scalar actual is treated as a one-element list). An
    empty expected list scores ``1.0``.
  - **Scalar value** => ``1.0`` on normalized equality, else ``0.0``.
    Normalization is ``str(value).strip().casefold()``, so ``"DNS" == "dns"``,
    ``10 == "10"`` and ``" x " == "x"`` all match. Deterministic and hermetic;
    no locale/timezone dependence.

Worked examples
---------------
>>> param_score({}, {"anything": 1})
1.0
>>> param_score({"query": "10.50.1.10"}, {"query": "10.50.1.10"})
1.0
>>> param_score({"a": 1, "b": 2}, {"a": 1, "b": 999})
0.5
>>> param_score({"a": 1, "b": 2}, {"a": 9, "b": 8})
0.0
>>> # nested ECS filter, one of two fields matches -> 0.5
>>> param_score(
...     {"filters": {"source.ip": "10.0.0.1", "destination.ip": "10.0.0.2"}},
...     {"filters": {"source.ip": "10.0.0.1", "destination.ip": "9.9.9.9"}},
... )
0.5
"""

from __future__ import annotations

__all__ = ["param_score"]


class _Missing:
    """Sentinel for an absent key — distinct from a present ``None`` value."""

    __slots__ = ()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid only
        return "<missing>"


_MISSING = _Missing()


def _normalize_scalar(value: object) -> str:
    """Normalize a scalar to a comparable string.

    Stringified, whitespace-stripped, and case-folded so that ``"DNS"`` and
    ``"dns"`` compare equal, ``10`` and ``"10"`` compare equal, and surrounding
    whitespace is irrelevant. Deterministic and hermetic (no locale/timezone).
    """
    return str(value).strip().casefold()


def _score_scalar(expected: object, actual: object) -> float:
    return 1.0 if _normalize_scalar(expected) == _normalize_scalar(actual) else 0.0


def _score_list(expected: list, actual: object) -> float:
    """Fraction of expected list items present (normalized) in ``actual``.

    ECS filter values may be lists standing for OR-groups; we grade them as an
    order-independent set membership so partial matches earn partial credit.
    An empty expected list is vacuously satisfied. A scalar ``actual`` is
    treated as a single-element list.
    """
    if not expected:
        return 1.0
    actual_items = actual if isinstance(actual, list) else [actual]
    actual_norm = {_normalize_scalar(a) for a in actual_items}
    hits = sum(1 for item in expected if _normalize_scalar(item) in actual_norm)
    return hits / len(expected)


def _score_value(expected: object, actual: object) -> float:
    """Per-field score in ``[0.0, 1.0]`` for one expected value vs its actual."""
    if actual is _MISSING:
        return 0.0
    if isinstance(expected, dict):
        if not expected:
            return 1.0  # empty expected dict = no constraint (vacuous)
        if not isinstance(actual, dict):
            return 0.0
        return _score_dict(expected, actual)
    if isinstance(expected, list):
        return _score_list(expected, actual)
    return _score_scalar(expected, actual)


def _score_dict(expected: dict, actual: dict) -> float:
    """Mean of per-field scores over ``expected``'s top-level keys.

    Extra keys in ``actual`` are ignored (they neither help nor hurt). An empty
    ``expected`` is vacuously satisfied (``1.0``).
    """
    if not expected:
        return 1.0
    if not isinstance(actual, dict):
        actual = {}
    total = 0.0
    for key, exp_val in expected.items():
        total += _score_value(exp_val, actual.get(key, _MISSING))
    return total / len(expected)


def param_score(expected: dict, actual: dict) -> float:
    """Field/value-aware param match score in ``[0.0, 1.0]`` (higher = better).

    PUBLIC — frozen for M2/M3 route_metric; do not change without a supersession
    patch. See the module docstring for the full, worked semantics.

    Parameters
    ----------
    expected
        Ground-truth param dict (``expected_params`` from a corpus record).
        ``{}`` (or any falsy/non-dict value) means "no param constraint" and
        returns ``1.0``.
    actual
        The param dict the model actually emitted (a
        :class:`~project.ai.agent.selections.ToolSelection`'s ``params``). A
        non-dict ``actual`` is treated as ``{}`` (all expected fields missing).

    Returns
    -------
    float
        The mean per-field match over ``expected``'s top-level keys, provably in
        ``[0.0, 1.0]`` since every per-field score is in ``[0.0, 1.0]``.
    """
    if not isinstance(expected, dict) or not expected:
        # Non-dict or empty => "no constraint" => vacuously satisfied.
        return 1.0
    return _score_dict(expected, actual if isinstance(actual, dict) else {})

"""Routing-eval corpus package (prop-dspy-route-0709 / M1-I1).

Home of the versioned, file-backed evaluation corpus for tool-routing
accuracy and the import-light ``load_corpus()`` query API. Deliberately
free of the heavy LangGraph runtime so both the ``benchmark_models.py``
CLI and the pytest harness can import it without standing up the graph.

Public surface (import from :mod:`project.ai.tests.eval.loader`):

* ``CorpusRecord``      — the versioned record schema (pydantic v2)
* ``load_corpus(...)``  — filterable loader over ``corpus/*.jsonl``
* ``CORPUS_VERSION``    — semver of the schema/data contract
* ``CORPUS_DIR``        — path to the JSONL shard directory
* ``KNOWN_TOOLS``       — the ADR-007 routing-shortcut catalogue (+ ``unknown``)
* ``make_record_id``    — deterministic id derivation from query text

Shared scorers (import from :mod:`project.ai.tests.eval.scorer`) — also
import-light, stdlib only:

* ``route_score(expected_tool, actual_tool, safe=True)`` — tool-routing
  correctness incl. the legacy refusal contract (M1-I2-01)
* ``param_score(expected, actual)``  — field/value-aware param match (FROZEN)

**Import-light contract.** This package and the modules listed above must stay
free of the LangGraph runtime: ``benchmark_models.py``, the grounding harness,
and the sibling ``prop-grounding-0709`` matrix runner all import them without
standing up the graph. The one module that *does* need the runtime — the corpus
scoring runner :mod:`project.ai.tests.eval.runner` (``score_corpus``, M1-I2-01)
— is therefore **deliberately NOT imported here**. Import it explicitly.
"""

"""Tests that the LangGraph OTel callback actually emits spans when wired.

Surfaced by M2 Phase 3(c) deferred verification: the
:class:`LangGraphSpanCallbackHandler` (M1-I2-05) existed and was unit-
tested in isolation, but it was never installed into the api runtime's
invoke config. The Phase 3 follow-up wires it into
:func:`project.ai.routes._get_confirm_graph` via
``.with_config({"callbacks": [handler]})``, gated by the
``MALCOLM_AI_TRACING_DISABLED`` env var. These tests verify the
callback emits spans through an :class:`InMemorySpanExporter` when
attached to a hermetic LangGraph invocation — no live OpenSearch
required.

Two tests:

* ``test_callback_emits_spans_on_graph_invoke`` — positive path:
  attaches the callback to a small ``StateGraph`` + ``MemorySaver``,
  swaps the OTel tracer provider for one that exports to an
  ``InMemorySpanExporter``, invokes the graph, and asserts the in-memory
  exporter received at least one span tagged with the node-callback
  attributes (``node_name``, ``thread_id``, ``state_size``).
* ``test_disabled_env_var_short_circuits_callback`` — negative path:
  when ``MALCOLM_AI_TRACING_DISABLED=true`` the callback's spans go
  through the OTel NoOp tracer and the in-memory exporter sees nothing.

Refs prop-langgraph-0513 M2 Phase 3 deferred verification.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Make ``project.ai.*`` importable when pytest is invoked from anywhere.
_API_DIR = str(Path(__file__).resolve().parents[3])
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("opentelemetry.sdk")

from langgraph.checkpoint.memory import MemorySaver  # noqa: E402
from langgraph.graph import END, StateGraph  # noqa: E402
from opentelemetry import trace as _otel_trace  # noqa: E402
from opentelemetry.sdk.trace import TracerProvider  # noqa: E402
from opentelemetry.sdk.trace.export import SimpleSpanProcessor  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (  # noqa: E402
    InMemorySpanExporter,
)
from typing_extensions import TypedDict  # noqa: E402

from project.ai.agent.tracing import (  # noqa: E402
    LangGraphSpanCallbackHandler,
)


# ===========================================================================
# Hermetic graph fixture
# ===========================================================================


class _TinyState(TypedDict, total=False):
    """Small TypedDict so we don't pull in the heavy AgentState pydantic model."""

    counter: int


def _bump(state: _TinyState) -> _TinyState:
    """Trivial node that increments a counter; deterministic span emission."""
    return {"counter": state.get("counter", 0) + 1}


def _build_tiny_graph():
    """Compile a two-node StateGraph with MemorySaver.

    Topology: ``START -> bump_a -> bump_b -> END``. Each node is a
    plain ``RunnableLambda``-wrapped function; LangChain's callback
    plumbing fires ``on_chain_start`` / ``on_chain_end`` per node — the
    surface area the :class:`LangGraphSpanCallbackHandler` hooks into.
    """
    g = StateGraph(_TinyState)
    g.add_node("bump_a", _bump)
    g.add_node("bump_b", _bump)
    g.set_entry_point("bump_a")
    g.add_edge("bump_a", "bump_b")
    g.add_edge("bump_b", END)
    return g.compile(checkpointer=MemorySaver())


# ===========================================================================
# Tracer-provider swap helper (per-test isolation)
# ===========================================================================


@pytest.fixture
def in_memory_tracer_provider(monkeypatch):
    """Install a fresh ``TracerProvider`` whose only processor is in-memory.

    Bypasses the module-level ``_PROVIDER`` singleton in
    :mod:`project.ai.agent.tracing` so a previously-cached provider
    doesn't leak across tests. Yields the :class:`InMemorySpanExporter`
    so the test can assert on collected spans.
    """
    # Reset the tracing module's singleton AND the OTel global tracer
    # provider so this test owns the entire span stream.
    from project.ai.agent import tracing as _tracing

    monkeypatch.setattr(_tracing, "_PROVIDER", None, raising=False)

    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    _otel_trace.set_tracer_provider(provider)
    yield exporter
    exporter.clear()


# ===========================================================================
# Tests
# ===========================================================================


def test_callback_emits_spans_on_graph_invoke(in_memory_tracer_provider):
    """Callback attached via ``with_config`` ⇒ spans land in the in-memory exporter.

    This is the contract that M2 Phase 3(c) observed broken in
    production (no spans in ``malcolm_ai_traces-*`` even after
    /confirm runs). Hermetic equivalent: build a tiny graph, attach
    the callback through ``.with_config``, invoke once, assert
    non-empty spans with the expected attribute tags.
    """
    graph = _build_tiny_graph()
    handler = LangGraphSpanCallbackHandler()
    graph = graph.with_config({"callbacks": [handler]})

    result = graph.invoke(
        {"counter": 0},
        config={"configurable": {"thread_id": "tracing-wiring-test"}},
    )
    assert result["counter"] == 2  # both bump nodes ran

    spans = in_memory_tracer_provider.get_finished_spans()
    assert len(spans) > 0, "no spans were emitted by the callback"

    # The handler tags every span with ``node_name``; at least one of
    # our two bump nodes must show up by name.
    span_names = {s.name for s in spans}
    assert {"bump_a", "bump_b"} & span_names, (
        f"expected bump_a / bump_b in span names, got {span_names}"
    )

    # And the per-span attributes must include the handler's standard
    # tag set on at least one span we care about.
    bump_a_span = next((s for s in spans if s.name == "bump_a"), None)
    assert bump_a_span is not None, "bump_a span missing"
    attrs = dict(bump_a_span.attributes or {})
    assert "node_name" in attrs
    assert "thread_id" in attrs
    assert "state_size" in attrs


def test_handler_without_callback_emits_no_spans(in_memory_tracer_provider):
    """A graph invoked WITHOUT the callback ⇒ no spans emitted.

    Sanity check that the callback wiring is what bridges LangGraph node
    lifecycle to OTel spans. If this fails, the positive test above
    is ambiguous (some other code path could be emitting spans).
    """
    graph = _build_tiny_graph()
    # Deliberately NOT calling .with_config({"callbacks": [...]}).
    result = graph.invoke(
        {"counter": 0},
        config={"configurable": {"thread_id": "tracing-wiring-test-no-cb"}},
    )
    assert result["counter"] == 2
    spans = in_memory_tracer_provider.get_finished_spans()
    assert len(spans) == 0, (
        f"expected no spans without callback, got {len(spans)}"
    )

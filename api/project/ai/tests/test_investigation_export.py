"""Unit tests for the M2-I2-06 investigation export projection.

Covers :func:`project.ai.agent.workflow_executor.export_investigation`
and its wiring into :func:`project.ai.agent.graph._workflow_advance`.

Hermetic: drives the projection function directly + drives the
compiled graph with :class:`langgraph.checkpoint.memory.MemorySaver`.
No LLM calls, no MCP servers, no on-disk side effects outside
``tmp_path``.
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest

# Make the ``project.ai.*`` package importable when pytest is invoked
# from the repository root or from inside ``api/``.
_API_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

pytest.importorskip("langgraph")
pytest.importorskip("langchain_core")

from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402
from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from project.ai.agent import workflow_executor  # noqa: E402
from project.ai.agent.graph import compile_graph  # noqa: E402
from project.ai.agent.state import (  # noqa: E402
    AgentState,
    InvestigationDelta,
    WorkflowContext,
)
from project.ai.agent.workflow_executor import export_investigation  # noqa: E402


# ===========================================================================
# Helpers
# ===========================================================================


def _make_investigation(
    *,
    query: str = "investigate weird logs from 10.0.0.1",
    summary: str = "",
    artifacts: dict | None = None,
    findings: list[str] | None = None,
    metadata_extras: dict | None = None,
) -> InvestigationDelta:
    """Build an InvestigationDelta fixture for the tests."""
    metadata: dict = {
        "query": query,
        "model_used": "ollama-llama-3_1-8b",
        "started_at": "2026-06-09T12:00:00",
        "step_count": len(findings or []),
    }
    if metadata_extras:
        metadata.update(metadata_extras)
    return InvestigationDelta(
        summary=summary,
        artifacts=dict(artifacts) if artifacts else {},
        tools_used=["opensearch:search", "arkime:list_sessions"],
        findings=list(findings) if findings else [],
        metadata=metadata,
    )


def _make_state(
    *,
    investigation: InvestigationDelta | None = None,
    messages: list | None = None,
    workflow_ctx: WorkflowContext | None = None,
) -> AgentState:
    return AgentState(
        investigation=investigation if investigation is not None else _make_investigation(),
        messages=list(messages) if messages else [],
        workflow_ctx=workflow_ctx,
    )


# ===========================================================================
# export_investigation — direct projection tests
# ===========================================================================


def test_export_investigation_writes_file(tmp_path: Path):
    """A populated InvestigationDelta + non-empty export_dir writes a markdown file."""
    state = _make_state(
        investigation=_make_investigation(
            artifacts={"network.community_id": ["1:abc", "1:def"]},
            findings=["Step 1: searched OpenSearch and found 2 alerts."],
        ),
    )

    filepath = export_investigation(state, str(tmp_path))

    assert filepath is not None
    assert os.path.exists(filepath)
    assert filepath.startswith(str(tmp_path))
    assert filepath.endswith(".md")


def test_export_investigation_format_matches_legacy(
    tmp_path: Path, monkeypatch
):
    """Markdown body carries every legacy section heading verbatim."""
    # Freeze ``now()`` so the filename + body timestamp are deterministic.
    import datetime as real_datetime

    class _FrozenDateTime(real_datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 6, 9, 12, 34, 56)

    monkeypatch.setattr(workflow_executor._datetime, "datetime", _FrozenDateTime)

    state = _make_state(
        investigation=_make_investigation(
            query="investigate weird logs",
            artifacts={
                "network.community_id": ["1:abc123", "1:def456"],
                "source.ip": ["10.0.0.1"],
            },
            findings=[
                "Step 1: searched OpenSearch; 2 alerts.",
                "Step 2: pulled Arkime sessions for community_id.",
            ],
        ),
    )

    filepath = export_investigation(state, str(tmp_path))
    body = Path(filepath).read_text()

    # Filename obeys the legacy ``{timestamp}_{safe_query}.md`` pattern.
    assert os.path.basename(filepath) == "20260609-123456_investigate_weird_logs.md"

    # Every legacy section heading present.
    assert body.startswith("# Investigation: investigate weird logs")
    assert "**Date:**" in body
    assert "**Model:** ollama-llama-3_1-8b" in body
    assert "**Steps:** 2" in body
    assert "## Extracted Data" in body
    assert "- **network.community_id:** 1:abc123, 1:def456" in body
    assert "- **source.ip:** 10.0.0.1" in body
    assert "## Steps" in body
    # Each finding renders under its own ``### Step N`` heading.
    assert "### Step 1" in body
    assert "Step 1: searched OpenSearch; 2 alerts." in body
    assert "### Step 2" in body
    assert "Step 2: pulled Arkime sessions for community_id." in body


def test_export_investigation_skipped_when_dir_empty(tmp_path: Path):
    """Empty MALCOLM_INVESTIGATIONS_DIR -> projection returns None, no file."""
    state = _make_state(
        investigation=_make_investigation(
            findings=["something happened"],
        ),
    )

    assert export_investigation(state, "") is None
    assert export_investigation(state, None) is None

    # Nothing should have leaked into tmp_path either.
    assert list(tmp_path.iterdir()) == []


def test_export_investigation_query_fallback_to_human_message(tmp_path: Path):
    """When metadata['query'] is absent, fall back to newest HumanMessage."""
    inv = _make_investigation()
    # Strip the metadata query.
    inv = inv.model_copy(update={"metadata": {k: v for k, v in inv.metadata.items() if k != "query"}})
    state = _make_state(
        investigation=inv,
        messages=[
            HumanMessage(content="older request"),
            AIMessage(content="some intermediate reply"),
            HumanMessage(content="newest user question"),
        ],
    )

    filepath = export_investigation(state, str(tmp_path))
    body = Path(filepath).read_text()
    # Newest HumanMessage wins.
    assert body.startswith("# Investigation: newest user question")


def test_export_investigation_query_fallback_to_unknown(tmp_path: Path):
    """No metadata query + no HumanMessage -> 'Unknown query' sentinel."""
    inv = _make_investigation()
    inv = inv.model_copy(update={"metadata": {k: v for k, v in inv.metadata.items() if k != "query"}})
    state = _make_state(investigation=inv, messages=[])

    filepath = export_investigation(state, str(tmp_path))
    body = Path(filepath).read_text()
    assert body.startswith("# Investigation: Unknown query")


def test_export_investigation_includes_summary_when_set(tmp_path: Path):
    """A non-empty ``summary`` becomes a ## Summary section; empty is omitted."""
    state_with = _make_state(
        investigation=_make_investigation(summary="One-line analyst summary."),
    )
    body_with = Path(export_investigation(state_with, str(tmp_path))).read_text()
    assert "## Summary" in body_with
    assert "One-line analyst summary." in body_with

    state_without = _make_state(investigation=_make_investigation(summary=""))
    body_without = Path(export_investigation(state_without, str(tmp_path))).read_text()
    assert "## Summary" not in body_without


def test_export_investigation_urls_section(tmp_path: Path):
    """``artifacts['urls']`` (list[str] per schema) renders under ``## URLs``."""
    state = _make_state(
        investigation=_make_investigation(
            artifacts={
                # Schema constrains artifacts to dict[str, list[str]];
                # the urls slot carries a list of formatted url entries.
                "urls": ["https://example.com/sessions"],
                "source.ip": ["10.0.0.1"],
            },
        ),
    )
    body = Path(export_investigation(state, str(tmp_path))).read_text()

    assert "## URLs" in body
    assert "- https://example.com/sessions" in body
    # urls key is NOT duplicated under Extracted Data.
    assert "- **urls:**" not in body


# ===========================================================================
# _workflow_advance integration tests (graph + MemorySaver)
# ===========================================================================


def _run_workflow_to_termination(checkpointer, state: AgentState, thread_id: str):
    """Drive the compiled graph with interrupt_before pause + auto-resume.

    The compiled graph has ``interrupt_before=["tool_executor"]`` so a
    workflow run pauses after ``tool_selector``. We resume past the
    interrupt with a no-op update so the run reaches
    ``workflow_advance`` and then either loops or terminates.
    """
    app = compile_graph(checkpointer)
    config = {"configurable": {"thread_id": thread_id}}
    # First invocation: runs until interrupt_before tool_executor.
    asyncio.run(app.ainvoke(state, config=config))
    # Resume until END (or next interrupt). For workflows with multiple
    # steps the loop will re-interrupt at the next tool_executor pause.
    while True:
        snapshot = app.get_state(config)
        if not snapshot.next:
            break
        asyncio.run(app.ainvoke(None, config=config))
    return app, app.get_state(config)


def test_workflow_advance_triggers_export_at_terminate(
    tmp_path: Path, monkeypatch
):
    """A workflow whose post-bump step_idx hits len(steps) fires the projection."""
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))

    state = AgentState(
        workflow_ctx=WorkflowContext(
            workflow_name="single_step_wf",
            step_idx=0,
            steps=[{"goal": "g", "tools": [], "prompt": "p"}],  # one step only
        ),
        investigation=_make_investigation(
            query="single step termination",
            findings=["step 1 finding"],
        ),
        messages=[HumanMessage(content="single step termination")],
    )

    checkpointer = MemorySaver()
    _, final = _run_workflow_to_termination(
        checkpointer, state, thread_id="t-export-1"
    )

    # Exactly one markdown file dropped.
    md_files = list(tmp_path.glob("*.md"))
    assert len(md_files) == 1
    assert md_files[0].read_text().startswith(
        "# Investigation: single step termination"
    )

    # The reducer merged the projection filepath into the state's
    # investigation metadata.
    inv = final.values["investigation"]
    assert "investigation_file" in inv.metadata
    assert inv.metadata["investigation_file"] == str(md_files[0])


def test_workflow_advance_no_export_when_still_running(
    tmp_path: Path, monkeypatch
):
    """A workflow with more steps left does NOT fire the projection yet."""
    monkeypatch.setenv("MALCOLM_INVESTIGATIONS_DIR", str(tmp_path))

    state = AgentState(
        workflow_ctx=WorkflowContext(
            workflow_name="multi_step_wf",
            step_idx=0,
            # Two steps -> after the first advance, step_idx=1 < 2; no
            # export yet. The loop continues to step 2, which then
            # terminates and fires the export.
            steps=[
                {"goal": "g1", "tools": [], "prompt": "p1"},
                {"goal": "g2", "tools": [], "prompt": "p2"},
            ],
        ),
        investigation=_make_investigation(
            query="multi step wf",
            findings=[],
        ),
        messages=[HumanMessage(content="multi step wf")],
    )

    checkpointer = MemorySaver()
    app = compile_graph(checkpointer)
    config = {"configurable": {"thread_id": "t-export-2"}}

    # First pass: run until first interrupt_before tool_executor pause.
    asyncio.run(app.ainvoke(state, config=config))
    # Resume past first interrupt; advance bumps to step_idx=1 — NOT
    # terminal yet, so we shouldn't see a file. The graph then loops
    # back to workflow_step_planner and pauses again before
    # tool_executor.
    asyncio.run(app.ainvoke(None, config=config))

    # At this checkpoint the run has not terminated and the projection
    # must not have fired.
    md_files = list(tmp_path.glob("*.md"))
    assert md_files == [], (
        f"export fired prematurely; tmp_path had {md_files}"
    )

    # Drive to termination — projection fires now.
    while True:
        snap = app.get_state(config)
        if not snap.next:
            break
        asyncio.run(app.ainvoke(None, config=config))

    md_files = list(tmp_path.glob("*.md"))
    assert len(md_files) == 1


def test_workflow_advance_no_export_when_dir_unset(tmp_path: Path, monkeypatch):
    """MALCOLM_INVESTIGATIONS_DIR unset/empty -> graph runs without disk drop."""
    monkeypatch.delenv("MALCOLM_INVESTIGATIONS_DIR", raising=False)

    state = AgentState(
        workflow_ctx=WorkflowContext(
            workflow_name="wf",
            step_idx=0,
            steps=[{"goal": "g", "tools": [], "prompt": "p"}],
        ),
        investigation=_make_investigation(
            query="no dir set",
            findings=["only finding"],
        ),
        messages=[HumanMessage(content="no dir set")],
    )

    checkpointer = MemorySaver()
    _, final = _run_workflow_to_termination(
        checkpointer, state, thread_id="t-export-3"
    )

    assert list(tmp_path.glob("*.md")) == []
    # The reducer must NOT have stamped an investigation_file when the
    # projection was skipped.
    inv = final.values["investigation"]
    assert "investigation_file" not in inv.metadata

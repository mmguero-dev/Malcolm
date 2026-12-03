"""M4-I1-02: the composed audit_wrap(paginate(async_tool)) stack must
work on the async path and produce audit rows identical in shape to
the sync path."""
import asyncio
import json
import logging
import pytest
from langchain_core.tools import tool
from langgraph.types import Command
from project.ai.agent.middleware.audit import audit_wrap
from project.ai.agent.middleware.pagination import paginate


@tool("t:a_ok")
async def a_ok(q: str) -> dict:
    """Async tool returning a small payload."""
    return {"answer": q.upper(), "tier_hit": "1"}


@tool("t:s_ok")
def s_ok(q: str) -> dict:
    """Sync twin of a_ok."""
    return {"answer": q.upper(), "tier_hit": "1"}


@tool("t:a_boom")
async def a_boom(q: str) -> dict:
    """Async tool that raises."""
    raise ValueError("boom")


CFG = {"configurable": {"thread_id": "th-1"}}
STATE = {"thread_id": "th-1"}


def _entry(cmd):
    trail = cmd.update["audit_trail"]
    assert len(trail) == 1
    return trail[0]


def test_both_callables_registered():
    w = audit_wrap(paginate(a_ok))
    assert w.func is not None and w.coroutine is not None
    assert getattr(w, "_audit_wrapped", False) is True


def test_async_success_produces_one_audit_entry():
    w = audit_wrap(paginate(a_ok))
    cmd = asyncio.run(w.coroutine(state=STATE, tool_call_id="c1", config=CFG, q="hi"))
    assert isinstance(cmd, Command)
    e = _entry(cmd)
    assert e.tool_name == "t:a_ok"
    assert e.thread_id == "th-1"
    summary = json.loads(e.result_summary)
    assert summary["outcome"] == "success"
    assert summary["tier_hit"] == "1"          # the OQ-007 runtime signal
    assert "duration_ms" in summary
    assert json.loads(cmd.update["messages"][0].content)["answer"] == "HI"


def test_async_and_sync_audit_rows_have_identical_shape():
    """The drain projects result_summary; a shape drift corrupts the fact table."""
    a = _entry(asyncio.run(
        audit_wrap(paginate(a_ok)).coroutine(
            state=STATE, tool_call_id="c1", config=CFG, q="hi")))
    s = _entry(audit_wrap(paginate(s_ok)).func(
        state=STATE, tool_call_id="c1", config=CFG, q="hi"))
    assert set(json.loads(a.result_summary)) == set(json.loads(s.result_summary))
    assert a.params == s.params
    assert a.thread_id == s.thread_id
    assert a.user_decision_for_destructive_tools == s.user_decision_for_destructive_tools


def test_async_error_path_logs_then_reraises(caplog):
    w = audit_wrap(paginate(a_boom))
    with caplog.at_level(logging.ERROR):
        with pytest.raises(ValueError, match="boom"):
            asyncio.run(w.coroutine(state=STATE, tool_call_id="c1", config=CFG, q="hi"))
    recs = [r for r in caplog.records if hasattr(r, "audit_entry")]
    assert len(recs) == 1
    summary = json.loads(recs[0].audit_entry["result_summary"])
    assert summary["outcome"] == "error"
    assert "ValueError: boom" in summary["error"]


def test_async_redacts_secrets():
    w = audit_wrap(paginate(a_ok))
    cmd = asyncio.run(w.coroutine(
        state=STATE, tool_call_id="c1", config=CFG, q="hi", api_key="SEKRIT"))
    assert "SEKRIT" not in json.dumps(_entry(cmd).params)


def test_sync_path_over_async_tool_still_raises():
    """Unchanged: the sync path cannot drive an async-only tool."""
    w = audit_wrap(paginate(a_ok))
    with pytest.raises(NotImplementedError):
        w.func(state=STATE, tool_call_id="c1", config=CFG, q="hi")

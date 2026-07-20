import asyncio
import pytest
from langchain_core.tools import tool
from project.ai.agent.middleware.pagination import paginate

@tool("t:async_rows")
async def async_rows(n: int) -> dict:
    """Return n rows."""
    return {"rows": [{"i": i} for i in range(n)], "meta": "keep"}

@tool("t:sync_rows")
def sync_rows(n: int) -> dict:
    """Return n rows."""
    return {"rows": [{"i": i} for i in range(n)], "meta": "keep"}

STATE = {"thread_id": "t-1"}

def test_both_paths_registered():
    p = paginate(async_rows)
    assert p.func is not None and p.coroutine is not None

def test_async_over_async_inner():
    p = paginate(async_rows)
    small = asyncio.run(p.coroutine(state=STATE, tool_call_id="c1", n=3))
    assert small == {"rows": [{"i": 0}, {"i": 1}, {"i": 2}], "meta": "keep"}
    big = asyncio.run(p.coroutine(state=STATE, tool_call_id="c2", n=500))
    assert "paged_handle" in big.update
    pg = big.update["paged_handle"]
    assert pg["total"] == 500 and pg["rows_key"] == "rows"
    assert pg["original_meta"] == {"meta": "keep"}

def test_async_over_sync_inner():
    p = paginate(sync_rows)
    big = asyncio.run(p.coroutine(state=STATE, tool_call_id="c3", n=500))
    assert "paged_handle" in big.update

def test_sync_path_unregressed():
    p = paginate(sync_rows)
    big = p.func(state=STATE, tool_call_id="c4", n=500)
    assert "paged_handle" in big.update

def test_sync_over_async_still_raises():
    p = paginate(async_rows)
    with pytest.raises(NotImplementedError):
        p.func(state=STATE, tool_call_id="c5", n=3)

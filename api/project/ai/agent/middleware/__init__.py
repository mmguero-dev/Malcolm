"""Tool-wrapping middleware for the LangGraph agent (prop-langgraph-0513).

Each module here exposes a factory that takes a ``BaseTool`` (or other
LangChain tool) and returns a wrapped ``StructuredTool`` with cross-cutting
behaviour layered on:

* :mod:`project.ai.agent.middleware.pagination` (M2-I1-04) -- paginate large
  result sets onto ``state.paged_handle`` and expose ``core:next_page`` for
  cursor advancement.
* :mod:`project.ai.agent.middleware.audit` (M2-I1-05) -- wrap every tool call
  so it appends a typed ``AuditEntry`` to ``state.audit_trail`` by
  construction. Sets ``_audit_wrapped = True`` on each returned tool for
  M2-I1-06's structural-enforcement test.

The factories are designed to compose; ``tools_registry.py`` (M2-I1-05)
assembles the final tool list as ``audit_wrap(paginate(tool))`` -- audit on
the outside so paged retrieval is itself auditable.
"""
from project.ai.agent.middleware.audit import audit_wrap
from project.ai.agent.middleware.pagination import (
    _PAGE_SIZE,
    next_page_tool,
    paginate,
)

__all__ = ["audit_wrap", "paginate", "next_page_tool", "_PAGE_SIZE"]

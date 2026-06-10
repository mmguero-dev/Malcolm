"""Tool-selection Pydantic models — migrated from ``llm/safety.py`` by
M3-I1-06 alongside the legacy ``SafetyGate`` deletion.

``ToolSelection`` flows through ``AIMessage.additional_kwargs["tool_selection"]``
per the M2-I2-01 convention. The two helpers ``ToolRoute`` and ``ToolParams``
are the per-call output schemas used by the two-step safety branch
(:mod:`project.ai.agent.safety`).

History
-------
These three models lived in ``project.ai.llm.safety`` while the legacy
``SafetyGate`` class was still load-bearing. Once M3-I1-03/04/05 migrated
every live caller off the hand-rolled loop, the ``SafetyGate`` class was
removed alongside ``agent/loop.py`` and ``agent/models.py`` (proposal P6.3).
The Pydantic schemas survived because the LangGraph safety branches still
need them; they moved here so the new canonical home is co-located with
``agent/safety.py``, not stranded under a now-empty ``llm/`` subpackage.

No re-exports / no shim layer per the greenfield Phase-1 choice. Every
consumer imports directly from this module.
"""

from typing import Optional

from pydantic import BaseModel, Field


class ToolRoute(BaseModel):
    """Step 1 output: which tool to use."""
    safe: bool = True
    safety_reason: Optional[str] = None
    tool: str = Field(default="unknown", description="Tool name")


class ToolParams(BaseModel):
    """Step 2 output: params for the chosen tool."""
    params: dict = Field(default_factory=dict)


class ToolSelection(BaseModel):
    """Combined result."""
    safe: bool = True
    safety_reason: Optional[str] = None
    tool: str = Field(default="unknown", description="MCP tool name to call")
    params: dict = Field(default_factory=dict, description="Tool parameters")


__all__ = ["ToolRoute", "ToolParams", "ToolSelection"]

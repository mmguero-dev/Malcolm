"""Checkpoint serializer with our custom state types explicitly allow-listed.

LangGraph's ``JsonPlusSerializer`` serializes arbitrary types into the msgpack
checkpoint, but on the DESERIALIZE side it gates each type through an allowlist:

* types in the built-in ``SAFE_MSGPACK_TYPES`` frozenset (all the
  ``langchain_core`` message types, ``langgraph.types.Command``, stdlib, …)
  always reconstruct;
* with the permissive default (``allowed_msgpack_modules=True``) every OTHER
  type still reconstructs but logs a one-time warning —
  *"Deserializing unregistered type project.ai.agent.state.AuditEntry …
  This will be blocked in a future version"*;
* with an explicit allowlist, a type that is neither SAFE nor listed is
  **blocked** — and a blocked type does not raise, it comes back as the raw
  ``dict`` of its fields (``ext_hook`` returns ``tup[2]``). Downstream code
  that expects e.g. ``entry.tool_name`` then hits ``AttributeError``.

So the fix for the warnings is an explicit allowlist that lists **every**
custom Pydantic model that can ride an ``AgentState`` checkpoint. Listing too
few is worse than the warning (typed field silently becomes a dict), so this
list must stay complete — the round-trip test in
``tests/test_checkpoint_serde.py`` fails loudly if a populated ``AgentState``
loses a type, which is the guard against this list drifting behind the state
schema.

Why not monkeypatch ``SAFE_MSGPACK_TYPES``: it is a ``frozenset`` (immutable),
and the explicit-allowlist constructor arg is the API LangGraph documents for
exactly this. Why include all of them rather than only the two observed
(AuditEntry, InvestigationDelta): the others (RoutingAttempt,
PendingConfirmation, WorkflowContext) are also ``AgentState`` fields and appear
on other code paths; the selections models are included defensively (they are
stashed as plain dicts today, but listing them costs nothing and future-proofs
against them being checkpointed).
"""
from __future__ import annotations

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from project.ai.agent.selections import ToolParams, ToolRoute, ToolSelection
from project.ai.agent.state import (
    AgentState,
    AuditEntry,
    InvestigationDelta,
    PendingConfirmation,
    RoutingAttempt,
    WorkflowContext,
)

# Every project-defined Pydantic model that can be serialized into a
# checkpoint. Passed as class objects; JsonPlusSerializer normalizes each to a
# ``(module, qualname)`` allowlist key.
CHECKPOINT_STATE_TYPES = (
    AgentState,
    AuditEntry,
    InvestigationDelta,
    RoutingAttempt,
    PendingConfirmation,
    WorkflowContext,
    ToolSelection,
    ToolRoute,
    ToolParams,
)


def make_checkpoint_serde() -> JsonPlusSerializer:
    """Return a serializer that reconstructs our state types without warning.

    Use everywhere a checkpoint saver is built (``OpenSearchSaver`` in
    production, ``MemorySaver(serde=make_checkpoint_serde())`` in eval/tests)
    so both sides of the checkpoint round-trip agree on the allowlist.
    """
    return JsonPlusSerializer(allowed_msgpack_modules=list(CHECKPOINT_STATE_TYPES))

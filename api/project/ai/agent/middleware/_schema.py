"""Pydantic schema composition helper for the middleware wrappers.

Both :func:`audit_wrap` and :func:`paginate` build a ``StructuredTool`` whose
underlying ``_wrapped`` function declares two LangGraph-injected parameters:

* ``state: Annotated[AgentState, InjectedState]``
* ``tool_call_id: Annotated[str, InjectedToolCallId]``

LangChain inspects the function signature to derive the ``args_schema``
unless one is supplied explicitly. The wrappers historically supplied
``args_schema=inner.args_schema`` so the LLM-facing schema would be the
inner tool's verbatim — but this dropped the ``InjectedState`` /
``InjectedToolCallId`` markers from the schema, which broke ``ToolNode``-
driven invocation: ``ToolNode._inject_state`` walks ``args_schema``'s
fields looking for ``InjectedState`` annotations, and when those fields
are missing the injection never happens and ``wrapper.invoke(...)`` fails
with ``TypeError: missing required positional arguments: 'state' and
'tool_call_id'``. This was the defect flagged by the M2-I1-06 acceptance
gate; tests had to call ``wrapper.func(...)`` directly to sidestep it.

This helper composes a new Pydantic model that:

1. Carries every field of the inner ``args_schema`` (the LLM-facing args
   stay identical).
2. Adds the two injected fields with their ``Annotated[..., Injected*]``
   markers.

LangChain filters ``InjectedState`` / ``InjectedToolCallId`` fields out of
the tool-description JSON-schema it builds for the LLM, so the LLM still
sees only the inner-tool fields — the injection markers exist purely to
guide ``ToolNode``'s runtime arg population.

Why a fresh ``create_model()`` per wrapper?
-------------------------------------------
``InjectedState`` and ``InjectedToolCallId`` mark *runtime* injection
points, not data shape, so it is safe to add them to any args schema. We
deliberately do NOT mutate the inner schema in place — mutation would be
shared across all wrappers of the same inner tool, breaking
audit-then-paginate composition (where audit's wrapper points at
paginate's wrapper whose schema is built atop the original inner schema).

A small idempotence sentinel (``_INJECTED_SCHEMA_SENTINEL``) is set on
each composed model so callers (or other wrappers) can detect that a
schema already includes the markers and avoid duplicate composition.
"""
from __future__ import annotations

from typing import Annotated, Any

from langchain_core.tools import InjectedToolCallId
from langgraph.prebuilt import InjectedState
from pydantic import BaseModel, ConfigDict, Field, create_model

from project.ai.agent.state import AgentState


__all__ = ["compose_injected_schema"]


#: Class attribute set on every composed schema so we can short-circuit
#: ``compose_injected_schema(compose_injected_schema(s))`` to a no-op.
_INJECTED_SCHEMA_SENTINEL = "__injected_schema_composed__"


def compose_injected_schema(
    inner_schema: type[BaseModel] | None,
    *,
    name_suffix: str = "WithInjected",
) -> type[BaseModel]:
    """Return a fresh Pydantic model that adds the two injected fields.

    Parameters
    ----------
    inner_schema:
        The original tool's ``args_schema`` (a Pydantic v2 ``BaseModel``
        subclass). May be ``None`` for tools that declare no args; in that
        case the returned schema carries only the two injected fields.
    name_suffix:
        Appended to ``inner_schema.__name__`` to build a recognisable
        debug name for the composed model. Defaults to ``"WithInjected"``.

    Returns
    -------
    type[BaseModel]
        A new Pydantic v2 model class whose fields are the union of the
        inner schema's fields plus:

        * ``state: Annotated[AgentState, InjectedState]``
        * ``tool_call_id: Annotated[str, InjectedToolCallId]``

        Both injected fields are marked optional at the schema level
        (``default=None``) so Pydantic validation does not reject a
        validation pass missing them; ``ToolNode`` always populates them
        before tool invocation, and direct ``.func(...)`` callers continue
        to supply them by keyword.
    """
    if inner_schema is not None and getattr(
        inner_schema, _INJECTED_SCHEMA_SENTINEL, False
    ) is True:
        # Already composed — return as-is to keep the operation idempotent.
        return inner_schema

    base_fields: dict[str, tuple[Any, Any]] = {}
    if inner_schema is not None:
        # Re-declare every field of the inner schema on the composed model.
        # ``model_fields`` is the public Pydantic v2 introspection API.
        for field_name, field_info in inner_schema.model_fields.items():
            # ``Field(...)`` factory rebuilds a FieldInfo equivalent to the
            # original so default / default_factory / metadata round-trip.
            base_fields[field_name] = (field_info.annotation, field_info)

    # Inject the two LangGraph markers. They are optional at the schema
    # level so direct invocation (e.g. unit tests calling .invoke without
    # a graph) doesn't force callers to supply them; ToolNode populates
    # them at runtime regardless.
    base_fields["state"] = (
        Annotated[AgentState, InjectedState],
        Field(default=None),
    )
    base_fields["tool_call_id"] = (
        Annotated[str, InjectedToolCallId],
        Field(default=""),
    )

    inner_name = inner_schema.__name__ if inner_schema is not None else "Empty"
    composed_name = f"{inner_name}{name_suffix}"

    composed = create_model(  # type: ignore[call-overload]
        composed_name,
        __config__=ConfigDict(arbitrary_types_allowed=True),
        **base_fields,
    )

    # Sentinel for idempotence on re-composition.
    setattr(composed, _INJECTED_SCHEMA_SENTINEL, True)
    return composed

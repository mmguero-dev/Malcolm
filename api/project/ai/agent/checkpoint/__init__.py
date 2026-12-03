"""LangGraph checkpoint persistence layer for the prop-langgraph-0513 migration.

Implements P2.2 of the proposal: the ``OpenSearchSaver`` BaseCheckpointSaver
subclass that lets the new StateGraph runtime durably checkpoint AgentState
into OpenSearch (index pattern ``malcolm_ai_checkpoints-*``) with optimistic
concurrency control via ``_seq_no`` / ``_primary_term`` and ``refresh:
"wait_for"`` on critical write paths (R-checkpointer-eventual-consistency
mitigation).

The index template that the saver writes against lives next to this module at
``index_template.json``; idempotent bootstrap of the template into OpenSearch
at container start lands in M1-I2-02.
"""

from .opensearch_saver import OpenSearchSaver

__all__ = ["OpenSearchSaver"]

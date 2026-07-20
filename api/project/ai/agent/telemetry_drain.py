"""Graph-end telemetry drain (prop-grounding-0709/P5.2, issue M3-I1-03).

Projects the in-memory ``state.audit_trail`` — a list of frozen
:class:`project.ai.agent.state.AuditEntry` — into the
``malcolm_ai_telemetry-*` fact table defined by
``agent/checkpoint/malcolm_ai_telemetry_index_template.json`` (M3-I1-01),
in a single batched async pass at graph end.

This is **option (b)** named in ``agent/middleware/audit.py``'s module
docstring. That wrapper DEFERS the OpenSearch write on **both** of its call
surfaces, appending the AuditEntry to state in memory only — so the write
still needs a home, and this module is it: one async pass, off the tool hot
path, over the accumulated trail.

(Option (a) — the async twin ``StructuredTool(coroutine=_awrapped)`` — has
since landed at ``prop-langgraph-0513/M4-I1-02``. The two are complementary,
not alternatives: option (a) is what makes the async-only ``@tool``s runnable
at all, but it still does not itself write to OpenSearch. See the "Option (a)
landed" / "Option (b) landed" sections of ``middleware/audit.py``.)

Note this graph dispatches tools through the hand-rolled ``_tool_executor``
(``agent/graph.py:321``), **not** LangGraph's prebuilt ``ToolNode`` — see the
"Why hand-rolled (not prebuilt ``ToolNode``)" note at ``graph.py:370``.

Shape
-----

Pure projection + injectable IO — the ``corpus_fitness_tier_emit`` /
``matrix_runner`` shape, which is the house style for every shipper in this
tree:

* :func:`entry_to_doc` / :func:`project_audit_trail` are **pure** and need no
  cluster, no credentials, and no event loop. They are the whole testable
  surface.
* :func:`drain_audit_trail` is the IO half: best-effort, **never raises**,
  self-disables when no OpenSearch URL resolves.

Write style
-----------

Mirrors the async-httpx body of ``project.ai.audit.AuditLogger.log``
(``audit.py`` — ``httpx.AsyncClient(verify=..., auth=..., timeout=...)`` inside
a try/except that logs rather than propagates), against ``_bulk`` instead of
``_doc`` because option (b) specifies a batched pass.

It deliberately does **not** call ``audit.log_tool_call``, which the issue
prose cites as the thing to reuse. Two reasons: that function has **zero
callers repo-wide** — modelling a new write path on an unexercised one is how
you inherit a bug nobody has met yet — and it writes to the legacy
``malcolm_ai_audit-*`` daily index, which is not the fact table P5.1 defines.

⚠️ THE COLUMN CONTRACT, AND WHY THERE IS NO ``if v is not None``
----------------------------------------------------------------

Every document this module emits carries **all** of :data:`DRAIN_COLUMNS` —
all 19 mapped fields — with an explicit ``None`` for anything unmeasured on
that row. It never filters keys out.

That is a direct, deliberate refusal of the projection in
``tests/eval/matrix_runner.py`` ``cell_to_doc``::

    doc = {k: v for k, v in cell.items() if k in mapped and v is not None}

which fails twice over for this index. ``k in mapped`` drops an unmapped
column **before** the bulk request, so ``dynamic: strict`` never fires and the
mapping's loud-failure guarantee silently evaporates (the comment at
``matrix_runner.py:228-229`` claiming strict "fails loudly" is false for
exactly this reason; the accurate description is 46 lines later at
``:274-281``). And ``and v is not None`` drops **null-valued mapped fields** —
which is precisely the nullable ``tier_hit`` / ``tier_expected`` /
``tier_correct`` / ``route_confidence`` / ``query_hash`` set this template
exists to reserve. A row that omits ``tier_hit`` and a row that measured
``tier_hit`` as absent are indistinguishable in the index.

Emitting the null explicitly keeps it in ``_source``, where it reads as "we
looked, there was nothing" — the fork's standing rule (an unmeasured value is
``None`` plus an explicit status, never ``0``, never a silently-absent key).

M3-I1-01's ``test_telemetry_index_template.py`` pins the **schema** side of
this contract and, as its own handoff note says, structurally **cannot** catch
a drain that never sends a field. ``test_telemetry_drain.py`` pins the
producer side: :data:`DRAIN_COLUMNS` is a second, independent enumeration of
the contract, checked bidirectionally against the template.

WIRING STATUS: WIRED
--------------------

This module **is** called. It is not a dangling seam.

The caller is :func:`project.ai.routes._drain_telemetry`
(``routes.py:146``), which wraps this module's :func:`drain_audit_trail`
with three things this module deliberately does not own: the
``AI_AUDIT_ENABLED`` gate, the ``query_hash`` derivation, and a
swallow-everything try/except so telemetry can never fail the request.
It runs at each of the three graph-driving endpoints, after the graph run
and off the response's critical path:

===============  ==========================  ==================
``routes.py``    Endpoint                    Route handler
===============  ==========================  ==================
``:400``         ``POST /ask``               ``ask_route``      (``:239``)
``:739``         ``POST /workflow``          ``workflow_route`` (``:619``)
``:1081``        ``POST /execute``           ``execute_route``  (``:891``)
===============  ==========================  ==================

The graph itself is driven with ``graph.ainvoke(...)`` — the M4-I1-04
conversion away from the sync ``graph.invoke(...)``, required because every
``@tool`` in ``agent/tools.py`` is ``async def``. ``_drain_telemetry`` is a
sync function and bridges into the loop through ``routes.py:_run_async``
(``:94``), the same helper the ``ainvoke`` callsites use.

The ``traceId`` join key is read by ``routes.py:_last_trace_id`` (``:122``)
off ``agent/tracing.py``'s ``LangGraphSpanCallbackHandler``, which holds the
hex id of the invocation's spans, and is threaded onto the
:class:`DrainContext` so telemetry rows join back to ``malcolm_ai_traces-*``.

(Historical: M3-I1-03's file ownership was this module + ``middleware/audit.py``
+ tests, and no issue in that iteration owned the ``routes.py`` callsite — so
the drain did originally ship with no caller, and a banner here said so.
**Issue M3-I1-06 closed that gap**; the banner was stale from that point until
it was corrected here.)

Anchors
-------
* P5.2 producer drain: ``docs/ai-integration/proposals/grounding-telemetry-fitness-07-09-2026.md``.
* Deferred write + option (b): ``agent/middleware/audit.py`` module docstring.
* Field contract: ``agent/checkpoint/malcolm_ai_telemetry_index_template.json``.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from project.ai.agent.state import AuditEntry


__all__ = [
    "DRAIN_COLUMNS",
    "EVENT_TYPE_HITL_DECISION",
    "EVENT_TYPE_TOOL_CALL",
    "DrainContext",
    "entry_to_doc",
    "hash_query",
    "project_audit_trail",
    "drain_audit_trail",
    "telemetry_alias",
]

logger = logging.getLogger(__name__)


# --- contract --------------------------------------------------------------

#: Every column this drain emits, on every document, always.
#:
#: The **second independent enumeration** of the M3-I1-01 field contract —
#: written out by hand, never read back out of the template. A projection that
#: derives its key set from the mapping it writes against cannot detect that
#: the two have diverged; it would agree with a template that had lost half its
#: columns. The diff between this tuple and the template's ``properties`` is
#: what ``test_telemetry_drain.py`` checks, in both directions.
DRAIN_COLUMNS: tuple[str, ...] = (
    # --- stamp ---
    "@timestamp",
    # --- join keys ---
    "traceId",
    "thread_id",
    # --- the P5.1 fact columns ---
    "event_type",
    "node_name",
    "tool_name",
    "params_redacted",
    "outcome",
    "size",
    "user_decision",
    "destructive",
    "duration_ms",
    "model_id",
    "surface",
    # --- P5.3 PII: sha256 of the normalized user query, produced by M3-I2-01
    #     (stamped from DrainContext.query_hash; see hash_query) ---
    "query_hash",
    # --- corpus-fitness columns ---
    "tier_hit",
    "tier_expected",
    "tier_correct",
    "route_confidence",
)

#: ``event_type`` for an ordinary audited tool invocation.
EVENT_TYPE_TOOL_CALL: str = "tool_call"

#: ``event_type`` for an entry carrying a human's destructive-tool decision —
#: the ``/confirm`` endpoint's AuditEntry (``routes.py`` builds it with
#: ``user_decision_for_destructive_tools="approved" if approve else "denied"``).
#: Derived per-entry, deterministically, from that field being a real decision;
#: this is not a heuristic and not an inference about intent.
EVENT_TYPE_HITL_DECISION: str = "hitl_decision"

#: Default index/alias. Matches the ``AI_CHECKPOINT_INDEX_PREFIX`` /
#: ``AI_TRACES_INDEX_PREFIX`` precedent in the same bootstrap ``main()`` that
#: M3-I1-02 extends (operator decision D-env-naming, 2026-07-17). The write
#: alias points at ``-000001``; M3-I1-02 creates it.
TELEMETRY_INDEX_PREFIX_ENV: str = "AI_TELEMETRY_INDEX_PREFIX"
DEFAULT_TELEMETRY_PREFIX: str = "malcolm_ai_telemetry"


def telemetry_alias() -> str:
    """The rollover write alias to index into (M3-I1-02 owns its creation)."""
    return os.environ.get(TELEMETRY_INDEX_PREFIX_ENV, DEFAULT_TELEMETRY_PREFIX)


def hash_query(raw_query: str | None) -> str | None:
    """sha256 hex of the **normalized** raw user query, or ``None`` (M3-I2-01).

    This is the PII-safe join key for the M3-I2-04 introspection dashboard/tool:
    it lets "have we seen this query before?" survive **without persisting the
    raw query text anywhere**. Only the 64-char hex digest lands in the fact
    table (``query_hash``); the query string itself is never written to any
    column.

    Normalization — chosen deterministically so identical intent collides:

    * ``.strip()`` — leading/trailing whitespace is not part of the query.
    * ``.lower()`` — case is not part of the query for dedup purposes; "DNS
      tunneling" and "dns tunneling" are the same question and must collide.

    Returns ``None`` (never a sentinel, never the sha256 of the empty string)
    when ``raw_query`` is falsy or normalizes to empty — an absent query is an
    explicit null, matching the fork's standing rule and every other unmeasured
    column in this module. A caller with a real query always gets a stable,
    non-empty digest: same input → same hash, different input → different hash.
    """
    if not raw_query:
        return None
    normalized = raw_query.strip().lower()
    if not normalized:
        return None
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class DrainContext:
    """Per-invocation facts the AuditEntry itself cannot know.

    An ``AuditEntry`` is a tool-level record; these are graph-invocation-level.
    Every one of them defaults to ``None``, and ``None`` reaches the index as
    an explicit null rather than being guessed at.

    Attributes
    ----------
    event_type:
        Applied to entries that carry no human decision. Entries that do are
        stamped :data:`EVENT_TYPE_HITL_DECISION` regardless — see
        :func:`entry_to_doc`.
    model_id:
        The LLM that drove the invocation (e.g. ``phi4:14b-q4_K_M``).
    surface:
        Which caller surface invoked the graph (``ask`` / ``execute`` / …),
        matching the legacy ``AuditLogger.log_ask(surface=...)`` sense.
    duration_ms:
        **Not used for tool rows and deliberately not plumbed to them.** Each
        row's ``duration_ms`` is the inner tool's own measured elapsed time,
        lifted from ``result_summary`` (``middleware/audit.py`` measures it).
        Stamping a graph-wide duration onto every tool row would put a number
        in a per-tool column that was never a per-tool measurement. This field
        is here for a future ``event_type: "ask"`` row, which is the row that
        legitimately owns an invocation-level duration.
    trace_id:
        Hex ``traceId`` join key into ``malcolm_ai_traces-*``. Read from
        ``LangGraphSpanCallbackHandler.last_trace_id`` after the invoke.
    query_hash:
        sha256 of the **normalized** raw user query (see :func:`hash_query`),
        stamped on **every** row of the invocation so all rows of one graph
        run share it and identical queries across runs collide — which is what
        the M3-I2-04 introspection tool dedups on ("seen this query before?").
        It rides here, not on ``AuditEntry``, because the raw query is the
        route's input and never reaches the tool-level audit record. ``None``
        when the caller supplied no query to hash (e.g. ``/execute``, which has
        no natural-language query, or a bare slash-command that rewrites to an
        empty string) — an absent hash is an explicit null, never a guessed or
        placeholder value. **The raw query text is never carried in any column:
        the hash is the whole point** (PII-safe dedup).
    destructive_tools:
        Tool names considered destructive. ``None`` means **not resolved**, and
        the ``destructive`` column is emitted as null rather than as a
        confident ``false`` — "we did not check" and "we checked and it is
        safe" are different facts and must not share an encoding.
    """

    event_type: str = EVENT_TYPE_TOOL_CALL
    model_id: str | None = None
    surface: str | None = None
    duration_ms: int | None = None
    trace_id: str | None = None
    query_hash: str | None = None
    destructive_tools: frozenset[str] | None = None


# --- pure projection -------------------------------------------------------


def _decode_result_summary(result_summary: str) -> dict[str, Any]:
    """Decode the ``result_summary`` JSON blob, tolerantly.

    ``middleware/audit.py``'s ``_build_result_summary`` is the main producer
    and always emits a JSON object, but it is **not the only** producer:
    ``agent/graph.py``, ``agent/safety.py`` and ``agent/workflow_executor.py``
    each construct AuditEntry values with their own summary strings, some of
    which are free-form prose rather than JSON (e.g. ``"noop"``, ``"...out of
    range"``). Those rows are real audit rows and must still reach the fact
    table — with the columns they cannot supply left null.

    Returns ``{}`` for anything that is not a JSON object.
    """
    if not result_summary:
        return {}
    try:
        decoded = json.loads(result_summary)
    except (ValueError, TypeError):
        return {}
    return decoded if isinstance(decoded, dict) else {}


def _coerce_size(value: Any) -> int | None:
    """``size`` is a ``long`` in the mapping; anything else becomes null.

    Note ``bool`` is an ``int`` subclass and is rejected — a ``True`` silently
    indexing as ``1`` is exactly the kind of number-shaped non-measurement this
    column is being kept clean of.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _coerce_str(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _params_redacted(params: dict[str, Any] | None) -> str | None:
    """JSON-encode the (already redacted) params for the keyword column.

    ``params_redacted`` is mapped ``keyword`` + ``ignore_above: 1024``, so it
    must be a **string**: handing OpenSearch a raw object for a keyword field
    is a mapper parsing exception and, under ``dynamic: strict`` with a bulk
    write, takes the document with it. ``ignore_above`` then handles the long
    tail — the value stays in ``_source`` and simply is not indexed, which is
    the M3-I1-01 judgment call this relies on.

    Redaction already happened: ``middleware/audit.py``'s ``_redact_params``
    runs before the AuditEntry is constructed. This does **not** re-redact — the
    values here are already scrubbed.

    ⚠️ KNOWN LIMITATION — nested secrets are NOT redacted (operator decision D2,
    2026-07-17). ``_redact_params`` is shallow *by design* (its docstring: "Only
    the top level is scanned"); it matches sensitive **top-level** key names and
    passes every value through untouched. So a secret nested one level down —
    ``{"filter": {"api_key": "..."}}`` — reaches this column, and the fact
    table, **verbatim**. The M3-I2-01 plan asserted an "env-tunable redaction
    depth" knob; there is no depth to tune (no recursion exists to gate), so the
    knob was dropped and this hole is disclosed instead of papered over. The pin
    lives in ``test_telemetry_drain.py`` as a strict ``xfail``. **Follow-up (out
    of M3 scope): recursive redaction in ``middleware/audit.py:_redact_params``,
    which fixes the live audit path as well as telemetry.**
    """
    if not params:
        return None
    try:
        return json.dumps(params, default=str, separators=(",", ":"))
    except (TypeError, ValueError):
        return None


def entry_to_doc(entry: AuditEntry, ctx: DrainContext | None = None) -> dict[str, Any]:
    """Project one :class:`AuditEntry` into one telemetry document (**pure**).

    The returned dict's key set is exactly :data:`DRAIN_COLUMNS` — always, for
    every entry. Unmeasured columns are present and ``None``.

    The field map (issue M3-I1-03):

    ==============================  ==========================================
    AuditEntry / summary / context  telemetry column
    ==============================  ==========================================
    ``tool_name``                   ``tool_name``
    ``params`` (pre-redacted)       ``params_redacted`` (JSON-encoded)
    ``result_summary["outcome"]``   ``outcome``
    ``result_summary["node_name"]`` ``node_name``
    ``result_summary["size"]``      ``size``
    ``result_summary["tier_hit"]``  ``tier_hit``
    ``result_summary["duration_ms"]``  ``duration_ms``
    ``timestamp``                   ``@timestamp``
    ``thread_id``                   ``thread_id``
    ``user_decision_for_destructive_tools``  ``user_decision``  ← the rename
    ``ctx.trace_id``                ``traceId``
    ``ctx.model_id`` / ``surface``  ``model_id`` / ``surface``
    ==============================  ==========================================

    Emitted as null with no producer, on purpose:

    * ``tier_expected`` / ``tier_correct`` — OQ-007 fixes these as the **eval
      corpus's label** and the deterministic comparison against it. A live
      query is unlabeled; there is no ground truth to compare ``tier_hit`` to.
      No runtime heuristic infers them (Option B was rejected precisely so
      that heuristic error cannot fold itself into ``tier_correct``).
    * ``route_confidence`` — has **no producer anywhere in the repo** and no
      offline mirror; the mapping discloses this in
      ``mappings._meta.unpopulated_fields``. Not this issue's to invent.

    Produced by M3-I2-01, stamped from :class:`DrainContext`:

    * ``query_hash`` — ``ctx.query_hash`` (``None`` when the caller hashed no
      query). The route computes it once via :func:`hash_query` and threads it
      down so **every** row of one invocation carries the same digest. The raw
      query text is deliberately absent from every column — the hash is the
      only trace of it that survives (PII-safe dedup).
    """
    ctx = ctx or DrainContext()
    summary = _decode_result_summary(entry.result_summary)

    user_decision = entry.user_decision_for_destructive_tools
    event_type = (
        EVENT_TYPE_HITL_DECISION
        if user_decision not in (None, "n/a")
        else ctx.event_type
    )

    destructive: bool | None = None
    if ctx.destructive_tools is not None:
        destructive = entry.tool_name in ctx.destructive_tools

    doc: dict[str, Any] = {
        "@timestamp": _isoformat(entry.timestamp),
        "traceId": _coerce_str(ctx.trace_id),
        "thread_id": _coerce_str(entry.thread_id),
        "event_type": event_type,
        "node_name": _coerce_str(summary.get("node_name")),
        "tool_name": _coerce_str(entry.tool_name),
        "params_redacted": _params_redacted(entry.params),
        "outcome": _coerce_str(summary.get("outcome")),
        "size": _coerce_size(summary.get("size")),
        "user_decision": user_decision,
        "destructive": destructive,
        # Per-tool elapsed time, measured by the audit wrapper around the inner
        # call. NOT ctx.duration_ms -- see DrainContext.duration_ms.
        "duration_ms": _coerce_size(summary.get("duration_ms")),
        "model_id": _coerce_str(ctx.model_id),
        "surface": _coerce_str(ctx.surface),
        "query_hash": _coerce_str(ctx.query_hash),
        "tier_hit": _coerce_str(summary.get("tier_hit")),
        "tier_expected": None,
        "tier_correct": None,
        "route_confidence": None,
    }
    # Belt and braces: the key set IS the contract, so assert it here rather
    # than trusting the literal above to stay in step with DRAIN_COLUMNS.
    missing = [c for c in DRAIN_COLUMNS if c not in doc]
    extra = [k for k in doc if k not in DRAIN_COLUMNS]
    if missing or extra:  # pragma: no cover - guarded by test_telemetry_drain
        raise AssertionError(
            f"telemetry doc violates DRAIN_COLUMNS: missing={missing} extra={extra}"
        )
    return doc


def project_audit_trail(
    entries: Iterable[AuditEntry],
    ctx: DrainContext | None = None,
) -> list[dict[str, Any]]:
    """Project a whole ``state.audit_trail`` (**pure**). Input order preserved."""
    ctx = ctx or DrainContext()
    return [entry_to_doc(entry, ctx) for entry in entries]


def _isoformat(value: Any) -> str | None:
    if isinstance(value, datetime.datetime):
        return value.isoformat()
    return None


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


# --- IO (best-effort, never raises) ----------------------------------------


def _bulk_body(docs: Sequence[dict[str, Any]], alias: str) -> str:
    """Build the ndjson bulk body. Auto-generated ids: audit rows are append-
    only events, not idempotent facts — unlike the offline shippers, whose
    natural keys let a re-ship overwrite, two identical tool calls in one
    thread are two real events and must not collapse into one.
    """
    lines: list[str] = []
    for doc in docs:
        lines.append(json.dumps({"index": {"_index": alias}}))
        lines.append(json.dumps(doc, default=str))
    return "\n".join(lines) + "\n"


def _opensearch_target() -> tuple[str, Any, bool] | None:
    """Resolve ``(url, auth, verify)`` from the shared connection settings.

    Imported lazily: ``project.ai.connections`` reaches for the Malcolm runtime
    config, which is not importable outside the API container — and the pure
    projection above must stay hermetically testable without it. Same lazy-
    import shape ``routes.py`` uses for ``AuditLogger``.
    """
    try:
        from project.ai.connections import (  # noqa: PLC0415
            OPENSEARCH_AUTH,
            OPENSEARCH_URL,
            OPENSEARCH_VERIFY_SSL,
        )
    except Exception:  # noqa: BLE001 — absent runtime config = self-disable
        return None
    if not OPENSEARCH_URL:
        return None
    return str(OPENSEARCH_URL), OPENSEARCH_AUTH, bool(OPENSEARCH_VERIFY_SSL)


async def drain_audit_trail(
    entries: Iterable[AuditEntry],
    ctx: DrainContext | None = None,
    *,
    alias: str | None = None,
    client: Any = None,
    timeout: float = 5.0,
) -> dict[str, Any]:
    """Drain ``state.audit_trail`` into ``malcolm_ai_telemetry-*``.

    **Best-effort by contract: never raises.** Mirrors the resilience posture
    of ``AuditLogger.log`` (catch + log) and of the offline shippers (return a
    "skipped" status when no session can be built). Telemetry describing a
    graph run must never be able to fail the graph run — and per OQ-006 this
    index is co-located on Malcolm's own OpenSearch, whose degradation is an
    explicitly accepted coupling.

    Parameters
    ----------
    entries:
        The accumulated ``AuditEntry`` list, i.e. ``snapshot.values["audit_trail"]``.
    ctx:
        Invocation-level facts. See :class:`DrainContext`.
    alias:
        Override the write alias (defaults to :func:`telemetry_alias`).
    client:
        Inject an ``httpx.AsyncClient``-shaped object. The IO seam — supply it
        and this function performs no connection setup of its own.
    timeout:
        Per-request timeout, matching ``AuditLogger.log``'s 5s.

    Returns
    -------
    ``{"status": "ok"|"empty"|"skipped"|"error", "shipped": int, ...}``
    """
    docs = project_audit_trail(entries, ctx)
    if not docs:
        return {"status": "empty", "shipped": 0}

    target_alias = alias or telemetry_alias()
    body = _bulk_body(docs, target_alias)

    try:
        if client is not None:
            resp = await client.post(
                "/_bulk",
                content=body,
                headers={"Content-Type": "application/x-ndjson"},
            )
            return _interpret_bulk_response(resp, len(docs))

        target = _opensearch_target()
        if target is None:
            logger.debug("telemetry drain: no OpenSearch target resolved; skipping")
            return {"status": "skipped", "shipped": 0, "reason": "no OpenSearch URL"}
        os_url, os_auth, os_verify = target

        import httpx  # noqa: PLC0415 — lazy, mirrors the connections import

        async with httpx.AsyncClient(
            verify=os_verify, auth=os_auth, timeout=timeout
        ) as http:
            resp = await http.post(
                f"{os_url}/_bulk",
                content=body,
                headers={"Content-Type": "application/x-ndjson"},
            )
            return _interpret_bulk_response(resp, len(docs))
    except Exception as exc:  # noqa: BLE001 — telemetry never breaks the graph
        logger.exception("telemetry drain failed (%d doc(s) dropped)", len(docs))
        return {"status": "error", "shipped": 0, "reason": f"{type(exc).__name__}: {exc}"}


def _interpret_bulk_response(resp: Any, sent: int) -> dict[str, Any]:
    """Classify a ``_bulk`` response without raising.

    A ``dynamic: strict`` rejection surfaces here, as a per-item error inside a
    200 response — ``_bulk`` does NOT set a non-2xx status for it. Logging the
    first few is the only way that failure is ever seen, since this function
    cannot raise.
    """
    status = getattr(resp, "status_code", None)
    if status not in (200, 201):
        text = str(getattr(resp, "text", ""))[:200]
        logger.warning("telemetry drain: bulk failed %s %s", status, text)
        return {"status": "error", "shipped": 0, "reason": f"HTTP {status}: {text}"}
    try:
        payload = resp.json()
    except Exception:  # noqa: BLE001
        return {"status": "ok", "shipped": sent}
    if isinstance(payload, dict) and payload.get("errors"):
        bad = [
            item
            for item in payload.get("items", [])
            if isinstance(item, dict) and item.get("index", {}).get("error")
        ]
        logger.warning(
            "telemetry drain: %d/%d doc(s) rejected, first: %s",
            len(bad),
            sent,
            json.dumps(bad[:3], default=str)[:400],
        )
        return {"status": "error", "shipped": sent - len(bad), "rejected": len(bad)}
    return {"status": "ok", "shipped": sent}

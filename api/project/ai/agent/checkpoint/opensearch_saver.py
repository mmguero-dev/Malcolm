"""OpenSearch-backed BaseCheckpointSaver for the LangGraph migration.

Implements proposal P2.2
(``docs/ai-integration/proposals/langgraph-migration-05-13-2026.md`` L262-L273):
durable per-thread checkpoint storage for the new StateGraph runtime, with
optimistic concurrency control via OpenSearch's ``_seq_no`` /
``_primary_term`` and ``refresh: "wait_for"`` on critical write paths
(``put`` and ``put_writes``) per the R-checkpointer-eventual-consistency
mitigation in the same proposal.

Scope notes (from the M1-I2-01 issue spec):

* Pure data layer. The saver takes an already-constructed
  ``opensearchpy.OpenSearch`` client via constructor injection and makes
  zero references to Flask app config or environment variables. A future
  helper (out of M1 scope) will assemble that client from the existing
  ``OPENSEARCH_URL`` / curlrc convention.
* Index naming: writes go to ``{index_prefix}-000001``; rollover/ISM is
  deferred to a later iteration. ``index_prefix`` is parameterised purely
  to keep test data namespaced.
* Document shape: one OpenSearch document per checkpoint, keyed
  ``{thread_id}:{checkpoint_ns}:{checkpoint_id}``. The opaque payloads
  (``checkpoint``, ``metadata``, ``pending_writes`` items) are stored as
  ``{type, data}`` where ``data`` is base64'd
  ``JsonPlusSerializer.dumps_typed`` output -- OpenSearch never needs to
  index them, only persist them.
* Atomicity: first write of a given checkpoint_id uses
  ``op_type=create``; subsequent overwrites of the same doc carry
  ``if_seq_no`` / ``if_primary_term`` constraints. A concurrent writer
  beating us surfaces as ``CheckpointConflictError`` (a local RuntimeError
  subclass -- 0.3.x ``langgraph.errors`` does not export a checkpoint-
  conflict class).
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import AsyncIterator, Iterator, Sequence
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    WRITES_IDX_MAP,
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    SerializerProtocol,
    get_checkpoint_id,
    get_checkpoint_metadata,
)
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer  # noqa: F401 (docstring ref)

from .serde import make_checkpoint_serde

if TYPE_CHECKING:
    from opensearchpy import OpenSearch


class CheckpointConflictError(RuntimeError):
    """Raised when a concurrent writer beats us to overwriting a checkpoint.

    Maps to OpenSearch's ``version_conflict_engine_exception`` (HTTP 409)
    on a PUT that supplied stale ``if_seq_no`` / ``if_primary_term`` values
    or an ``op_type=create`` against an already-existing doc.
    """


# Bounded retry budget for ``put``'s optimistic-concurrency loop. Tuned to
# survive the common in-process race between interleaved ``put_writes`` and
# ``put`` calls inside a single langgraph pregel tick, while still failing
# loudly for true cross-process writer collisions.
_MAX_PUT_RETRIES = 5


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _doc_id(thread_id: str, checkpoint_ns: str, checkpoint_id: str) -> str:
    """Build the OpenSearch ``_id`` for a checkpoint doc.

    Format: ``{thread_id}:{checkpoint_ns}:{checkpoint_id}``. Stable, unique
    per checkpoint, and lets ``get_tuple`` short-circuit to a single-doc
    GET when the caller already knows the checkpoint_id.
    """
    return f"{thread_id}:{checkpoint_ns}:{checkpoint_id}"


def _encode_typed(payload: tuple[str, bytes]) -> dict[str, str]:
    """Convert a ``serde.dumps_typed`` tuple into a JSON-safe dict.

    ``JsonPlusSerializer.dumps_typed`` returns ``(type_name, raw_bytes)``;
    OpenSearch can't store raw bytes verbatim in a JSON document, so we
    base64-encode the payload. ``_decode_typed`` is the inverse.
    """
    type_name, data = payload
    return {"type": type_name, "data": base64.b64encode(data).decode("ascii")}


def _decode_typed(blob: dict[str, str]) -> tuple[str, bytes]:
    """Inverse of :func:`_encode_typed`."""
    return blob["type"], base64.b64decode(blob["data"].encode("ascii"))


def _version_from_checkpoint_id(checkpoint_id: str) -> int:
    """Derive a monotonic integer ``version`` from a checkpoint_id.

    LangGraph generates checkpoint_ids as ULID-like sortable strings (the
    first 10 chars encode a timestamp). Sorting by the raw string already
    yields chronological order, but we also persist a ``version`` long so
    that an OpenSearch ``range`` query on ``version`` can use ``before``
    bounds efficiently in ``list``.

    Strategy: take a stable hash of the id -- but since checkpoint_ids ARE
    already lexicographically sortable, we just hash to a deterministic
    big int. For ordering correctness across a single thread we use the
    raw string in the sort key, falling back to ``version`` only for
    optional range filtering.

    Implementation: read first 16 hex chars of a sha256 of the id. Pure
    function, no IO. Good enough to put a long-typed field in the mapping
    while still letting the saver sort by ``checkpoint_id`` (a keyword) in
    real query paths.
    """
    # Lightweight: just use the lexical-order-preserving prefix of the id
    # if it's all hex-decodable; else fall back to a hash. We don't need
    # this to be cryptographic, only deterministic and fits in a long.
    try:
        # First 12 chars of a langgraph checkpoint_id are time-monotonic
        # ULID base32 -- decoding for "version" use is overkill. Cheap path:
        return int.from_bytes(checkpoint_id.encode("utf-8")[:8], "big", signed=False) >> 1
    except Exception:
        # Fallback (should never hit in practice).
        return abs(hash(checkpoint_id))


def _now_iso() -> str:
    """Return current UTC time as an ISO8601 string (date-mapping-friendly)."""
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Saver
# ---------------------------------------------------------------------------


class OpenSearchSaver(BaseCheckpointSaver):
    """OpenSearch-backed implementation of LangGraph's ``BaseCheckpointSaver``.

    See module docstring for the architectural rationale. The four
    BaseCheckpointSaver hooks (``put`` / ``get_tuple`` / ``list`` /
    ``put_writes``) are implemented synchronously against the injected
    ``opensearchpy.OpenSearch`` client; async variants delegate to
    ``asyncio.to_thread`` so callers in async graph nodes don't block the
    event loop.
    """

    def __init__(
        self,
        client: "OpenSearch",
        *,
        index_prefix: str = "malcolm_ai_checkpoints",
        serde: SerializerProtocol | None = None,
    ) -> None:
        """Construct a saver bound to an OpenSearch client.

        Args:
            client: A ready-to-use ``opensearchpy.OpenSearch`` instance.
                The saver does not own the client's lifecycle.
            index_prefix: Base index name; the saver actually writes to
                ``{index_prefix}-000001``. Tests pass a unique prefix to
                isolate their data; production uses the default.
            serde: Optional override of the LangChain serializer protocol.
                Defaults to :func:`make_checkpoint_serde`, a
                ``JsonPlusSerializer`` with our custom state types explicitly
                allow-listed so checkpoint deserialization neither warns
                ("unregistered type … blocked in a future version") nor
                silently degrades a typed field to a raw dict. See
                ``agent/checkpoint/serde.py``.
        """
        super().__init__(serde=serde or make_checkpoint_serde())
        self.client = client
        self.index_prefix = index_prefix
        self.index_name = f"{index_prefix}-000001"

    # ------------------------------------------------------------------ #
    # internal helpers
    # ------------------------------------------------------------------ #

    def _get_doc(
        self, doc_id: str
    ) -> tuple[dict[str, Any], int, int] | None:
        """Fetch a doc by id; return ``(source, seq_no, primary_term)`` or None.

        Wraps the OpenSearch ``get`` API; treats 404 as "no doc" and
        returns ``None`` so callers can branch into "create" vs
        "overwrite" paths cleanly.
        """
        # opensearchpy raises NotFoundError on 404; catch it directly to
        # keep the call sites flat.
        from opensearchpy.exceptions import NotFoundError

        try:
            hit = self.client.get(index=self.index_name, id=doc_id)
        except NotFoundError:
            return None
        return hit["_source"], hit["_seq_no"], hit["_primary_term"]

    def _hit_to_tuple(self, hit: dict[str, Any]) -> CheckpointTuple:
        """Convert an OpenSearch hit (``_source``) into a CheckpointTuple."""
        src = hit["_source"]
        thread_id = src["thread_id"]
        checkpoint_ns = src["checkpoint_ns"]
        checkpoint_id = src["checkpoint_id"]
        parent_checkpoint_id = src.get("parent_checkpoint_id")

        checkpoint: Checkpoint = self.serde.loads_typed(
            _decode_typed(src["checkpoint"])
        )
        metadata: CheckpointMetadata = self.serde.loads_typed(
            _decode_typed(src["metadata"])
        )

        pending_writes = [
            (
                pw["task_id"],
                pw["channel"],
                self.serde.loads_typed(
                    (pw["value_type"], base64.b64decode(pw["value_data"]))
                ),
            )
            for pw in src.get("pending_writes", []) or []
        ]

        config: RunnableConfig = {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }
        parent_config: RunnableConfig | None = (
            {
                "configurable": {
                    "thread_id": thread_id,
                    "checkpoint_ns": checkpoint_ns,
                    "checkpoint_id": parent_checkpoint_id,
                }
            }
            if parent_checkpoint_id
            else None
        )
        return CheckpointTuple(
            config=config,
            checkpoint=checkpoint,
            metadata=metadata,
            parent_config=parent_config,
            pending_writes=pending_writes,
        )

    # ------------------------------------------------------------------ #
    # BaseCheckpointSaver: put
    # ------------------------------------------------------------------ #

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Persist a checkpoint with atomic-overwrite semantics.

        See class docstring for the ``_seq_no`` / ``_primary_term`` story.
        Carries ``refresh="wait_for"`` so that the very next ``get_tuple``
        on this thread sees the write -- the R-checkpointer-eventual-
        consistency mitigation.
        """
        configurable = config["configurable"]
        thread_id: str = configurable["thread_id"]
        checkpoint_ns: str = configurable.get("checkpoint_ns", "")
        checkpoint_id: str = checkpoint["id"]
        parent_checkpoint_id: str | None = configurable.get("checkpoint_id")

        doc_id = _doc_id(thread_id, checkpoint_ns, checkpoint_id)
        merged_metadata = get_checkpoint_metadata(config, metadata)

        # Serialize the opaque payloads via the serde protocol; store as
        # {type, base64(data)} so the document is pure-JSON.
        checkpoint_blob = _encode_typed(self.serde.dumps_typed(checkpoint))
        metadata_blob = _encode_typed(self.serde.dumps_typed(merged_metadata))

        body: dict[str, Any] = {
            "thread_id": thread_id,
            "checkpoint_ns": checkpoint_ns,
            "checkpoint_id": checkpoint_id,
            "parent_checkpoint_id": parent_checkpoint_id,
            "ts": _now_iso(),
            "version": _version_from_checkpoint_id(checkpoint_id),
            "checkpoint": checkpoint_blob,
            "metadata": metadata_blob,
            # Persist channel_versions as opaque so the strict mapping is
            # satisfied without us listing every possible channel name.
            "channel_versions": _encode_typed(
                self.serde.dumps_typed(dict(new_versions))
            ),
            "pending_writes": [],
        }

        # Retry the read-merge-write cycle on legitimate version conflicts
        # caused by interleaved ``put_writes`` (which can run concurrently
        # against the same checkpoint_id during a single langgraph pregel
        # tick). After ``_MAX_PUT_RETRIES`` exhausted attempts we surface
        # CheckpointConflictError so true cross-process races still fail
        # loudly (see test_concurrency_conflict_raises_CheckpointConflictError,
        # which monkeypatches ``_get_doc`` to always return a stale snapshot
        # — that test passes through every retry and reaches the raise).
        last_exc: Exception | None = None
        for _attempt in range(_MAX_PUT_RETRIES):
            existing = self._get_doc(doc_id)
            try:
                if existing is None:
                    # First write of this checkpoint_id: create-only.
                    self.client.index(
                        index=self.index_name,
                        id=doc_id,
                        body=body,
                        op_type="create",
                        refresh="wait_for",
                    )
                else:
                    # Overwrite with optimistic concurrency on (_seq_no, _term).
                    # Preserve existing pending_writes -- put() must not blow
                    # away writes recorded by put_writes() between checkpoints.
                    _src, seq_no, primary_term = existing
                    body["pending_writes"] = _src.get("pending_writes", []) or []
                    self.client.index(
                        index=self.index_name,
                        id=doc_id,
                        body=body,
                        if_seq_no=seq_no,
                        if_primary_term=primary_term,
                        refresh="wait_for",
                    )
                # success — break out of the retry loop.
                last_exc = None
                break
            except Exception as e:  # noqa: BLE001
                if _is_version_conflict(e):
                    # Re-read and retry. ``put_writes``-induced bumps to
                    # the doc are common during a single invoke; only a
                    # true cross-writer race survives this loop.
                    last_exc = e
                    continue
                raise
        if last_exc is not None:
            raise CheckpointConflictError(
                f"Concurrent writer beat us to checkpoint {doc_id} "
                f"after {_MAX_PUT_RETRIES} retries"
            ) from last_exc

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    # ------------------------------------------------------------------ #
    # BaseCheckpointSaver: get_tuple
    # ------------------------------------------------------------------ #

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        """Return the requested or latest checkpoint for a thread.

        If ``config["configurable"]["checkpoint_id"]`` is set, do a direct
        ``_id`` GET; otherwise query by ``thread_id`` + ``checkpoint_ns``
        sorted by ``checkpoint_id`` (keyword, lexically sortable since
        langgraph ids are ULID-prefix) descending, size 1.
        """
        thread_id: str = config["configurable"]["thread_id"]
        checkpoint_ns: str = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id: str | None = get_checkpoint_id(config)

        if checkpoint_id is not None:
            existing = self._get_doc(_doc_id(thread_id, checkpoint_ns, checkpoint_id))
            if existing is None:
                return None
            src, _seq, _term = existing
            return self._hit_to_tuple({"_source": src})

        # Latest-by-id query.
        query = {
            "size": 1,
            "sort": [{"checkpoint_id": {"order": "desc"}}],
            "query": {
                "bool": {
                    "filter": [
                        {"term": {"thread_id": thread_id}},
                        {"term": {"checkpoint_ns": checkpoint_ns}},
                    ]
                }
            },
        }
        # Reads don't need wait_for; the writer's refresh="wait_for" already
        # blocked until the doc is searchable.
        res = self.client.search(
            index=f"{self.index_prefix}-*", body=query, ignore=[404]
        )
        hits = res.get("hits", {}).get("hits", []) if isinstance(res, dict) else []
        if not hits:
            return None
        return self._hit_to_tuple(hits[0])

    # ------------------------------------------------------------------ #
    # BaseCheckpointSaver: list
    # ------------------------------------------------------------------ #

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,  # noqa: A002 -- BaseCheckpointSaver dictates the name
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        """Yield checkpoint tuples for a thread, version-descending.

        ``before`` is treated as an exclusive upper bound on ``version``
        (the long field, monotonic with checkpoint_id). ``filter`` keys
        match metadata-derived top-level fields where they exist; the
        opaque ``metadata`` blob can't be filtered server-side, so any
        unknown filter key falls through to a client-side post-filter on
        the deserialized metadata.
        """
        # Build the base bool query.
        filters: list[dict[str, Any]] = []
        if config is not None:
            cfg = config["configurable"]
            filters.append({"term": {"thread_id": cfg["thread_id"]}})
            ns = cfg.get("checkpoint_ns")
            if ns is not None:
                filters.append({"term": {"checkpoint_ns": ns}})
            cid = get_checkpoint_id(config)
            if cid is not None:
                filters.append({"term": {"checkpoint_id": cid}})
        if before is not None:
            before_id = get_checkpoint_id(before)
            if before_id is not None:
                filters.append(
                    {
                        "range": {
                            "version": {
                                "lt": _version_from_checkpoint_id(before_id)
                            }
                        }
                    }
                )
        # `filter` is on the opaque metadata blob -- best-effort: top-level
        # docs we mirror to the doc body, leave the rest for post-filter.

        size = limit if (limit is not None and limit > 0) else 100
        body = {
            "size": size,
            "sort": [
                {"version": {"order": "desc"}},
                {"checkpoint_id": {"order": "desc"}},
            ],
            "query": {"bool": {"filter": filters}} if filters else {"match_all": {}},
        }
        res = self.client.search(
            index=f"{self.index_prefix}-*", body=body, ignore=[404]
        )
        if not isinstance(res, dict):
            return
        hits = res.get("hits", {}).get("hits", []) or []
        produced = 0
        for hit in hits:
            tup = self._hit_to_tuple(hit)
            if filter:
                meta = tup.metadata or {}
                if not all(meta.get(k) == v for k, v in filter.items()):
                    continue
            yield tup
            produced += 1
            if limit is not None and produced >= limit:
                return

    # ------------------------------------------------------------------ #
    # BaseCheckpointSaver: put_writes
    # ------------------------------------------------------------------ #

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        """Append per-task pending writes to the current checkpoint doc.

        Uses OpenSearch's ``_update`` API with a scripted upsert so the
        read-modify-write of ``pending_writes`` is single-round-trip,
        benefits from OpenSearch-side locking, AND creates the parent
        checkpoint doc if it doesn't yet exist. Dedup matches the
        in-memory saver: same ``(task_id, idx)`` slot is skipped unless
        the channel is one of the special ``WRITES_IDX_MAP`` keys
        (errors/interrupts/etc.), in which case the same slot is
        overwritten.

        Carries ``refresh="wait_for"`` -- HITL resume reads back the
        pending_writes immediately on the next graph step.

        Upsert semantics rationale
        --------------------------
        LangGraph's interrupt/resume flow can call ``put_writes`` for a
        new ``checkpoint_id`` before the corresponding ``put`` lands the
        parent doc — this happens on the resume path through
        ``interrupt_before=["tool_executor"]``. Previously the bare
        ``client.update`` raised ``NotFoundError(404,
        'document_missing_exception')``, surfacing as HTTP 500 from the
        operator-facing ``/mapi/ai/v1/confirm`` route. The
        ``MemorySaver`` test counterpart tolerates this via defaultdict,
        which is why the unit-test suite did not catch the regression.

        ``scripted_upsert: true`` runs the script on both the
        already-existing-doc path AND the freshly-upserted-doc path; the
        ``upsert`` body provides the minimal initial doc shape that
        satisfies the index template's strict mapping (``thread_id``,
        ``checkpoint_ns``, ``checkpoint_id``, empty ``pending_writes``).
        A subsequent ``put`` for the same ``checkpoint_id`` will
        overwrite this skeleton with the full payload while preserving
        the ``pending_writes`` we appended (see ``put`` -- the
        overwrite path explicitly re-reads ``pending_writes`` from the
        existing doc before writing).
        """
        configurable = config["configurable"]
        thread_id: str = configurable["thread_id"]
        checkpoint_ns: str = configurable.get("checkpoint_ns", "")
        checkpoint_id: str = configurable["checkpoint_id"]
        doc_id = _doc_id(thread_id, checkpoint_ns, checkpoint_id)

        # Build the new write entries client-side; the script then merges
        # them into the array with the dedup rules.
        new_entries: list[dict[str, Any]] = []
        for idx, (channel, value) in enumerate(writes):
            slot = WRITES_IDX_MAP.get(channel, idx)
            type_name, data_bytes = self.serde.dumps_typed(value)
            new_entries.append(
                {
                    "task_id": task_id,
                    "task_path": task_path,
                    "channel": channel,
                    "slot": slot,
                    "value_type": type_name,
                    "value_data": base64.b64encode(data_bytes).decode("ascii"),
                }
            )

        # Painless script: for each incoming entry, replace any existing
        # entry with the same (task_id, slot) when slot >= 0, otherwise
        # always overwrite (the negative-slot special channels). With
        # scripted_upsert, the script runs on both the existing-doc path
        # (ctx._source is the current doc) and the fresh-upsert path
        # (ctx._source starts as the ``upsert`` body below).
        script_source = (
            "if (ctx._source.pending_writes == null) "
            "{ ctx._source.pending_writes = []; } "
            "for (entry in params.new_entries) { "
            "    boolean replaced = false; "
            "    for (int i = 0; i < ctx._source.pending_writes.size(); i++) { "
            "        def existing = ctx._source.pending_writes[i]; "
            "        if (existing.task_id == entry.task_id "
            "            && existing.slot == entry.slot) { "
            "            if (entry.slot < 0) { "
            "                ctx._source.pending_writes[i] = entry; "
            "            } "
            "            replaced = true; "
            "            break; "
            "        } "
            "    } "
            "    if (!replaced) { ctx._source.pending_writes.add(entry); } "
            "}"
        )

        # Minimal initial doc when upserting (no parent ``put`` yet).
        # Field set chosen to satisfy the index template's ``dynamic:
        # strict`` mapping. ``checkpoint`` / ``metadata`` /
        # ``channel_versions`` / ``parent_checkpoint_id`` / ``ts`` /
        # ``version`` are intentionally absent on the upsert skeleton --
        # those mapping properties allow missing values; if a subsequent
        # ``put`` lands for the same id it will populate them.
        upsert_body: dict[str, Any] = {
            "thread_id": thread_id,
            "checkpoint_ns": checkpoint_ns,
            "checkpoint_id": checkpoint_id,
            "pending_writes": [],
        }

        try:
            self.client.update(
                index=self.index_name,
                id=doc_id,
                body={
                    "script": {
                        "source": script_source,
                        "lang": "painless",
                        "params": {"new_entries": new_entries},
                    },
                    "upsert": upsert_body,
                    "scripted_upsert": True,
                },
                refresh="wait_for",
                retry_on_conflict=3,
            )
        except Exception as e:  # noqa: BLE001
            if _is_version_conflict(e):
                raise CheckpointConflictError(
                    f"Concurrent put_writes on {doc_id} exhausted retries"
                ) from e
            raise

    # ------------------------------------------------------------------ #
    # Async wrappers
    # ------------------------------------------------------------------ #

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        """Async wrapper around :meth:`put` via ``asyncio.to_thread``."""
        return await asyncio.to_thread(
            self.put, config, checkpoint, metadata, new_versions
        )

    async def aget_tuple(
        self, config: RunnableConfig
    ) -> CheckpointTuple | None:
        """Async wrapper around :meth:`get_tuple`."""
        return await asyncio.to_thread(self.get_tuple, config)

    async def alist(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,  # noqa: A002
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> AsyncIterator[CheckpointTuple]:
        """Async wrapper around :meth:`list`.

        The sync ``list`` is a generator; we materialise it on a worker
        thread and re-yield from the async coroutine to keep semantics
        equivalent across sync/async paths.
        """
        items = await asyncio.to_thread(
            lambda: list(
                self.list(config, filter=filter, before=before, limit=limit)
            )
        )
        for item in items:
            yield item

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        """Async wrapper around :meth:`put_writes`."""
        await asyncio.to_thread(
            self.put_writes, config, writes, task_id, task_path
        )


# ---------------------------------------------------------------------------
# Local helpers (kept out of the class so they don't leak into the MRO API).
# ---------------------------------------------------------------------------


def _is_version_conflict(exc: BaseException) -> bool:
    """True iff ``exc`` represents an OpenSearch version-conflict / 409.

    opensearchpy raises ``ConflictError`` (subclass of
    ``TransportError``) for both ``op_type=create`` against existing docs
    and ``if_seq_no/_primary_term`` mismatches. We detect by either the
    class name or by inspecting the status code on a generic
    ``TransportError`` since the class hierarchy has shifted between
    opensearch-py 2.x and 3.x.
    """
    try:
        from opensearchpy.exceptions import ConflictError  # type: ignore[attr-defined]

        if isinstance(exc, ConflictError):
            return True
    except ImportError:
        pass
    status = getattr(exc, "status_code", None)
    if status == 409:
        return True
    # opensearchpy.TransportError.error sometimes carries the engine
    # exception name verbatim.
    err_name = getattr(exc, "error", None)
    if isinstance(err_name, str) and "version_conflict" in err_name:
        return True
    return False

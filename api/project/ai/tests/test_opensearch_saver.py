"""Integration tests for :class:`project.ai.agent.checkpoint.OpenSearchSaver`.

Exercises the BaseCheckpointSaver contract against a live OpenSearch
cluster (the in-compose ``opensearch`` service, or a developer-local
instance addressed via ``PYTEST_OPENSEARCH_URL``). All tests in this
file are decorated with ``pytest.mark.opensearch`` via the module-level
``pytestmark`` so they are easy to opt-in/opt-out at the CLI; the file
is additionally guarded by a one-shot reachability probe at collection
time which cleanly skips every test when OpenSearch is unreachable.

Fixture strategy (per M1-I2-03 spec):

* ``fresh_saver`` — function-scoped. Generates a per-test unique
  ``index_prefix`` (``malcolm_ai_checkpoints_pytest_{uuid8}``), PUTs the
  index template scoped to that prefix, creates ``{prefix}-000001`` and
  yields a freshly constructed :class:`OpenSearchSaver`. Teardown
  DELETEs both the index and the template (best-effort).
* ``restarted_saver(fresh_saver)`` — function-scoped. Constructs a
  *second* :class:`OpenSearchSaver` bound to the same ``index_prefix``
  as ``fresh_saver`` to simulate a process boundary; relies on
  ``fresh_saver``'s teardown for cleanup.

Refs: prop-langgraph-0513 P2.2; iteration plan M1-I2-03.
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

# ---------------------------------------------------------------------------
# Module-level marker so the spec's "skip when OpenSearch unreachable"
# requirement and the "decorated with pytest.mark.opensearch" requirement
# are both satisfied from one place.
# ---------------------------------------------------------------------------
pytestmark = pytest.mark.opensearch


# ---------------------------------------------------------------------------
# Configuration: env-driven, with curlrc fallback (matches bootstrap.py).
# ---------------------------------------------------------------------------

_REPO_ROOT = Path(__file__).resolve().parents[4]
_DEFAULT_CURLRC = _REPO_ROOT / ".opensearch.primary.curlrc"


def _parse_curlrc(path: Path) -> dict[str, Any]:
    """Mini parser for the curlrc subset used by malcolm (user/password/insecure)."""
    result: dict[str, Any] = {"user": None, "password": None, "insecure": False}
    if not path.is_file():
        return result
    item_re = re.compile(r"^([^\s:=]+)((\s*[:=]?\s*)(.*))?$")
    for raw in path.read_text().splitlines():
        if raw.startswith("#"):
            continue
        line = raw.strip().lstrip("-")
        m = item_re.match(line)
        if not m:
            continue
        key = m.group(1)
        value = (m.group(4) or "").strip().strip('"')
        if key == "user" and ":" in value:
            u, p = value.split(":", 1)
            result["user"] = u
            result["password"] = p
        elif key == "insecure":
            result["insecure"] = True
        elif key in ("user", "password"):
            result[key] = value
    return result


def _resolve_config() -> dict[str, Any]:
    """Resolve OpenSearch connection config from env + curlrc fallback."""
    url = os.environ.get("PYTEST_OPENSEARCH_URL", "https://localhost:9200")
    user = os.environ.get("PYTEST_OPENSEARCH_USER")
    password = os.environ.get("PYTEST_OPENSEARCH_PASSWORD")
    verify = os.environ.get("PYTEST_OPENSEARCH_VERIFY", "false").lower() == "true"
    if not (user and password):
        creds = _parse_curlrc(_DEFAULT_CURLRC)
        user = user or creds.get("user")
        password = password or creds.get("password")
    return {"url": url, "user": user, "password": password, "verify": verify}


_CFG = _resolve_config()


def _build_client():
    """Construct an opensearchpy client from the resolved config."""
    from opensearchpy import OpenSearch  # imported lazily so collection works

    kwargs: dict[str, Any] = {"hosts": [_CFG["url"]]}
    if _CFG["url"].startswith("https://"):
        kwargs["verify_certs"] = _CFG["verify"]
        kwargs["ssl_assert_hostname"] = False
        kwargs["ssl_show_warn"] = False
    if _CFG["user"]:
        kwargs["http_auth"] = (_CFG["user"], _CFG["password"])
    return OpenSearch(**kwargs)


# ---------------------------------------------------------------------------
# Collection-time reachability probe. If OpenSearch is down or the env is
# misconfigured we skip the *whole* file cleanly so the file remains
# collectable in CI / dev environments without OpenSearch.
# ---------------------------------------------------------------------------

try:  # pragma: no cover -- import guards
    import opensearchpy  # noqa: F401
except Exception as _imp_exc:  # noqa: BLE001
    pytest.skip(
        f"opensearch-py not installed: {_imp_exc}", allow_module_level=True
    )

try:
    _probe = _build_client()
    if not _probe.ping():
        raise RuntimeError("ping returned False")
except Exception as _probe_exc:  # noqa: BLE001
    pytest.skip(
        f"OpenSearch unreachable at {_CFG['url']}: {_probe_exc}",
        allow_module_level=True,
    )


# ---------------------------------------------------------------------------
# Saver / Checkpoint imports (deferred so the skip above can fire first).
# ---------------------------------------------------------------------------

# Make sure project/ai/agent/... resolves; api/conftest.py prepends api/ to
# sys.path, but explicit insertion keeps the file runnable from any cwd.
_API_DIR = str(Path(__file__).resolve().parents[3])
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from langgraph.checkpoint.base import (  # noqa: E402
    Checkpoint,
    CheckpointMetadata,
)

from project.ai.agent.checkpoint import OpenSearchSaver  # noqa: E402
from project.ai.agent.checkpoint.opensearch_saver import (  # noqa: E402
    CheckpointConflictError,
)


_TEMPLATE_JSON = (
    Path(__file__).resolve().parents[1]
    / "agent"
    / "checkpoint"
    / "index_template.json"
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_checkpoint(
    checkpoint_id: str | None = None,
    *,
    channel_values: dict[str, Any] | None = None,
) -> Checkpoint:
    """Build a minimal but realistic :class:`Checkpoint` for round-tripping."""
    cid = checkpoint_id or str(uuid.uuid4())
    cv = channel_values if channel_values is not None else {"messages": []}
    return Checkpoint(
        v=1,
        id=cid,
        ts=datetime.now(timezone.utc).isoformat(),
        channel_values=cv,
        channel_versions={"messages": "1"},
        versions_seen={},
        updated_channels=list(cv.keys()),
    )


def _make_metadata(step: int = 0) -> CheckpointMetadata:
    return CheckpointMetadata(source="loop", step=step, parents={})


def _ulid_like(seq: int) -> str:
    """A monotonically sortable checkpoint_id for ordering tests.

    The real langgraph-generated ids are ULID-prefix lexicographically
    sortable; we mimic that property with a fixed-width zero-padded
    integer prefix so the keyword sort order is deterministic.
    """
    return f"01HZZZZZZZZZZZZZZ{seq:08d}{uuid.uuid4().hex[:6]}"


def _config(thread_id: str, checkpoint_id: str | None = None) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "configurable": {
            "thread_id": thread_id,
            "checkpoint_ns": "",
        }
    }
    if checkpoint_id is not None:
        cfg["configurable"]["checkpoint_id"] = checkpoint_id
    return cfg


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def os_client():
    """Session-equivalent client; one fresh per test keeps cleanup simple."""
    client = _build_client()
    yield client
    try:
        client.close()
    except Exception:  # noqa: BLE001
        pass


@pytest.fixture
def fresh_saver(os_client):
    """Per-test unique-prefix saver.

    Setup: PUT a scoped index template + create ``{prefix}-000001``.
    Yields: ``OpenSearchSaver`` bound to the prefix and the shared client.
    Teardown: best-effort DELETE of both index and template.

    Exposes the chosen ``index_prefix`` as ``saver.index_prefix`` so any
    consumer (notably :func:`restarted_saver`) can re-bind to the same
    backing index.
    """
    prefix = f"malcolm_ai_checkpoints_pytest_{uuid.uuid4().hex[:8]}"
    index = f"{prefix}-000001"

    # PUT the prefix-scoped index template (rewrite index_patterns).
    template_body = json.loads(_TEMPLATE_JSON.read_text())
    template_body["index_patterns"] = [f"{prefix}-*"]
    os_client.indices.put_index_template(name=prefix, body=template_body)

    # Create the rollover-target index.
    os_client.indices.create(index=index)

    saver = OpenSearchSaver(client=os_client, index_prefix=prefix)
    try:
        yield saver
    finally:
        # Best-effort cleanup so a half-failed test does not leak state.
        try:
            os_client.indices.delete(index=f"{prefix}-*", ignore=[404])
        except Exception:  # noqa: BLE001
            pass
        try:
            os_client.indices.delete_index_template(name=prefix, ignore=[404])
        except Exception:  # noqa: BLE001
            pass


@pytest.fixture
def restarted_saver(fresh_saver, os_client):
    """Second saver instance bound to ``fresh_saver``'s index prefix.

    Simulates a process restart -- a brand-new ``OpenSearchSaver`` object
    pointed at the same backing index. Does NOT (re)create the index;
    teardown is handled by ``fresh_saver``.
    """
    return OpenSearchSaver(
        client=os_client, index_prefix=fresh_saver.index_prefix
    )


# ---------------------------------------------------------------------------
# Tests (one per acceptance criterion in M1-I2-03)
# ---------------------------------------------------------------------------


def test_put_then_get_roundtrip_preserves_payload(fresh_saver):
    """Acceptance (a): put-then-get round-trip preserves the checkpoint payload."""
    thread_id = str(uuid.uuid4())
    cp = _make_checkpoint(
        channel_values={"messages": ["hello", "world"], "counter": 42}
    )
    md = _make_metadata(step=1)

    out_cfg = fresh_saver.put(_config(thread_id), cp, md, {"messages": "1"})
    assert out_cfg["configurable"]["checkpoint_id"] == cp["id"]

    tup = fresh_saver.get_tuple(_config(thread_id, cp["id"]))
    assert tup is not None
    assert tup.checkpoint["id"] == cp["id"]
    assert tup.checkpoint["channel_values"] == cp["channel_values"]
    assert tup.checkpoint["channel_versions"] == cp["channel_versions"]
    assert tup.metadata["source"] == "loop"
    assert tup.metadata["step"] == 1
    assert tup.pending_writes == []


def test_list_returns_latest_first(fresh_saver):
    """Acceptance (b): list returns latest first (sorted by checkpoint_id desc)."""
    thread_id = str(uuid.uuid4())
    ids = [_ulid_like(i) for i in range(3)]
    for i, cid in enumerate(ids):
        cp = _make_checkpoint(checkpoint_id=cid)
        fresh_saver.put(_config(thread_id), cp, _make_metadata(step=i), {"messages": "1"})

    results = list(fresh_saver.list(_config(thread_id)))
    assert len(results) == 3
    returned_ids = [t.checkpoint["id"] for t in results]
    # Highest checkpoint_id first.
    assert returned_ids == sorted(ids, reverse=True)


def test_put_writes_survives_process_restart(fresh_saver, restarted_saver):
    """Acceptance (c): put_writes is durable across a process boundary."""
    thread_id = str(uuid.uuid4())
    cp = _make_checkpoint()
    cfg = _config(thread_id)
    fresh_saver.put(cfg, cp, _make_metadata(step=0), {"messages": "1"})

    fresh_saver.put_writes(
        _config(thread_id, cp["id"]),
        [("messages", "interrupt-payload")],
        task_id="task-1",
    )

    tup = restarted_saver.get_tuple(_config(thread_id, cp["id"]))
    assert tup is not None
    assert tup.pending_writes is not None
    assert len(tup.pending_writes) == 1
    task_id, channel, value = tup.pending_writes[0]
    assert task_id == "task-1"
    assert channel == "messages"
    assert value == "interrupt-payload"


def test_refresh_wait_for_makes_read_deterministic(fresh_saver):
    """Acceptance (d): refresh: "wait_for" makes the immediate next read see the write.

    The contract we are proving is: a single-threaded put -> get_tuple
    sequence MUST succeed deterministically without any sleeps / retries
    because put() uses ``refresh="wait_for"``.
    """
    thread_id = str(uuid.uuid4())
    cp = _make_checkpoint()
    fresh_saver.put(_config(thread_id), cp, _make_metadata(), {"messages": "1"})

    # No sleep, no retry: must be visible to the latest-by-id read path.
    tup = fresh_saver.get_tuple(_config(thread_id))
    assert tup is not None
    assert tup.checkpoint["id"] == cp["id"]


def test_put_writes_negative_slot_overwrites(fresh_saver):
    """Negative-slot channels (e.g. __error__) overwrite on duplicate (task_id, slot)."""
    thread_id = str(uuid.uuid4())
    cp = _make_checkpoint()
    fresh_saver.put(_config(thread_id), cp, _make_metadata(), {"messages": "1"})

    cfg = _config(thread_id, cp["id"])
    fresh_saver.put_writes(cfg, [("__error__", "value1")], task_id="task-1")
    fresh_saver.put_writes(cfg, [("__error__", "value2")], task_id="task-1")

    tup = fresh_saver.get_tuple(cfg)
    assert tup is not None
    error_writes = [w for w in tup.pending_writes if w[1] == "__error__"]
    assert len(error_writes) == 1, f"expected one __error__ entry, got {error_writes}"
    assert error_writes[0][2] == "value2"


def test_put_writes_positive_slot_skips_existing(fresh_saver):
    """Positive-slot writes for the same (task_id, slot) skip on duplicate."""
    thread_id = str(uuid.uuid4())
    cp = _make_checkpoint()
    fresh_saver.put(_config(thread_id), cp, _make_metadata(), {"messages": "1"})

    cfg = _config(thread_id, cp["id"])
    # Both calls write idx=0 (single-element list); positive-slot dedup ⇒
    # the second write is silently dropped.
    fresh_saver.put_writes(cfg, [("messages", "value1")], task_id="task-1")
    fresh_saver.put_writes(cfg, [("messages", "value2")], task_id="task-1")

    tup = fresh_saver.get_tuple(cfg)
    assert tup is not None
    msg_writes = [w for w in tup.pending_writes if w[1] == "messages"]
    assert len(msg_writes) == 1, f"expected one messages entry, got {msg_writes}"
    assert msg_writes[0][2] == "value1"


def test_put_overwrite_preserves_pending_writes(fresh_saver):
    """A second put() on the same checkpoint_id must NOT discard pending_writes."""
    thread_id = str(uuid.uuid4())
    cp_id = str(uuid.uuid4())
    cp_a = _make_checkpoint(
        checkpoint_id=cp_id, channel_values={"messages": ["one"]}
    )
    fresh_saver.put(_config(thread_id), cp_a, _make_metadata(step=0), {"messages": "1"})

    # Record a pending_write between the two put()s.
    fresh_saver.put_writes(
        _config(thread_id, cp_id),
        [("__error__", "boom")],
        task_id="task-1",
    )

    # Overwrite with different channel_values but the same checkpoint_id.
    cp_b = _make_checkpoint(
        checkpoint_id=cp_id, channel_values={"messages": ["two"]}
    )
    fresh_saver.put(_config(thread_id), cp_b, _make_metadata(step=1), {"messages": "2"})

    tup = fresh_saver.get_tuple(_config(thread_id, cp_id))
    assert tup is not None
    # The new channel_values must be visible...
    assert tup.checkpoint["channel_values"]["messages"] == ["two"]
    # ...AND the pending_write must have been preserved across the overwrite.
    assert tup.pending_writes is not None
    assert any(
        pw[1] == "__error__" and pw[2] == "boom" for pw in tup.pending_writes
    ), f"pending_writes lost on overwrite: {tup.pending_writes}"


def test_put_writes_upserts_on_missing_parent(fresh_saver, os_client):
    """put_writes must upsert when the parent checkpoint doc does not yet exist.

    Reproduces the M2 Phase 3(b) defect: langgraph's interrupt/resume
    flow can call ``put_writes`` for a new ``checkpoint_id`` before the
    corresponding ``put`` has landed the parent doc. Previously the
    bare ``client.update`` raised ``NotFoundError(404,
    'document_missing_exception')`` which surfaced as HTTP 500 from
    ``/mapi/ai/v1/confirm``. With scripted_upsert the doc is created on
    first write.
    """
    thread_id = str(uuid.uuid4())
    cp_id = str(uuid.uuid4())

    # Crucial: NO ``put`` first. The parent doc does not exist.
    fresh_saver.put_writes(
        _config(thread_id, cp_id),
        [("messages", "hello")],
        task_id="task-1",
    )

    # The doc must now exist at the canonical id.
    doc_id = f"{thread_id}::{cp_id}"
    hit = os_client.get(index=f"{fresh_saver.index_prefix}-000001", id=doc_id)
    src = hit["_source"]
    assert src["thread_id"] == thread_id
    assert src["checkpoint_ns"] == ""
    assert src["checkpoint_id"] == cp_id
    assert isinstance(src.get("pending_writes"), list)
    assert len(src["pending_writes"]) == 1
    entry = src["pending_writes"][0]
    assert entry["task_id"] == "task-1"
    assert entry["channel"] == "messages"

    # A subsequent put() for the same checkpoint_id must lift the
    # upsert skeleton to a fully populated checkpoint doc WHILE
    # preserving the pending_write we just appended.
    cp = _make_checkpoint(checkpoint_id=cp_id, channel_values={"messages": []})
    fresh_saver.put(_config(thread_id), cp, _make_metadata(step=0), {"messages": "1"})

    tup = fresh_saver.get_tuple(_config(thread_id, cp_id))
    assert tup is not None
    assert tup.pending_writes is not None
    assert len(tup.pending_writes) == 1
    task_id, channel, value = tup.pending_writes[0]
    assert task_id == "task-1"
    assert channel == "messages"
    assert value == "hello"


def test_concurrency_conflict_raises_CheckpointConflictError(fresh_saver, os_client):
    """Two savers racing on the same checkpoint_id -> second raises CheckpointConflictError.

    Engineered race (deterministic, serial-execution):

      1. Saver A writes checkpoint X -> doc exists at seq_no=N.
      2. Saver B is constructed against the same index_prefix.
      3. We freeze B's view of the doc by monkeypatching its ``_get_doc``
         to return the *current* (seq_no=N, term=T) snapshot.
      4. Saver A overwrites X -> doc is now at seq_no=N+1.
      5. Saver B.put(X) calls its (patched) ``_get_doc``, gets the stale
         (N, T) snapshot, emits ``index(if_seq_no=N, if_primary_term=T)``
         and loses the optimistic-concurrency race -> 409 ->
         CheckpointConflictError.

    This exercises the public ``put`` surface and the ``_is_version_conflict``
    detector simultaneously.
    """
    thread_id = str(uuid.uuid4())
    cp_id = str(uuid.uuid4())

    # (1) Saver A writes the doc.
    cp_a = _make_checkpoint(checkpoint_id=cp_id, channel_values={"messages": ["a"]})
    fresh_saver.put(_config(thread_id), cp_a, _make_metadata(step=0), {"messages": "1"})

    # (2) Saver B against the same backing index.
    saver_b = OpenSearchSaver(
        client=os_client, index_prefix=fresh_saver.index_prefix
    )

    # (3) Freeze B's snapshot of the doc at the *current* seq_no/term.
    stale_snapshot = saver_b._get_doc(
        f"{thread_id}::{cp_id}"
    )  # (source, seq_no, primary_term)
    assert stale_snapshot is not None
    saver_b._get_doc = lambda _doc_id, _snap=stale_snapshot: _snap  # type: ignore[assignment]

    # (4) A bumps the doc, invalidating B's snapshot.
    fresh_saver.put(
        _config(thread_id),
        _make_checkpoint(checkpoint_id=cp_id, channel_values={"messages": ["b"]}),
        _make_metadata(step=1),
        {"messages": "2"},
    )

    # (5) B's put() now races with its stale if_seq_no and must raise.
    cp_b = _make_checkpoint(checkpoint_id=cp_id, channel_values={"messages": ["c"]})
    with pytest.raises(CheckpointConflictError):
        saver_b.put(
            _config(thread_id), cp_b, _make_metadata(step=1), {"messages": "2"}
        )

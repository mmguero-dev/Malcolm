"""Idempotent bootstrap for the Malcolm AI LangGraph checkpoint index.

Invoked at API-container start when AI_CHECKPOINT_BOOTSTRAP_ON_START=true.

Actions (all idempotent), for each of three independent indices -- the
checkpoint store, the OTel trace-span index, and the runtime telemetry fact
table:
  1. PUT /_index_template/{prefix}  (OpenSearch upserts)
  2. If {prefix}-000001 does not exist, create it.

The telemetry index additionally gets a rollover write alias
({prefix} -> {prefix}-000001) plus the ISM rollover->delete retention policy
that rolls and expires it (M3-I2-02); the retention window is env-tunable
(AI_TELEMETRY_RETENTION_DAYS, default 90d).

All three share ONE OpenSearch client, endpoint and credential path (OQ-006:
same cluster, resolved 2026-07-13).

Exit code 0 on success or on any expected "already exists" race; non-zero on
hard failure (auth, network, malformed template).

Refs: prop-langgraph-0513 P2.2; iteration plan M1-I2-02; prop-grounding-0709
P5.1 (M3-I1-02).
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from pathlib import Path

from opensearchpy import OpenSearch
from opensearchpy.exceptions import ConflictError, RequestError, TransportError

LOG = logging.getLogger("ai.checkpoint.bootstrap")

TEMPLATE_JSON_PATH = Path(__file__).parent / "index_template.json"
TRACES_TEMPLATE_JSON_PATH = Path(__file__).parent / "traces_index_template.json"
TELEMETRY_TEMPLATE_JSON_PATH = (
    Path(__file__).parent / "malcolm_ai_telemetry_index_template.json"
)
TELEMETRY_ISM_POLICY_JSON_PATH = (
    Path(__file__).parent / "malcolm_ai_telemetry_ism_policy.json"
)

#: Index setting the ISM ``rollover`` action reads to know which write alias to
#: roll. Set on the telemetry index template so every index in the series --
#: ``-000001`` and every rolled ``-00000N`` -- carries it; without it the
#: rollover action fails with "Missing rollover_alias index setting".
TELEMETRY_ROLLOVER_ALIAS_SETTING = (
    "index.plugins.index_state_management.rollover_alias"
)


def _telemetry_ism_policy_id(prefix: str) -> str:
    """Policy id for a given telemetry prefix (mirrors the template naming).

    Derived from the prefix, not baked into the JSON, so a smoke/test prefix
    registers its own policy rather than clobbering production's -- exactly how
    :func:`_put_telemetry_template` rewrites ``index_patterns`` from the prefix.
    """
    return f"{prefix}_ism"


def _telemetry_retention_days() -> int:
    """Resolve the env-tunable retention window (days).

    OQ-006 (resolved 2026-07-13, rcooley): the retention window is customer-
    tunable per deployment -- disk budgets and data-handling policies differ --
    so it lives in an env var, not the policy JSON. Default 90d sits at the top
    of the ~30-90d band and aligns with Arkime's ``INDEX_MANAGEMENT_RETENTION_TIME``
    (``config/arkime.env.example:28``). Sibling of ``AI_TELEMETRY_INDEX_PREFIX``.

    Numeric-env precedent: ``int(os.environ.get("AI_EXECUTE_RATE_LIMIT", "30"))``
    (``api/project/ai/routes.py:44``). A non-numeric override raises here and
    fails the bootstrap loudly, rather than silently retaining forever.
    """
    return int(os.environ.get("AI_TELEMETRY_RETENTION_DAYS", "90"))


def _parse_curlrc(path: str) -> dict:
    """Inline parser for the small subset of curlrc we need.

    Mirrors malcolm_utils.ParseCurlFile semantics for ``user: "u:p"`` and bare
    ``insecure`` lines. Used when malcolm_utils is not on PYTHONPATH (e.g. in
    test envs or standalone invocation).
    """
    result = {"user": None, "password": None, "insecure": False}
    if not path or not os.path.isfile(path):
        return result
    item_re = re.compile(r"^([^\s:=]+)((\s*[:=]?\s*)(.*))?$")
    with open(path, "r") as f:
        lines = [x.strip().lstrip("-") for x in f.readlines() if not x.startswith("#")]
    for line in lines:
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


def _get_creds(creds_file: str) -> dict:
    """Prefer malcolm_utils.ParseCurlFile if importable, else inline parser."""
    try:
        sys.path.insert(0, "/usr/local/bin")  # container path for malcolm_utils
        import malcolm_utils  # type: ignore

        raw = malcolm_utils.ParseCurlFile(creds_file)
        return {
            "user": raw.get("user") or None,
            "password": raw.get("password") or None,
            "insecure": bool(raw.get("insecure") == "" and "insecure" in raw)
            or bool(raw.get("insecure")),
        }
    except Exception:
        return _parse_curlrc(creds_file)


def _build_client() -> tuple[OpenSearch, str]:
    url = os.environ.get("OPENSEARCH_URL", "https://opensearch:9200")
    creds_file = os.environ.get(
        "OPENSEARCH_CREDS_CONFIG_FILE",
        "/var/local/curlrc/.opensearch.primary.curlrc",
    )
    ssl_verify_env = os.environ.get("OPENSEARCH_SSL_CERTIFICATE_VERIFICATION", "false")
    ssl_verify = ssl_verify_env.lower() == "true"

    creds = _get_creds(creds_file)
    kwargs: dict = {"hosts": [url]}
    if url.startswith("https://"):
        kwargs["verify_certs"] = ssl_verify and not creds.get("insecure")
        kwargs["ssl_assert_hostname"] = False
        kwargs["ssl_show_warn"] = False
    if creds.get("user"):
        kwargs["http_auth"] = (creds["user"], creds["password"])

    LOG.info(
        "Bootstrap client: url=%s verify_certs=%s user=%s",
        url,
        kwargs.get("verify_certs"),
        creds.get("user"),
    )
    return OpenSearch(**kwargs), url


def _put_template(client: OpenSearch, prefix: str) -> None:
    body = json.loads(TEMPLATE_JSON_PATH.read_text())
    # Rewrite index_patterns to match the configured prefix so the same module
    # can bootstrap smoke/test prefixes without editing the JSON.
    body["index_patterns"] = [f"{prefix}-*"]
    resp = client.indices.put_index_template(name=prefix, body=body)
    LOG.info("PUT _index_template/%s -> %s", prefix, resp)


def _put_traces_template(client: OpenSearch, prefix: str) -> None:
    """Register the malcolm_ai_traces-* index template (M2 Phase 3(c) fix).

    Mirrors :func:`_put_template` but for the OTel trace-span index. The
    primary OpenSearch ``_bulk`` exporter (``OpenSearchBulkSpanExporter``,
    M1-I2-05) writes Data-Prepper-shaped documents to
    ``{prefix}-000001``; without this template the concrete index falls
    back to OpenSearch's dynamic mapping inference, which differs subtly
    between fresh and rolled indices. Idempotent — OpenSearch upserts on
    PUT.
    """
    body = json.loads(TRACES_TEMPLATE_JSON_PATH.read_text())
    body["index_patterns"] = [f"{prefix}-*"]
    resp = client.indices.put_index_template(name=prefix, body=body)
    LOG.info("PUT _index_template/%s (traces) -> %s", prefix, resp)


def _ensure_traces_index(client: OpenSearch, prefix: str) -> None:
    """Create ``{prefix}-000001`` for the traces index if it doesn't exist.

    The OTel exporter writes to this concrete index name; rollover/ISM
    is deferred to a later iteration (parity with the checkpoint
    bootstrap). Idempotent: treats ``resource_already_exists_exception``
    as a no-op so concurrent bootstraps don't fail.
    """
    index = f"{prefix}-000001"
    if client.indices.exists(index=index):
        LOG.info("Traces index %s already exists; no-op", index)
        return
    try:
        resp = client.indices.create(index=index)
        LOG.info("Created traces index %s -> %s", index, resp)
    except RequestError as e:
        info = getattr(e, "info", {}) or {}
        err = (info.get("error") or {}) if isinstance(info, dict) else {}
        err_type = err.get("type") if isinstance(err, dict) else None
        if e.status_code == 400 and err_type == "resource_already_exists_exception":
            LOG.info("Traces index %s created concurrently; no-op", index)
            return
        raise


def _put_telemetry_template(client: OpenSearch, prefix: str) -> None:
    """Register the malcolm_ai_telemetry-* index template (M3-I1-02).

    Mirrors :func:`_put_traces_template` but for the runtime telemetry fact
    table registered by M3-I1-01. That mapping is ``dynamic:strict``, so the
    template is what makes an unmapped column a loud failure rather than an
    inferred one -- registering it BEFORE the concrete index exists is the
    whole point. Idempotent: OpenSearch upserts on PUT.
    """
    body = json.loads(TELEMETRY_TEMPLATE_JSON_PATH.read_text())
    body["index_patterns"] = [f"{prefix}-*"]
    # Inject the ISM rollover_alias setting (M3-I2-02). The rollover ACTION in
    # the ISM policy rolls the alias named by this setting; putting it on the
    # TEMPLATE (rather than only on -000001 at create time) is what makes every
    # rolled index -00000N carry it, so the *second* and later rollovers don't
    # stall on "Missing rollover_alias index setting". The alias name equals the
    # bare prefix -- the same write alias _ensure_telemetry_index creates.
    tmpl = body.setdefault("template", {})
    settings = tmpl.setdefault("settings", {})
    settings[TELEMETRY_ROLLOVER_ALIAS_SETTING] = prefix
    resp = client.indices.put_index_template(name=prefix, body=body)
    LOG.info("PUT _index_template/%s (telemetry) -> %s", prefix, resp)


def _ensure_telemetry_index(client: OpenSearch, prefix: str) -> None:
    """Create ``{prefix}-000001`` behind the ``{prefix}`` write alias (M3-I1-02).

    Unlike the checkpoint/traces siblings above, the concrete index is created
    with a **rollover write alias** (``{prefix}`` -> ``{prefix}-000001``,
    ``is_write_index: true``) so producers address the stable alias and never
    the numbered index. This mirrors the idiom already proven three times in
    the eval shippers -- ``tests/eval/matrix_runner.py:472``,
    ``tests/eval/corpus_fitness_tier_emit.py:305`` and
    ``tests/benchmark_to_opensearch.py:254`` -- all of which are
    ``INDEX = f"{PREFIX}-000001"`` / ``ALIAS = PREFIX`` with already-exists
    tolerance. Those express it over raw ``requests``; here it is the same
    semantics through the checkpoint bootstrap's existing OpenSearch client
    (OQ-006: same cluster, one client, no second credential path).

    The alias is created here; the **ISM rollover policy that rolls it** is
    M3-I2-02's and is deliberately NOT written here. This only creates the
    target the policy will later attach to.

    Idempotent: treats ``resource_already_exists_exception`` as a no-op so
    concurrent bootstraps don't fail.

    Known gap (bounded, mirrors the shippers): if the concrete index already
    exists WITHOUT the alias -- i.e. something other than this function created
    it -- the exists-check returns early and the alias is not retro-fitted. The
    three shippers have the same property (a blind PUT tolerating
    ``already_exists`` likewise never adds a missing alias). For a net-new
    index whose only creator is this function, the case is unreachable; if a
    foreign creator ever appears, alias repair belongs here.
    """
    index = f"{prefix}-000001"
    if client.indices.exists(index=index):
        LOG.info("Telemetry index %s already exists; no-op", index)
        return
    try:
        resp = client.indices.create(
            index=index,
            body={"aliases": {prefix: {"is_write_index": True}}},
        )
        LOG.info("Created telemetry index %s (write alias %s) -> %s", index, prefix, resp)
    except RequestError as e:
        info = getattr(e, "info", {}) or {}
        err = (info.get("error") or {}) if isinstance(info, dict) else {}
        err_type = err.get("type") if isinstance(err, dict) else None
        if e.status_code == 400 and err_type == "resource_already_exists_exception":
            LOG.info("Telemetry index %s created concurrently; no-op", index)
            return
        raise


def _render_telemetry_ism_policy(prefix: str, retention_days: int) -> dict:
    """Load the ISM policy JSON and render the two per-deployment values.

    The on-disk JSON is a valid, standalone-readable default (90d, the
    production prefix). This function rewrites exactly two things from the
    environment, mirroring how :func:`_put_telemetry_template` rewrites
    ``index_patterns`` from the prefix:

    * the ``delete`` transition's ``min_index_age`` -> ``{retention_days}d``
      (the env-tunable retention window, OQ-006);
    * every ``ism_template.index_patterns`` entry -> ``{prefix}-*`` so a
      smoke/test prefix attaches its policy to its OWN indices, never
      production's.

    Returns the request body for ``put_policy`` (``{"policy": {...}}``).
    """
    body = json.loads(TELEMETRY_ISM_POLICY_JSON_PATH.read_text())
    policy = body["policy"]

    age = f"{retention_days}d"
    delete_transitions = 0
    for state in policy.get("states", []):
        for transition in state.get("transitions", []):
            if transition.get("state_name") == "delete":
                transition.setdefault("conditions", {})["min_index_age"] = age
                delete_transitions += 1
    if delete_transitions == 0:
        # The JSON is owned here; a missing delete transition means a silent
        # "retain forever" policy shipped. Fail loud rather than apply it.
        raise ValueError(
            "ISM policy JSON has no transition to the 'delete' state; "
            "retention window would never be applied"
        )

    for tmpl in policy.get("ism_template", []):
        tmpl["index_patterns"] = [f"{prefix}-*"]

    return body


def _put_telemetry_ism_policy(client: OpenSearch, prefix: str) -> None:
    """Register the rollover->delete ISM policy and attach it (M3-I2-02).

    NET-NEW: no ISM policy exists for any AI index today (repo-wide grep for
    ``_plugins/_ism``/``ism_template``/``policy_id`` finds only unrelated Zeek
    field names). The Arkime ISM path (``arkime/scripts/initarkime.sh:66-73``)
    governs SESSION data on its own ``INDEX_MANAGEMENT_*`` budget and is
    deliberately NOT reused -- coupling AI-telemetry retention to session-data
    retention would be wrong (different budgets, OQ-006).

    Two attach mechanisms, on purpose (order-independent + idempotent):

    * ``ism_template`` in the policy body auto-applies the policy to indices
      created *after* the policy exists -- i.e. the rolled ``-00000N`` indices.
    * ``add_policy`` on the already-created ``-000001`` (which predates the
      policy in ``main()``'s order, so ``ism_template`` would not retro-apply to
      it) attaches it explicitly.

    Idempotent: a re-PUT of an existing policy returns 409
    ``version_conflict_engine_exception`` (ISM requires seq_no/primary_term for
    updates); treated as a no-op, matching the already-exists tolerance of the
    index helpers. ``add_policy`` is idempotent by API contract ("does not
    change the policy if the index already has one").
    """
    policy_id = _telemetry_ism_policy_id(prefix)
    retention_days = _telemetry_retention_days()
    body = _render_telemetry_ism_policy(prefix, retention_days)

    ism = client.plugins.index_management
    try:
        resp = ism.put_policy(policy=policy_id, body=body)
        LOG.info(
            "PUT _plugins/_ism/policies/%s (retention=%dd) -> %s",
            policy_id,
            retention_days,
            resp,
        )
    except (ConflictError, RequestError) as e:
        info = getattr(e, "info", {}) or {}
        err = (info.get("error") or {}) if isinstance(info, dict) else {}
        err_type = err.get("type") if isinstance(err, dict) else None
        if e.status_code == 409 or err_type in (
            "version_conflict_engine_exception",
            "resource_already_exists_exception",
        ):
            LOG.info("ISM policy %s already exists; no-op", policy_id)
        else:
            raise

    index = f"{prefix}-000001"
    resp = ism.add_policy(index=index, body={"policy_id": policy_id})
    LOG.info("POST _plugins/_ism/add/%s (policy_id=%s) -> %s", index, policy_id, resp)


def _ensure_index(client: OpenSearch, prefix: str) -> None:
    index = f"{prefix}-000001"
    if client.indices.exists(index=index):
        LOG.info("Index %s already exists; no-op", index)
        return
    try:
        resp = client.indices.create(index=index)
        LOG.info("Created index %s -> %s", index, resp)
    except RequestError as e:
        # Race against a concurrent bootstrap. Treat resource_already_exists as no-op.
        info = getattr(e, "info", {}) or {}
        err = (info.get("error") or {}) if isinstance(info, dict) else {}
        err_type = err.get("type") if isinstance(err, dict) else None
        if e.status_code == 400 and err_type == "resource_already_exists_exception":
            LOG.info("Index %s created concurrently; no-op", index)
            return
        raise


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    prefix = os.environ.get("AI_CHECKPOINT_INDEX_PREFIX", "malcolm_ai_checkpoints")
    traces_prefix = os.environ.get("AI_TRACES_INDEX_PREFIX", "malcolm_ai_traces")
    telemetry_prefix = os.environ.get(
        "AI_TELEMETRY_INDEX_PREFIX", "malcolm_ai_telemetry"
    )
    LOG.info(
        "Starting bootstrap (checkpoint prefix=%s, traces prefix=%s, telemetry prefix=%s)",
        prefix,
        traces_prefix,
        telemetry_prefix,
    )
    try:
        client, url = _build_client()
        _put_template(client, prefix)
        _ensure_index(client, prefix)
        _put_traces_template(client, traces_prefix)
        _ensure_traces_index(client, traces_prefix)
        _put_telemetry_template(client, telemetry_prefix)
        _ensure_telemetry_index(client, telemetry_prefix)
        _put_telemetry_ism_policy(client, telemetry_prefix)
    except TransportError as e:
        LOG.error("OpenSearch transport error: %s", e)
        return 2
    except Exception as e:  # noqa: BLE001
        LOG.exception("Bootstrap failed: %s", e)
        return 1
    LOG.info(
        "Bootstrap complete (checkpoint=%s, traces=%s, telemetry=%s)",
        prefix,
        traces_prefix,
        telemetry_prefix,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""OpenTelemetry tracing bootstrap + custom OpenSearch ``_bulk`` exporter.

Implements P2.4 of the prop-langgraph-0513 proposal (proposal lines L288-L291)
and the OQ-003 resolution (2026-05-21, Option B): the Malcolm compose stack
ships **no** OTLP receiver (no Data Prepper, no OTel Collector, and the
bundled OpenSearch image does not enable an OTLP-receiver plugin), so the
only viable transport for trace spans is OpenSearch's ``_bulk`` API. This
module wires:

* :func:`init_tracer`: idempotent ``TracerProvider`` bootstrap. Reads the
  same ``OPENSEARCH_URL`` / ``OPENSEARCH_CREDS_CONFIG_FILE`` /
  ``OPENSEARCH_SSL_CERTIFICATE_VERIFICATION`` env vars as the checkpoint
  bootstrap (mirrored from ``agent/checkpoint/bootstrap.py``), builds an
  ``opensearchpy.OpenSearch`` client with the same self-signed-cert
  tolerances, wraps an :class:`OpenSearchBulkSpanExporter` in
  :class:`~opentelemetry.sdk.trace.export.BatchSpanProcessor`, and registers
  it as the global ``TracerProvider``. When the env var
  ``MALCOLM_AI_TRACING_DISABLED=true`` is set, returns a
  :class:`~opentelemetry.trace.NoOpTracerProvider` and registers nothing.
* :class:`OpenSearchBulkSpanExporter`: a
  :class:`~opentelemetry.sdk.trace.export.SpanExporter` subclass that
  translates a batch of :class:`~opentelemetry.sdk.trace.ReadableSpan`
  instances into newline-delimited ``_bulk`` action+source JSON pairs,
  writes them to ``malcolm_ai_traces-*``, and surfaces per-batch success
  through :class:`~opentelemetry.sdk.trace.export.SpanExportResult`. Span
  document field names follow the OpenSearch Observability / Data Prepper
  ``otel-trace`` schema (``traceId``, ``spanId``, ``parentSpanId``,
  ``name``, ``kind``, ``startTime``, ``endTime``, ``durationInNanos``,
  ``serviceName``, ``traceGroup``, ``status.*``, ``attributes.*``, ...) so
  future Data Prepper / OTel Collector adoption requires no re-indexing.
* :class:`LangGraphSpanCallbackHandler`: a
  :class:`~langchain_core.callbacks.BaseCallbackHandler` that emits one
  OTel span per LangGraph node entry/exit. Maintains a per-``run_id`` map
  of active spans; tags each with ``node_name``, ``thread_id`` (from
  ``metadata.thread_id``), and ``state_size`` (a coarse byte proxy via the
  input/output payload's JSON encoding). Compatible with the 7-stub-node
  graph from M1-I2-04 and with any future swap-in real-node body since the
  callback hooks fire around every ``RunnableLambda.invoke``.
* :func:`make_tracing_callback`: convenience constructor that bootstraps
  ``init_tracer()`` and returns a ready-to-use callback handler.

Resolved-for-you decisions (from M1-I2-05 brief):

1. Single-file module at ``api/project/ai/agent/tracing.py``.
2. No traces ``index_template.json`` (dynamic mapping is fine for M1; an
   explicit template is the optional M1-I2-08 follow-up).
3. Data-Prepper trace-document field names everywhere -- the future OTLP
   path drops in without re-indexing.
4. Secondary Langfuse exporter wiring landed in M1-I2-06 -- see
   :func:`_maybe_register_langfuse_exporter`. It registers an OTLP/HTTP
   ``OTLPSpanExporter`` as a *second* ``BatchSpanProcessor`` on the same
   provider when ``LANGFUSE_HOST`` + ``LANGFUSE_PUBLIC_KEY`` +
   ``LANGFUSE_SECRET_KEY`` are all set. Any unset env var is a quiet
   no-op; the OpenSearch exporter is never replaced. Closes proposal
   OQ-6.

Refs: prop-langgraph-0513 P2.4, OQ-003 (resolved 2026-05-21),
proposal OQ-6 (resolved by M1-I2-06).
"""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from typing import Any, Sequence
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from opensearchpy import OpenSearch
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter as _OTLPHTTPSpanExporter,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.trace import (
    NoOpTracerProvider,
    Span,
    SpanKind,
    Status,
    StatusCode,
)

LOG = logging.getLogger("ai.agent.tracing")

# Module-level state -- guarded by ``_INIT_LOCK`` for idempotency.
_INIT_LOCK = threading.Lock()
_PROVIDER: TracerProvider | NoOpTracerProvider | None = None
_DEFAULT_SERVICE_NAME = "malcolm-ai"
_DEFAULT_SERVICE_NAMESPACE = "langgraph-poc"
_DEFAULT_INDEX_PREFIX = "malcolm_ai_traces"

# Map OTel SpanKind enum values to Data-Prepper-style string keys.
_KIND_TO_STR = {
    SpanKind.INTERNAL: "SPAN_KIND_INTERNAL",
    SpanKind.SERVER: "SPAN_KIND_SERVER",
    SpanKind.CLIENT: "SPAN_KIND_CLIENT",
    SpanKind.PRODUCER: "SPAN_KIND_PRODUCER",
    SpanKind.CONSUMER: "SPAN_KIND_CONSUMER",
}

# Map OTel StatusCode to Data-Prepper integer codes.
_STATUS_TO_INT = {
    StatusCode.UNSET: 0,
    StatusCode.OK: 1,
    StatusCode.ERROR: 2,
}


# --- env / client bootstrap (mirrors agent/checkpoint/bootstrap.py) -------


def _parse_curlrc(path: str) -> dict:
    """Inline parser for the curlrc subset (``user: "u:p"`` + ``insecure``).

    Mirrors :func:`project.ai.agent.checkpoint.bootstrap._parse_curlrc` so
    tracing has the same fall-back semantics as checkpoint bootstrap when
    malcolm_utils is not importable (e.g. unit-test envs).
    """
    import re

    result: dict[str, Any] = {"user": None, "password": None, "insecure": False}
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
    """Prefer ``malcolm_utils.ParseCurlFile`` if importable, else inline parser."""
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


def _build_opensearch_client() -> OpenSearch:
    """Build an OpenSearch client from the standard Malcolm env vars.

    Mirrors :func:`project.ai.agent.checkpoint.bootstrap._build_client` so
    tracing reuses the same self-signed-cert tolerances. Returns just the
    client (the tracing exporter does not need the URL string).
    """
    url = os.environ.get("OPENSEARCH_URL", "https://opensearch:9200")
    creds_file = os.environ.get(
        "OPENSEARCH_CREDS_CONFIG_FILE",
        "/var/local/curlrc/.opensearch.primary.curlrc",
    )
    ssl_verify_env = os.environ.get("OPENSEARCH_SSL_CERTIFICATE_VERIFICATION", "false")
    ssl_verify = ssl_verify_env.lower() == "true"

    creds = _get_creds(creds_file)
    kwargs: dict[str, Any] = {"hosts": [url]}
    if url.startswith("https://"):
        kwargs["verify_certs"] = ssl_verify and not creds.get("insecure")
        kwargs["ssl_assert_hostname"] = False
        kwargs["ssl_show_warn"] = False
    if creds.get("user"):
        kwargs["http_auth"] = (creds["user"], creds["password"])

    LOG.info(
        "Tracing exporter client: url=%s verify_certs=%s user=%s",
        url,
        kwargs.get("verify_certs"),
        creds.get("user"),
    )
    return OpenSearch(**kwargs)


# --- span document translation (Data Prepper schema) ----------------------


def _hex_trace_id(trace_id_int: int) -> str:
    return format(trace_id_int, "032x")


def _hex_span_id(span_id_int: int) -> str:
    return format(span_id_int, "016x")


def _nanos_to_iso8601(nanos: int) -> str:
    """Convert OTel nanosecond timestamp to ISO8601 UTC string.

    Data Prepper accepts either ISO8601 strings or epoch nanos; ISO8601 is
    more friendly to OpenSearch's default ``date`` mapping (the dynamic
    template auto-detects the ISO format), which is what we want for M1
    when there is no explicit traces index template.
    """
    seconds = nanos / 1_000_000_000
    dt = datetime.fromtimestamp(seconds, tz=timezone.utc)
    # Format with microseconds + 'Z' suffix; OpenSearch's strict_date_optional_time
    # accepts this. Note: OTel nanos truncate to microseconds here -- acceptable
    # for M1 dashboards.
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"


def _json_safe(value: Any) -> Any:
    """Coerce an attribute value to JSON-serialisable form.

    OTel attribute values are restricted (str, bool, int, float, sequences of
    those), but resource attributes can be richer; this helper keeps the
    exporter robust to anything LangGraph or the user puts in.
    """
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    return repr(value)


def _attrs_to_dict(attributes: Any) -> dict[str, Any]:
    """Flatten an OTel BoundedAttributes / mapping into a plain dict.

    Data Prepper stores attributes as a flat nested object under
    ``attributes.{key}``; OpenSearch's dynamic mapping then types each leaf
    individually. We mirror that shape: top-level ``attributes: {...}``.
    """
    if not attributes:
        return {}
    return {str(k): _json_safe(v) for k, v in attributes.items()}


def _span_to_doc(span: ReadableSpan, service_name: str) -> dict[str, Any]:
    """Translate one :class:`ReadableSpan` to a Data-Prepper-shaped document.

    Field names follow the OpenSearch Observability ``otel-trace`` schema
    (Data Prepper sink default). For M1, ``traceGroupFields`` mirrors the
    span itself; once a real trace-aggregation processor lands those fields
    will reflect the root span instead.
    """
    ctx = span.get_span_context()
    trace_id = _hex_trace_id(ctx.trace_id)
    span_id = _hex_span_id(ctx.span_id)
    parent_span_id = (
        _hex_span_id(span.parent.span_id) if span.parent is not None else None
    )

    start_nanos = int(span.start_time or 0)
    end_nanos = int(span.end_time or start_nanos)
    duration = max(end_nanos - start_nanos, 0)

    status_code_int = _STATUS_TO_INT.get(span.status.status_code, 0)
    status_message = span.status.description or ""

    events = [
        {
            "time": _nanos_to_iso8601(int(ev.timestamp)),
            "name": ev.name,
            "attributes": _attrs_to_dict(ev.attributes),
        }
        for ev in (span.events or [])
    ]
    links = [
        {
            "traceId": _hex_trace_id(link.context.trace_id),
            "spanId": _hex_span_id(link.context.span_id),
            "attributes": _attrs_to_dict(link.attributes),
        }
        for link in (span.links or [])
    ]

    resource_attrs = _attrs_to_dict(getattr(span.resource, "attributes", {}))
    scope = span.instrumentation_scope
    scope_name = getattr(scope, "name", "") if scope is not None else ""
    scope_version = getattr(scope, "version", "") if scope is not None else ""

    doc: dict[str, Any] = {
        "traceId": trace_id,
        "spanId": span_id,
        "parentSpanId": parent_span_id,
        "traceState": ctx.trace_state.to_header() if ctx.trace_state else "",
        "name": span.name,
        "kind": _KIND_TO_STR.get(span.kind, "SPAN_KIND_INTERNAL"),
        "startTime": _nanos_to_iso8601(start_nanos),
        "endTime": _nanos_to_iso8601(end_nanos),
        "durationInNanos": duration,
        "serviceName": service_name,
        # traceGroup is conventionally the root-span name; without a trace
        # aggregator (Data Prepper) the exporter cannot know which span is the
        # root, so for M1 each span's traceGroup mirrors its own name. The
        # OpenSearch Trace Analytics UI uses traceGroup for grouping; this is
        # acceptable for M1 (one trace per graph invoke, ~one group per node).
        "traceGroup": span.name,
        "traceGroupFields": {
            "endTime": _nanos_to_iso8601(end_nanos),
            "statusCode": status_code_int,
            "durationInNanos": duration,
        },
        "events": events,
        "links": links,
        "droppedAttributesCount": getattr(span, "dropped_attributes", 0),
        "droppedEventsCount": getattr(span, "dropped_events", 0),
        "droppedLinksCount": getattr(span, "dropped_links", 0),
        "status": {
            "code": status_code_int,
            "message": status_message,
        },
        "attributes": _attrs_to_dict(span.attributes),
        "instrumentationScope": {
            "name": scope_name,
            "version": scope_version or "",
        },
        "resource": {"attributes": resource_attrs},
    }
    return doc


# --- exporter --------------------------------------------------------------


class OpenSearchBulkSpanExporter(SpanExporter):
    """Translate OTel spans to OpenSearch ``_bulk`` request bodies.

    The :class:`~opentelemetry.sdk.trace.export.BatchSpanProcessor` upstream
    handles batching, retries, and shutdown drain; this exporter is purely
    a translator + transport.

    Parameters
    ----------
    client:
        A pre-built ``opensearchpy.OpenSearch`` client. The exporter does
        not own its lifecycle (it does not close the client on shutdown);
        the caller passes one in so the tracing client can be reused or
        substituted with a fake in tests.
    index_prefix:
        Index pattern prefix. Spans are written to ``{prefix}-000001`` for
        M1 (single-index, no ISM rollover yet). Defaults to
        ``malcolm_ai_traces``.
    service_name:
        Stamped into each span document's ``serviceName`` field. Defaults
        to ``malcolm-ai``.
    """

    def __init__(
        self,
        client: OpenSearch,
        *,
        index_prefix: str = _DEFAULT_INDEX_PREFIX,
        service_name: str = _DEFAULT_SERVICE_NAME,
    ) -> None:
        self._client = client
        self._index_prefix = index_prefix
        self._index_name = f"{index_prefix}-000001"
        self._service_name = service_name
        self._shutdown = False

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        """Write ``spans`` to OpenSearch via the ``_bulk`` API.

        Returns ``SpanExportResult.SUCCESS`` if every document was indexed,
        ``SpanExportResult.FAILURE`` on bulk-level errors or network
        exceptions. The :class:`BatchSpanProcessor` upstream uses the
        return value to retry on FAILURE.
        """
        if self._shutdown or not spans:
            return SpanExportResult.SUCCESS

        # Build newline-delimited bulk body: alternating action+source lines.
        lines: list[str] = []
        action = json.dumps({"index": {"_index": self._index_name}})
        for span in spans:
            try:
                doc = _span_to_doc(span, self._service_name)
            except Exception:  # noqa: BLE001
                # Don't lose the whole batch over one bad span; log + skip.
                LOG.exception("Failed to translate span %r; skipping", span.name)
                continue
            lines.append(action)
            lines.append(json.dumps(doc, default=str))
        if not lines:
            return SpanExportResult.SUCCESS
        body = "\n".join(lines) + "\n"

        try:
            resp = self._client.bulk(body=body)
        except Exception:  # noqa: BLE001
            # Network / auth / transport: let the BatchSpanProcessor retry.
            LOG.exception(
                "OpenSearch _bulk write failed for %d spans; signalling FAILURE",
                len(spans),
            )
            return SpanExportResult.FAILURE

        if resp.get("errors"):
            # Surface per-item failures so spans aren't silently lost.
            failed = 0
            for item in resp.get("items", []):
                op = next(iter(item.values()), {})
                if op.get("error"):
                    failed += 1
                    LOG.warning(
                        "Bulk span write item error: %s",
                        op.get("error"),
                    )
            LOG.error(
                "OpenSearch _bulk reported errors for %d/%d span docs",
                failed,
                len(spans),
            )
            return SpanExportResult.FAILURE

        LOG.debug("Exported %d spans to %s", len(spans), self._index_name)
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        """Mark the exporter as shut down; no further exports are attempted."""
        self._shutdown = True

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """No-op (the BatchSpanProcessor owns the buffer/flush semantics)."""
        return True


# --- Langfuse secondary exporter (OTLP HTTP) ------------------------------


def _maybe_register_langfuse_exporter(provider: TracerProvider) -> bool:
    """Register a Langfuse OTLP/HTTP span exporter on ``provider`` if env-gated.

    The Langfuse path is a **quiet, opt-in, all-or-nothing** secondary
    exporter that mirrors per-node OTel spans to Langfuse alongside the
    primary OpenSearch ``_bulk`` exporter (which is always registered). It
    is enabled when **all three** of these environment variables are set
    to non-empty (post-strip) values:

    * ``LANGFUSE_HOST`` -- e.g. ``https://cloud.langfuse.com`` or a
      self-hosted URL. Trailing slashes are stripped defensively before
      building the OTLP endpoint URL ``{host}/api/public/otel/v1/traces``.
    * ``LANGFUSE_PUBLIC_KEY`` -- the ``pk-lf-...`` project public key.
    * ``LANGFUSE_SECRET_KEY`` -- the ``sk-lf-...`` project secret key.

    If any one is unset / empty / whitespace-only, this function is a
    silent no-op (returns ``False``); there is no log message, no warning,
    and no exception. The user has opted out by not configuring; we do
    not nag.

    When all three are present, an
    :class:`~opentelemetry.exporter.otlp.proto.http.trace_exporter.OTLPSpanExporter`
    is built with HTTP Basic authentication
    (``Authorization: Basic b64(public_key:secret_key)``) per Langfuse's
    documented OTel ingest contract
    (https://langfuse.com/docs/opentelemetry/get-started). The exporter is
    wrapped in a :class:`~opentelemetry.sdk.trace.export.BatchSpanProcessor`
    and added as a **secondary** processor on ``provider`` -- the
    OpenSearch processor is never replaced. Both processors receive every
    span. A single ``logging.info`` line confirms registration (host
    only; **secret keys are never logged**).

    Resolved decisions (from M1-I2-06 brief; closes proposal OQ-6):

    * Use the OTLP HTTP path (not gRPC; not the ``langfuse`` Python SDK)
      to avoid a new third-party dependency -- the OTel exporter is
      already pinned via ``opentelemetry-exporter-otlp``.
    * Basic-auth header construction matches Langfuse docs exactly.
    * Failed exports to a misconfigured Langfuse host do **not** affect
      the OpenSearch exporter -- both are independent BatchSpanProcessors.

    Parameters
    ----------
    provider:
        The :class:`~opentelemetry.sdk.trace.TracerProvider` to attach the
        secondary processor to. Caller owns the provider; this function
        just adds (never removes) a processor.

    Returns
    -------
    bool
        ``True`` if the Langfuse exporter was registered, ``False`` if
        the env-var gate was not satisfied (quiet no-op).
    """
    host = os.environ.get("LANGFUSE_HOST", "").strip()
    public_key = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    secret_key = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    if not (host and public_key and secret_key):
        return False

    endpoint = f"{host.rstrip('/')}/api/public/otel/v1/traces"
    creds = base64.b64encode(
        f"{public_key}:{secret_key}".encode("utf-8")
    ).decode("ascii")
    headers = {"Authorization": f"Basic {creds}"}

    lf_exporter = _OTLPHTTPSpanExporter(endpoint=endpoint, headers=headers)
    provider.add_span_processor(BatchSpanProcessor(lf_exporter))
    # NOTE: never log the secret_key (or the assembled basic-auth blob).
    LOG.info("Langfuse OTel exporter registered (host=%s)", host)
    return True


# --- TracerProvider bootstrap ---------------------------------------------


def init_tracer(
    service_name: str = _DEFAULT_SERVICE_NAME,
    *,
    index_prefix: str = _DEFAULT_INDEX_PREFIX,
) -> TracerProvider | NoOpTracerProvider:
    """Idempotent OTel ``TracerProvider`` bootstrap for the agent module.

    First call: builds an :class:`OpenSearchBulkSpanExporter`, wraps it in a
    :class:`~opentelemetry.sdk.trace.export.BatchSpanProcessor`, attaches
    that processor to a fresh :class:`TracerProvider` (with
    ``service.name`` / ``service.namespace`` resource attributes), and
    registers it as the global provider via
    :func:`opentelemetry.trace.set_tracer_provider`. Subsequent calls
    detect the already-installed provider and return it without
    re-registering.

    If ``MALCOLM_AI_TRACING_DISABLED=true`` is set in the env, returns a
    :class:`~opentelemetry.trace.NoOpTracerProvider` and registers
    nothing; this gives unit tests and offline runs a zero-cost escape.

    A secondary Langfuse OTLP exporter is registered when all three env
    vars ``LANGFUSE_HOST``, ``LANGFUSE_PUBLIC_KEY``, and
    ``LANGFUSE_SECRET_KEY`` are set (see
    :func:`_maybe_register_langfuse_exporter`). When any is unset the
    Langfuse path is a quiet no-op; the OpenSearch exporter is always
    registered regardless.

    Parameters
    ----------
    service_name:
        Sets ``service.name`` resource attribute and the ``serviceName``
        field on every exported span document. Defaults to ``malcolm-ai``.
    index_prefix:
        Trace-index prefix; spans land in ``{prefix}-000001`` for M1.

    Returns
    -------
    TracerProvider | NoOpTracerProvider
        The active provider (real or no-op). Callers can use the returned
        provider directly or call :func:`trace.get_tracer_provider` later.
    """
    global _PROVIDER

    if os.environ.get("MALCOLM_AI_TRACING_DISABLED", "").lower() == "true":
        LOG.info("MALCOLM_AI_TRACING_DISABLED=true; returning NoOpTracerProvider")
        provider = NoOpTracerProvider()
        # We intentionally do NOT call set_tracer_provider here; leaving the
        # default ProxyTracerProvider in place lets callers re-init later if
        # they unset the flag.
        return provider

    with _INIT_LOCK:
        if _PROVIDER is not None:
            LOG.debug("init_tracer: returning cached provider")
            return _PROVIDER

        existing = trace.get_tracer_provider()
        # The OTel default is ProxyTracerProvider; anything else means someone
        # already initialised a real provider. Honour it (idempotency).
        if not _is_default_provider(existing):
            LOG.info(
                "init_tracer: existing TracerProvider detected (%s); reusing",
                type(existing).__name__,
            )
            _PROVIDER = existing  # type: ignore[assignment]
            return existing  # type: ignore[return-value]

        resource = Resource.create(
            {
                "service.name": service_name,
                "service.namespace": _DEFAULT_SERVICE_NAMESPACE,
            }
        )
        provider = TracerProvider(resource=resource)

        client = _build_opensearch_client()
        exporter = OpenSearchBulkSpanExporter(
            client,
            index_prefix=index_prefix,
            service_name=service_name,
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))

        # Secondary Langfuse exporter -- gated by LANGFUSE_HOST +
        # LANGFUSE_PUBLIC_KEY + LANGFUSE_SECRET_KEY (all three must be set).
        # Quiet no-op when any is unset; see _maybe_register_langfuse_exporter.
        _maybe_register_langfuse_exporter(provider)

        trace.set_tracer_provider(provider)
        _PROVIDER = provider
        LOG.info(
            "init_tracer: registered TracerProvider (service=%s, index_prefix=%s)",
            service_name,
            index_prefix,
        )
        return provider


def _is_default_provider(provider: Any) -> bool:
    """Return True iff ``provider`` is the SDK's default proxy provider.

    We can't import ``ProxyTracerProvider`` from a stable public path across
    OTel versions, so we name-match. This is the same trick the OTel SDK
    uses internally for the same purpose.
    """
    return type(provider).__name__ == "ProxyTracerProvider"


# --- LangGraph callback handler -------------------------------------------


class LangGraphSpanCallbackHandler(BaseCallbackHandler):
    """Emit one OTel span per LangGraph node entry/exit.

    Implements the :class:`~langchain_core.callbacks.BaseCallbackHandler`
    interface for chain lifecycle hooks. Each LangGraph node (a
    ``RunnableLambda`` in the M1-I2-04 stub graph) triggers
    :meth:`on_chain_start` / :meth:`on_chain_end` /
    :meth:`on_chain_error`; we start/end an OTel span around the node's
    lifecycle and tag it with:

    * ``node_name``: ``serialized.get("name")`` or ``kwargs["name"]``
    * ``thread_id``: ``metadata.get("thread_id")`` (LangGraph injects this
      from ``RunnableConfig.configurable.thread_id``)
    * ``state_size``: length of ``json.dumps(inputs)`` -- a coarse byte
      proxy that doesn't require any deeper introspection of
      :class:`project.ai.agent.state.AgentState`

    Spans are nested by parent ``run_id`` (LangChain's tree of runs maps
    cleanly to OTel parent-child span links) via OTel's context-propagation
    machinery: we use :func:`trace.set_span_in_context` when starting a
    child span so the per-node spans form a tree under the graph
    invocation's root.

    Per-``run_id`` state lives in :attr:`_active`; the handler is
    thread-safe for typical LangGraph use (one async/sync invocation at a
    time per handler instance) but a callsite running parallel invocations
    against the same handler should instantiate separate handlers per call.
    """

    def __init__(self, tracer_name: str = "malcolm.ai.langgraph") -> None:
        self._tracer = trace.get_tracer(tracer_name)
        self._active: dict[UUID, Any] = {}  # run_id -> (Span, context_token)
        self._lock = threading.Lock()
        # Hex traceId of the most recently started span. All spans in one graph
        # invoke share a traceId, so after a synchronous invoke this holds that
        # invoke's traceId — a cheap way for a caller (e.g. the benchmark harness)
        # to correlate its result row with the emitted trace. None while tracing
        # is disabled (the no-op span context is invalid).
        self.last_trace_id: str | None = None

    # --- helpers ---------------------------------------------------------

    @staticmethod
    def _node_name(
        serialized: dict[str, Any] | None,
        kwargs: dict[str, Any],
    ) -> str:
        if serialized and serialized.get("name"):
            return str(serialized["name"])
        if kwargs.get("name"):
            return str(kwargs["name"])
        # RunnableLambda's serialized payload puts the lambda repr under
        # repr/lc/etc.; fall back to a stable sentinel.
        return "unknown_node"

    @staticmethod
    def _state_size(payload: Any) -> int:
        try:
            return len(json.dumps(payload, default=str))
        except Exception:  # noqa: BLE001
            return -1

    # --- BaseCallbackHandler overrides ----------------------------------

    def on_chain_start(
        self,
        serialized: dict[str, Any] | None,
        inputs: dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        node_name = self._node_name(serialized, kwargs)
        thread_id = (metadata or {}).get("thread_id", "")
        attrs: dict[str, Any] = {
            "node_name": node_name,
            "thread_id": str(thread_id),
            "state_size": self._state_size(inputs),
        }
        if tags:
            attrs["tags"] = [str(t) for t in tags]

        # Parent-child linkage: if the parent run has an active span, start
        # this span inside that span's context.
        parent_span = None
        if parent_run_id is not None:
            with self._lock:
                parent_record = self._active.get(parent_run_id)
                if parent_record is not None:
                    parent_span, _ = parent_record

        if parent_span is not None:
            ctx = trace.set_span_in_context(parent_span)
            span = self._tracer.start_span(
                name=node_name, context=ctx, attributes=attrs
            )
        else:
            span = self._tracer.start_span(name=node_name, attributes=attrs)

        span_ctx = span.get_span_context()
        if span_ctx is not None and span_ctx.is_valid:
            self.last_trace_id = _hex_trace_id(span_ctx.trace_id)

        with self._lock:
            self._active[run_id] = (span, None)

    def on_chain_end(
        self,
        outputs: dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs: Any,
    ) -> Any:
        record = self._pop_active(run_id)
        if record is None:
            return
        span, _ = record
        try:
            span.set_attribute("output_state_size", self._state_size(outputs))
            span.set_status(Status(StatusCode.OK))
        finally:
            span.end()

    def on_chain_error(
        self,
        error: BaseException,
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        **kwargs: Any,
    ) -> Any:
        record = self._pop_active(run_id)
        if record is None:
            return
        span, _ = record
        try:
            span.record_exception(error)
            span.set_status(Status(StatusCode.ERROR, description=str(error)))
        finally:
            span.end()

    def _pop_active(self, run_id: UUID) -> tuple[Span, Any] | None:
        with self._lock:
            return self._active.pop(run_id, None)


# --- convenience constructor ----------------------------------------------


def make_tracing_callback(
    service_name: str = _DEFAULT_SERVICE_NAME,
    *,
    index_prefix: str = _DEFAULT_INDEX_PREFIX,
) -> LangGraphSpanCallbackHandler:
    """Initialise the global tracer and return a ready-to-use callback.

    Typical use::

        from project.ai.agent.tracing import make_tracing_callback
        from project.ai.agent.graph import compile_graph

        graph = compile_graph(saver)
        handler = make_tracing_callback()
        await graph.ainvoke(state, config={"configurable": {"thread_id": t},
                                           "callbacks": [handler]})

    If ``MALCOLM_AI_TRACING_DISABLED=true``, the handler is still returned
    but its span emissions go to the no-op tracer (zero exporter traffic).
    """
    init_tracer(service_name=service_name, index_prefix=index_prefix)
    return LangGraphSpanCallbackHandler()


__all__ = [
    "OpenSearchBulkSpanExporter",
    "LangGraphSpanCallbackHandler",
    "init_tracer",
    "make_tracing_callback",
]

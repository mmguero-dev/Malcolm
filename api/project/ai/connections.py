"""Centralized service connection config for Malcolm backends.

All AI subsystem modules that talk to OpenSearch, Arkime, NetBox, or
the Malcolm API should import from here instead of reading env vars directly.
"""

import os

# --- AI Engine Config ---
def _str2bool(val):
    return str(val).lower() in ("true", "1", "yes", "on")

AI_EXECUTE_ENABLED = _str2bool(os.environ.get("AI_EXECUTE_ENABLED", "false"))

# Time window applied to a dashboard navigation when the operator did not ask
# for one. ``now-1d`` suits a live sensor, but it is WRONG for any deployment
# whose data is historical: on the dev stack every document is from
# 2021-03..2022-03, so a `now-1d` default opened every dashboard on a window
# containing zero of 279,147 documents (measured 2026-07-30). The assistant
# looked broken while the data and the routing were both fine. Arkime
# navigation never showed the fault because it defaults to all-time
# (``date=-1``) — which is why Arkime queries were the only ones that
# demoed well.
#
# Set AI_DEFAULT_TIME_FROM to cover the ingested capture (e.g. `now-5y`) on
# any stack loaded with historical PCAP.
AI_DEFAULT_TIME_FROM = os.environ.get("AI_DEFAULT_TIME_FROM", "now-1d")
AI_DEFAULT_TIME_TO = os.environ.get("AI_DEFAULT_TIME_TO", "now")

# --- OpenSearch ---
OPENSEARCH_URL = os.environ.get("OPENSEARCH_URL", "https://opensearch:9200")
OPENSEARCH_VERIFY_SSL = os.environ.get(
    "OPENSEARCH_SSL_CERTIFICATE_VERIFICATION", "false"
).lower() not in ("false", "0", "no", "")
def _resolve_opensearch_auth():
    """Resolve OpenSearch ``(user, password)``. Never raises.

    Resolution order:

    1. Explicit ``OPENSEARCH_USER`` / ``OPENSEARCH_PASSWORD`` env.
    2. **The curlrc named by ``OPENSEARCH_CREDS_CONFIG_FILE``** — this is what
       Malcolm actually sets in the api container; the env pair above is *not*
       set there. Parsed with ``malcolm_utils.ParseCurlFile`` (the value is
       curl-config format and **quoted**: ``user: "u:p"``), the same parser
       ``tests/benchmark_to_opensearch.credentials()`` uses, rather than
       re-deriving the quoting.
    3. The historical ``("admin", "admin")`` fallback, kept for stock
       deployments that rely on it.

    **Why this exists (Phase-3 finding, 2026-07-17):** step 2 was missing, so
    every consumer of :data:`OPENSEARCH_AUTH` silently authenticated as
    ``admin/admin`` and got **401** against a real Malcolm cluster. That
    broke the M3 telemetry drain (0 docs written, a logged warning only) *and*
    had been silently failing the legacy ``audit.py`` writes all along — the
    ``malcolm_ai_audit-*`` index did not exist on the dev stack. Hermetic tests
    never caught it because they inject a fake client, so the real credential
    path never ran.
    """
    user, pw = os.environ.get("OPENSEARCH_USER"), os.environ.get("OPENSEARCH_PASSWORD")
    if user and pw:
        return user, pw
    curlrc = os.environ.get("OPENSEARCH_CREDS_CONFIG_FILE")
    if curlrc:
        try:
            import malcolm_utils

            creds = malcolm_utils.ParseCurlFile(curlrc)
            if creds.get("user"):
                return creds["user"], creds.get("password", "")
        except Exception:  # noqa: BLE001 — auth resolution must never break import
            pass
    return "admin", "admin"


_os_user, _os_pass = _resolve_opensearch_auth()
OPENSEARCH_AUTH = (_os_user, _os_pass) if _os_user else None

# --- Arkime ---
ARKIME_URL = os.environ.get("ARKIME_URL", "https://arkime:8005")
ARKIME_VERIFY_SSL = os.environ.get(
    "ARKIME_SSL_CERTIFICATE_VERIFICATION", "false"
).lower() not in ("false", "0", "no", "")
# ⚠️ Arkime does NOT use HTTP Basic Auth. ``arkime/etc/config.ini`` sets
# ``userNameHeader=x-forwarded-user``, so the viewer trusts an identity HEADER
# and Malcolm's nginx populates it from the Basic-Auth user on browser
# requests. A server-side caller like this agent bypasses nginx (it talks to
# ``https://arkime:8005`` directly), so it must send the header itself —
# otherwise EVERY Arkime call 401s.
#
# ``ARKIME_USER``/``ARKIME_PASSWORD`` below are kept only because they were
# the original (non-functional) design: they are not Malcolm variables,
# nothing in ``scripts/configure`` ever set them, and Basic Auth would not
# have satisfied Arkime even if they had been. Verified live 2026-07-20:
# no header -> 401; ``X-Forwarded-User: <user>`` -> 200.
#
# ⚠️ TRUST BOUNDARY: because Arkime trusts this header unconditionally, the
# value here is an assertion of identity, not proof of it. That is the same
# trust model nginx relies on, but it means this service identity can act as
# any Arkime user. Prefer a dedicated, least-privileged account over a human's.
# FOLLOW-UP: the honest version propagates the REQUESTING user's identity
# (routes.py already resolves a ``user_id`` per request) rather than a single
# static service identity, so Arkime's own audit reflects who actually asked.
# That needs the user threaded through the graph to the tool layer.
ARKIME_FORWARDED_USER = os.environ.get("ARKIME_FORWARDED_USER", "")
ARKIME_HEADERS: dict[str, str] = (
    {"X-Forwarded-User": ARKIME_FORWARDED_USER} if ARKIME_FORWARDED_USER else {}
)

_ark_user = os.environ.get("ARKIME_USER", os.environ.get("MALCOLM_API_USER", ""))
_ark_pass = os.environ.get("ARKIME_PASSWORD", os.environ.get("MALCOLM_API_PASSWORD", ""))
ARKIME_AUTH = (_ark_user, _ark_pass) if _ark_user else None

# --- Malcolm API ---
MALCOLM_API_URL = os.environ.get("MALCOLM_API_URL", "http://api:5000")
MALCOLM_API_PREFIX = os.environ.get("MALCOLM_API_PREFIX", "mapi")
MALCOLM_API_VERIFY_SSL = _str2bool(os.environ.get("MALCOLM_API_VERIFY_SSL", "false"))
_api_user = os.environ.get("MALCOLM_API_USER", "")
_api_pass = os.environ.get("MALCOLM_API_PASSWORD", "")
MALCOLM_API_AUTH = (_api_user, _api_pass) if _api_user else None

# --- NetBox ---
NETBOX_URL = os.environ.get("NETBOX_URL", "http://netbox:8080/netbox")
NETBOX_TOKEN = os.environ.get("NETBOX_TOKEN", "")
# Mirror the OPENSEARCH_/ARKIME_ env-var convention for SSL verification so the
# agent/tools.py @tool bodies (M2-I1-01) can honor a single uniform knob.
# Default ``false`` matches OS/Arkime backwards-compat; flip via env when ready.
NETBOX_VERIFY_SSL = os.environ.get(
    "NETBOX_SSL_CERTIFICATE_VERIFICATION", "false"
).lower() not in ("false", "0", "no", "")
_nb_user = os.environ.get("NETBOX_USER", os.environ.get("MALCOLM_API_USER", ""))
_nb_pass = os.environ.get("NETBOX_PASSWORD", os.environ.get("MALCOLM_API_PASSWORD", ""))
NETBOX_AUTH = (_nb_user, _nb_pass) if _nb_user else None

# --- Ollama ---
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://ollama:11434")
# Requires: ollama pull nomic-embed-text  (768-d embedder for RAG grounding; air-gap: pullable/bakeable via Ollama at field sites)
OLLAMA_EMBED_MODEL = os.environ.get("OLLAMA_EMBED_MODEL", "nomic-embed-text")

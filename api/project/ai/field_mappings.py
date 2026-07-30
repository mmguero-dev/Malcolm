"""Cross-service field translation mappings.

These mappings translate between ECS (Elastic Common Schema) field names used
throughout Malcolm and tool-native field names used by individual backends.
"""

import math
import re
import urllib.parse

# Comprehensive ECS -> Arkime field mapping
ECS_TO_ARKIME = {
    # IP addresses
    "source.ip": "ip.src",
    "destination.ip": "ip.dst",
    "related.ip": "ip",
    "client.ip": "ip.src",
    "server.ip": "ip.dst",
    # Ports
    "source.port": "port.src",
    "destination.port": "port.dst",
    "client.port": "port.src",
    "server.port": "port.dst",
    # Network
    "network.protocol": "protocols",
    "network.transport": "ipProtocol",
    "network.vlan.id": "vlan",
    "network.bytes": "bytes",
    "network.community_id": "communityId",
    # MAC addresses
    "source.mac": "mac.src",
    "destination.mac": "mac.dst",
    # GeoIP
    "source.geo.country_iso_code": "geoip.src",
    "destination.geo.country_iso_code": "geoip.dst",
    # DNS
    "zeek.dns.query": "host.dns",
    "dns.question.name": "host.dns",
    # HTTP
    "zeek.http.uri": "http.uri",
    "zeek.http.method": "http.method",
    "http.request.method": "http.method",
    "url.full": "http.uri",
    "user_agent.original": "http.useragent",
    # TLS/SSL
    "tls.server.ja3s": "tls.ja3s",
    "tls.client.ja3": "tls.ja3",
    # File
    "file.hash.md5": "file.md5",
    "file.hash.sha256": "file.sha256",
    "file.mime_type": "file.mime",
    # Suricata
    "suricata.alert.signature": "suricata.signature",
    "suricata.alert.signature_id": "suricata.signatureId",
    "suricata.alert.severity": "suricata.severity",
    # Tags
    "tags": "tags",
    # Event
    "event.dataset": "node",
    # Zeek notices and detections (pass-through)
    "zeek.notice.category": "zeek.notice.category",
    "zeek.notice.sub_category": "zeek.notice.sub_category",
    "zeek.notice.note": "zeek.notice.note",
    "zeek.weird.name": "zeek.weird.name",
    # Vulnerability / rule fields
    "vulnerability.id": "vulnerability.id",
    "vulnerability.category": "vulnerability.category",
    "rule.category": "rule.category",
    "rule.name": "rule.name",
    # Threat intelligence
    "threat.technique.id": "threat.technique.id",
    "threat.tactic.name": "threat.tactic.name",
}


ARKIME_TO_ECS = {v: k for k, v in ECS_TO_ARKIME.items()}


def _quote_arkime_value(value_str):
    """Quote an Arkime value if it contains special characters."""
    if any(c in value_str for c in ':=/+ ') and not value_str.startswith('"'):
        return f'"{value_str}"'
    return value_str


def _parse_filter_string(text):
    """Parse a ``"field:value"`` string into ``{field: value}``.

    Returns ``{}`` for anything that is not plausibly a field:value pair, so
    LLM prose ("packets from 10.0.0.1") degrades to "no filters" rather than
    inventing a field named ``"packets from 10.0.0.1"``.

    Splits on the FIRST colon only: values legitimately contain colons
    (``community.id:1:abc==``).
    """
    if not isinstance(text, str) or ":" not in text:
        return {}
    field, _, value = text.partition(":")
    field = field.strip()
    value = value.strip()
    # A field name has no whitespace. This is what separates a real
    # ``source.ip:10.0.0.1`` from a sentence that happens to contain a colon.
    if not field or not value or any(c.isspace() for c in field):
        return {}
    return {field: value}


def normalize_filters(filters):
    """Coerce LLM-authored ``filters`` into the ``{field: value}`` dict shape.

    ``filters`` is LLM-authored and is **not** reliably a dict. Commit
    ``39196dbb`` established that: observed live as ``list``, ``str`` and
    ``None`` across repeated identical /ask calls (~25% of requests), each
    raising ``AttributeError: '<type>' object has no attribute 'items'`` and
    surfacing as a hard 500. That fix stopped the 500s by degrading any
    non-dict to ``{}``.

    **But "no longer crashes" was not "still correct."** Measured live on
    rlyeh 2026-07-20, the model's *routine* output for "export the pcap for
    traffic from 10.0.0.1" is the list-of-objects form::

        [{"field": "source.ip", "value": "10.0.0.1"}]

    which the ``{}`` degrade turned into the ``"*"`` match-all below — so the
    user's filter was silently DISCARDED and the query widened to everything.
    That is strictly worse than a 500 for a destructive tool: an approved
    ``arkime:export`` would have exported the whole capture. The 8/10 -> 10/10
    measurement that signed off ``39196dbb`` counted successful responses, not
    surviving filters, so it could not see this.

    Recognised shapes — all observed live, none hypothetical:

    * ``{"source.ip": "10.0.0.1"}``                       -> unchanged
    * ``[{"field": "source.ip", "value": "10.0.0.1"}]``   -> ``{"source.ip": "10.0.0.1"}``
    * ``[{"source.ip": "10.0.0.1"}]``                     -> merged dicts
    * ``["source.ip:10.0.0.1"]``                          -> parsed ``field:value`` strings
    * ``"source.ip:10.0.0.1"``                            -> single parsed string
    * anything else (None, prose, ...)                    -> ``{}``

    Repeated fields collapse into a list value, which both converters already
    render as an OR group.

    ⚠️ **This coverage is best-effort and WILL lag the model.** A rehearsal on
    2026-07-20 measured 35% of runs of one query emitting a shape this
    function did not then recognise. Callers must therefore not treat "empty
    result" as "no constraint intended" for any destructive operation — see
    :func:`project.ai.agent.tools.arkime_export_pcap`, which fails closed
    rather than exporting everything.
    """
    if isinstance(filters, dict):
        return filters
    if isinstance(filters, str):
        parsed = _parse_filter_string(filters)
        return parsed if parsed else {}
    if not isinstance(filters, list):
        return {}

    out: dict = {}

    def _put(field, value):
        if field is None:
            return
        field = str(field)
        if field in out:
            existing = out[field]
            if isinstance(existing, list):
                existing.append(value)
            else:
                out[field] = [existing, value]
        else:
            out[field] = value

    for item in filters:
        if isinstance(item, str):
            # ``["source.ip:10.0.0.1"]`` — a list of field:value strings.
            for k, v in _parse_filter_string(item).items():
                _put(k, v)
            continue
        if not isinstance(item, dict):
            continue
        if "field" in item and "value" in item:
            _put(item.get("field"), item.get("value"))
        else:
            # A bare {field: value} mapping inside the list.
            for k, v in item.items():
                _put(k, v)
    return out


def ecs_filters_to_arkime_expression(filters: dict) -> str:
    """Translate ECS field:value filters to an Arkime expression string.

    Handles list values (from merge_filters) as OR expressions,
    and special character quoting.

    ``filters`` is normalised first (see :func:`normalize_filters`) because
    the LLM emits several shapes; an unrecognised one degrades to "no
    filters" -> the ``"*"`` match-all returned below.
    """
    filters = normalize_filters(filters)
    parts = []
    for ecs_field, value in filters.items():
        arkime_field = ECS_TO_ARKIME.get(ecs_field, ecs_field)
        if isinstance(value, list):
            or_parts = [f'{arkime_field} == {_quote_arkime_value(str(v))}' for v in value]
            parts.append(f'({" || ".join(or_parts)})')
        else:
            parts.append(f'{arkime_field} == {_quote_arkime_value(str(value))}')
    return " && ".join(parts) if parts else "*"


def ecs_filters_to_lucene_query(filters: dict) -> str:
    """Translate ECS field:value filters to a Lucene/DQL query string.

    Handles list values as OR groups and quotes values with special characters.

    Same LLM-authored-shape normalisation as
    :func:`ecs_filters_to_arkime_expression` — see :func:`normalize_filters`.
    """
    filters = normalize_filters(filters)
    parts = []
    for field, value in filters.items():
        if isinstance(value, list):
            or_parts = [f'{field}:"{v}"' for v in value]
            parts.append(f'({" OR ".join(or_parts)})')
        else:
            value_str = str(value)
            if any(c in value_str for c in ' :=/+') and not value_str.startswith('"'):
                parts.append(f'{field}:"{value_str}"')
            else:
                parts.append(f'{field}:{value_str}')
    return " AND ".join(parts) if parts else "*"


# Multipliers to hours for the relative-time suffixes the model emits.
# ``m`` is minutes (OpenSearch date-math); ``M`` is months. Case matters.
_RELATIVE_UNIT_HOURS = {
    "s": 1 / 3600,
    "m": 1 / 60,
    "h": 1,
    "d": 24,
    "w": 24 * 7,
    "M": 24 * 30,
    "y": 24 * 365,
}

_RELATIVE_RE = re.compile(r"^now-(\d+)([smhdwMy])$")


def relative_time_to_arkime_date(from_time: str, to_time: str = "") -> int:
    """Convert an OpenSearch-style relative range to Arkime's ``date`` (hours).

    Arkime's sessions view takes a *lookback in hours* (Malcolm's own
    dashboards link with ``&date=4380``), not the ``now-24h`` date-math the
    rest of this codebase speaks. Nothing translated between the two, so
    :func:`build_arkime_url` pinned ``date=-1`` and every Arkime navigation
    landed on ALL time — "show me arkime sessions from the last 24 hours"
    silently ignored the range (rehearsal 2026-07-20).

    Returns ``-1`` (all time, Arkime's own sentinel) when the range is
    absent, unparseable, or does not end at "now" — an open-ended range is
    better shown wide than shown wrong. Rounds up to a minimum of 1 hour.
    """
    if not from_time:
        return -1
    if to_time and str(to_time).strip() not in ("now", ""):
        # An absolute or past-anchored window; Arkime's ``date`` cannot
        # express it, so fall back to all-time rather than lie about it.
        return -1
    match = _RELATIVE_RE.match(str(from_time).strip())
    if not match:
        return -1
    amount, unit = int(match.group(1)), match.group(2)
    hours = amount * _RELATIVE_UNIT_HOURS[unit]
    return max(1, math.ceil(hours))


def build_arkime_url(expression: str, date: int = -1) -> str:
    """Build a relative URL for the Arkime sessions view.

    ``date`` is a lookback in HOURS (``-1`` = all time); use
    :func:`relative_time_to_arkime_date` to derive it from a ``now-24h``
    style range.
    """
    return f"/arkime/sessions?expression={urllib.parse.quote(expression)}&date={date}"


def build_arkime_pcap_url(expression: str, date: int = -1) -> str:
    """Build a relative URL for Arkime PCAP export."""
    return f"/arkime/api/sessions/pcap?expression={urllib.parse.quote(expression)}&date={date}"


def build_netbox_url(query: str) -> str:
    """Build a relative URL for NetBox search."""
    return f"/netbox/search/?q={urllib.parse.quote(query)}"

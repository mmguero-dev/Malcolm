"""LLM-authored ``filters`` arrive in several shapes; the user's filter must
survive all of them.

Commit 39196dbb stopped the ~25% hard-500s by degrading any non-dict to
``{}``. That fixed the crash but silently DISCARDED the filter, widening the
query to match-all. Measured live on rlyeh 2026-07-20: the model's routine
output for "export the pcap for traffic from 10.0.0.1" is the
list-of-objects form, so this was the common path, not an edge case.

For a destructive tool that is worse than the crash it replaced: an approved
``arkime:export`` with a ``"*"`` expression exports the entire capture.
"""
import pytest

from project.ai.config.dashboards.catalog import DashboardCatalog  # noqa: F401
from project.ai.config.tools.translators import arkime_export, arkime_open
from project.ai.field_mappings import (
    ecs_filters_to_arkime_expression,
    ecs_filters_to_lucene_query,
    normalize_filters,
)

# The exact payload observed live on rlyeh.
LIVE_LIST = [{"field": "source.ip", "value": "10.0.0.1"}]
DICT = {"source.ip": "10.0.0.1"}


@pytest.mark.parametrize("shape", [
    DICT,
    LIVE_LIST,
    [{"source.ip": "10.0.0.1"}],          # bare mapping inside a list
])
def test_all_known_shapes_normalize_to_the_same_dict(shape):
    assert normalize_filters(shape) == DICT


@pytest.mark.parametrize("junk", [None, 42, [1, 2, 3], {}, []])
def test_unrecognised_shapes_degrade_to_empty(junk):
    """Genuinely unusable input degrades to no-filters.

    NB ``"source.ip:10.0.0.1"`` was in this list until the 2026-07-20
    rehearsal showed the model emits that bare-string form routinely — it is
    now PARSED (see test_observed_string_shapes_now_normalize). Asserting it
    degraded to ``{}`` was pinning the filter-dropping bug, not guarding it.
    """
    assert normalize_filters(junk) == {}


def test_repeated_fields_collapse_to_an_or_group():
    got = normalize_filters([
        {"field": "source.ip", "value": "10.0.0.1"},
        {"field": "source.ip", "value": "10.0.0.2"},
    ])
    assert got == {"source.ip": ["10.0.0.1", "10.0.0.2"]}
    assert ecs_filters_to_arkime_expression(got) == (
        '(ip.src == 10.0.0.1 || ip.src == 10.0.0.2)'
    )


def test_live_list_shape_survives_into_an_arkime_expression():
    """The regression that mattered: this used to return '*' (match-all)."""
    assert ecs_filters_to_arkime_expression(LIVE_LIST) == "ip.src == 10.0.0.1"
    assert ecs_filters_to_arkime_expression(LIVE_LIST) != "*"


def test_live_list_shape_survives_into_a_lucene_query():
    assert "10.0.0.1" in ecs_filters_to_lucene_query(LIVE_LIST)


def test_arkime_export_no_longer_emits_an_empty_expression():
    """Defect A: read params['expression'], a key the model never emits."""
    out = arkime_export({"filters": LIVE_LIST})
    assert out["expression"] == "ip.src == 10.0.0.1"


def test_arkime_export_never_silently_widens_to_match_all():
    """Safety: a destructive export must not become 'export everything'.

    With the filter present the expression must be specific. This is the
    assertion that would have caught shipping defect A's fix alone.
    """
    out = arkime_export({"filters": LIVE_LIST})
    assert out["expression"] != "*", (
        "an approved destructive export widened to match-all — this would "
        "export the entire capture"
    )


def test_arkime_export_honours_a_literal_expression_when_supplied():
    out = arkime_export({"expression": "ip.src == 8.8.8.8"})
    assert out["expression"] == "ip.src == 8.8.8.8"


def test_arkime_open_and_export_agree_on_the_same_filters():
    """The two siblings diverged; they must not again."""
    assert (
        arkime_open({"filters": LIVE_LIST})["expression"]
        == arkime_export({"filters": LIVE_LIST})["expression"]
    )


# ---------------------------------------------------------------------------
# The nav-action builder carried a duplicate of the same defect.
# ---------------------------------------------------------------------------

def test_build_action_export_url_carries_the_expression():
    """routes._build_action had its own `params.get("expression")` copy.

    Demo-visible: every export intent rendered an empty Arkime URL and a
    bare "Arkime export: " description.
    """
    from project.ai.routes import _build_action

    action = _build_action("arkime:export", {"filters": LIVE_LIST})
    assert "ip.src" in action["url"], action
    assert action["description"] != "Arkime export: "
    assert "10.0.0.1" in action["description"]


def test_build_action_open_and_export_agree():
    from project.ai.routes import _build_action

    opened = _build_action("arkime:open", {"filters": LIVE_LIST})
    exported = _build_action("arkime:export", {"filters": LIVE_LIST})
    assert opened["url"] == exported["url"]


# ===========================================================================
# Shapes found by the 2026-07-20 live rehearsal (20 runs of one export query
# widened to match-all 7 times — 35%). Each of these is an OBSERVED payload.
# ===========================================================================

@pytest.mark.parametrize("shape", [
    ["source.ip:10.0.0.1"],                 # list of field:value STRINGS
    "source.ip:10.0.0.1",                   # a bare field:value string
])
def test_observed_string_shapes_now_normalize(shape):
    assert normalize_filters(shape) == DICT


def test_value_containing_colons_survives():
    """community.id values are themselves colon-delimited."""
    assert normalize_filters("community.id:1:abc==") == {"community.id": "1:abc=="}


@pytest.mark.parametrize("prose", [
    "packets from 10.0.0.1",                # no colon at all
    "show me: everything",                  # colon, but the field has spaces
])
def test_prose_does_not_become_a_fabricated_field(prose):
    """Degrade to no-filters rather than inventing a field name."""
    assert normalize_filters(prose) == {}


def test_singular_filter_key_is_honoured():
    """The model emits `filter` often enough to matter."""
    from project.ai.config.tools.translators import arkime_open

    assert arkime_open({"filter": DICT})["expression"] == "ip.src == 10.0.0.1"


# ===========================================================================
# FAIL-CLOSED: an unconstrained destructive export must refuse.
# ===========================================================================

@pytest.mark.parametrize("expression", ["*", "", "   ", None])
def test_export_pcap_refuses_unconstrained_export(expression):
    """The safety property that does NOT depend on shape coverage.

    arkime_export_pcap sends date=-1, so expression="*" means the ENTIRE
    capture across all time. Shape handling is best-effort and will lag the
    model; this refusal does not. Measured live: 35% of runs of a filtered
    export request reached the tool with "*".
    """
    import asyncio

    from project.ai.agent.tools import arkime_export_pcap

    result = asyncio.run(arkime_export_pcap.coroutine(expression=expression))
    assert result.get("refused") is True, result
    assert "error" in result
    assert "entire capture" in result["error"]


def test_export_pcap_allows_a_constrained_export(monkeypatch):
    """The refusal must not block legitimate narrow exports.

    Asserts the tool returns a DOWNLOAD URL and makes no HTTP call. It used
    to GET /api/sessions/pcap and hand the response to `_do_request`, which
    calls .json() on it — but that endpoint returns raw PCAP BYTES, so a
    successful export always died with a utf-8 decode error. That stayed
    hidden while Arkime was 401ing and only appeared once auth worked.
    """
    import asyncio

    from project.ai.agent import tools as tools_module

    called = []

    async def _fail_if_called(method, url, **kw):
        called.append(url)
        return {}

    monkeypatch.setattr(tools_module, "_do_request", _fail_if_called)
    result = asyncio.run(
        tools_module.arkime_export_pcap.coroutine(expression="ip.src == 10.0.0.1")
    )
    assert not called, f"export must not stream the capture through the agent: {called}"
    assert "url" in result
    assert "ip.src" in result["url"]
    assert result["expression"] == "ip.src == 10.0.0.1"
    assert "refused" not in result

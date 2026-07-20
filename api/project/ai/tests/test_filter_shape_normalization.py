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


@pytest.mark.parametrize("junk", ["source.ip:10.0.0.1", None, 42, [1, 2, 3]])
def test_unrecognised_shapes_degrade_to_empty(junk):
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

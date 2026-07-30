"""A requested time range must reach the destination, and must never survive
as a filter on a field that does not exist.

Two independent defects, both measured live, both invisible because each one
fails *quietly* rather than erroring:

1. **The range leaked into the expression.** The model routinely packs the
   range into ``filters`` rather than ``time_from``. Only the
   ``opensearch_dashboards:filter`` branch lifted it back out, so
   "show me arkime sessions from the last 24 hours" produced the Arkime
   expression ``timestamp == now-24h..now`` — ``timestamp`` is not an Arkime
   field, so it matched NOTHING and the operator saw an empty result set that
   looked like an honest answer. Reproduced against the live stack
   2026-07-30, unchanged since the 2026-07-20 rehearsal logged it.

2. **The range never reached the URL.** ``build_arkime_url`` pinned
   ``date=-1`` (all time) and no caller passed anything else, so even a
   correctly-parsed ``now-24h`` navigated to the full capture. Arkime's
   ``date`` is a lookback in HOURS — Malcolm's own dashboards link with
   ``&date=4380`` — and nothing translated the ``now-24h`` date-math the rest
   of this codebase speaks into it.

The two compose: the first made the query wrong, the second made the window
wrong, and together they read on screen as "the assistant ignored me".
"""
import pytest

from project.ai.config.tools.translators import (
    arkime_open,
    lift_time_from_filters,
    resolve_time_and_filters,
)
from project.ai.field_mappings import relative_time_to_arkime_date
from project.ai.routes import _build_action


# ---------------------------------------------------------------- separators

@pytest.mark.parametrize("packed,expected", [
    ("now-24h..now", ("now-24h", "now")),      # live 2026-07-30 (Lucene range)
    ("now-2y, now", ("now-2y", "now")),        # live 2026-07-20
    ("now-7d TO now", ("now-7d", "now")),
    ("now-24h", ("now-24h", "")),              # start only
])
def test_every_observed_range_separator_splits(packed, expected):
    frm, to, cleaned = lift_time_from_filters({"timestamp": packed})
    assert (frm, to) == expected
    assert cleaned == {}, "the time key must not survive as a filter"


@pytest.mark.parametrize("key", [
    "time_range", "time", "@timestamp", "timestamp", "time_period",
])
def test_the_range_is_lifted_from_whichever_key_the_model_chose(key):
    frm, _to, cleaned = lift_time_from_filters({key: "now-24h..now"})
    assert frm == "now-24h"
    assert cleaned == {}


# ------------------------------------------------- value-based detection

# Three consecutive live runs of "show me arkime sessions from the last 24
# hours" against rlyeh on 2026-07-30, AFTER the key-allowlist fix shipped.
# The model put the range under a different key every time — which is why
# detection keys off the VALUE being date-math, not off the key's name.
@pytest.mark.parametrize("filters", [
    {"timestamp": "now-24h..now"},          # run 3 — in the allowlist
    {"time_range_from": "now-24h"},         # run 1 — NOT in the allowlist
    {"session.start_time": "now-24h"},      # run 2 — NOT in the allowlist
])
def test_a_range_is_found_under_whatever_key_the_model_invented(filters):
    action = _build_action("arkime:open", {"filters": filters})

    assert action["description"] == "Arkime: *", "a time value leaked in as a filter"
    assert "date=24" in action["url"], "the 24h window was dropped"


def test_a_range_split_across_two_keys_is_reassembled():
    action = _build_action(
        "arkime:open", {"filters": {"start_time": "now-7d", "end_time": "now"}}
    )
    assert action["description"] == "Arkime: *"
    assert "date=168" in action["url"]


@pytest.mark.parametrize("filters", [
    {"source.ip": "10.0.0.1"},
    {"host.name": "nowhere"},                  # starts with "now"
    {"dns.question.name": "now.example.com"},  # starts with "now"
    {"http.request.method": "now"},            # bare "now" IS date-math but
                                               # carries no range on its own
])
def test_real_data_that_merely_looks_time_ish_is_not_lifted(filters):
    """The value rule must not eat genuine filters — a false positive here
    silently drops the operator's actual search term."""
    _frm, _to, cleaned = lift_time_from_filters(filters)
    assert cleaned == filters


def test_a_real_filter_is_untouched_by_the_lift():
    frm, to, cleaned = lift_time_from_filters(
        {"source.ip": "10.0.0.1", "timestamp": "now-24h..now"}
    )
    assert (frm, to) == ("now-24h", "now")
    assert cleaned == {"source.ip": "10.0.0.1"}


# ------------------------------------------------------- hours conversion

@pytest.mark.parametrize("frm,to,hours", [
    ("now-24h", "now", 24),
    ("now-7d", "now", 168),
    ("now-1h", "", 1),
    ("now-2y", "now", 17520),
    ("now-30m", "now", 1),      # sub-hour rounds UP; never to 0 (= "no data")
])
def test_relative_ranges_become_an_arkime_hour_lookback(frm, to, hours):
    assert relative_time_to_arkime_date(frm, to) == hours


@pytest.mark.parametrize("frm,to", [
    ("", ""),                        # no range asked for
    ("now-7d", "now-1d"),            # past-anchored: Arkime cannot express it
    ("2026-07-01", "2026-07-08"),    # absolute
    ("last tuesday", "now"),         # unparseable prose
])
def test_ranges_arkime_cannot_express_fall_back_to_all_time(frm, to):
    """-1 is Arkime's own all-time sentinel.

    Showing a wider window than asked is recoverable by the operator; showing
    a *wrong* narrow one silently hides evidence.
    """
    assert relative_time_to_arkime_date(frm, to) == -1


# --------------------------------------------------- end-to-end navigation

def test_the_live_query_that_was_broken_now_navigates_correctly():
    """The exact params the live stack produced for "arkime sessions from the
    last 24 hours" (rlyeh, 2026-07-30)."""
    action = _build_action("arkime:open", {"filters": {"timestamp": "now-24h..now"}})

    assert "timestamp" not in action["url"], "bogus non-Arkime field leaked"
    assert "date=24" in action["url"], "the 24h window was dropped"
    assert action["description"] == "Arkime: *"


def test_a_filter_and_a_range_both_survive_together():
    action = _build_action("arkime:open", {
        "filters": {"source.ip": "10.0.0.1", "timestamp": "now-24h..now"},
    })
    assert action["description"] == "Arkime: ip.src == 10.0.0.1"
    assert "date=24" in action["url"]


def test_an_explicit_time_from_beats_one_packed_into_filters():
    frm, to, _ = resolve_time_and_filters(
        {"filters": {"timestamp": "now-2y..now"}, "time_from": "now-1h"}
    )
    assert (frm, to) == ("now-1h", "now")


def test_a_query_with_no_range_still_gets_all_time():
    """Guards the fix against over-reach: absent a range, behaviour is unchanged."""
    action = _build_action("arkime:open", {"filters": {"source.ip": "10.0.0.1"}})
    assert "date=-1" in action["url"]


def test_export_carries_the_range_too():
    action = _build_action("arkime:export", {
        "filters": {"source.ip": "10.0.0.1"}, "time_from": "now-1h",
    })
    assert "date=1" in action["url"]
    assert action["description"] == "Arkime export: ip.src == 10.0.0.1"


def test_execute_mode_agrees_with_navigate_mode():
    """The translator feeds tool execution; nav feeds the URL. A range lifted
    in one and not the other means the operator sees a window the tool did not
    actually use."""
    params = {"filters": {"source.ip": "10.0.0.1", "timestamp": "now-24h..now"}}
    translated = arkime_open(params)

    assert translated["expression"] == "ip.src == 10.0.0.1"
    assert translated["start_time"] == "now-24h"
    assert translated["end_time"] == "now"


def test_dashboard_open_applies_a_range_packed_into_filters():
    action = _build_action(
        "opensearch_dashboards:open", {"topic": "DNS", "filters": {"@timestamp": "now-7d"}}
    )
    assert "now-7d" in action["url"], "fell back to the now-1d default"


# ------------------------------------------- the default window is config

def _reloaded_catalog_url(monkeypatch, **env):
    """Rebuild an action with connections re-read under the given env."""
    import importlib

    from project.ai import connections
    from project.ai.config.dashboards import catalog

    for k, v in env.items():
        monkeypatch.setenv(k, v)
    importlib.reload(connections)
    importlib.reload(catalog)
    try:
        return catalog.DashboardCatalog().dashboard_url(
            "2cf94cd0-ecab-40a5-95a7-8419f3a39cd9"
        )
    finally:
        for k in env:
            monkeypatch.delenv(k, raising=False)
        importlib.reload(connections)
        importlib.reload(catalog)


def test_the_default_window_is_still_now_1d(monkeypatch):
    """Guards against the demo-stack value leaking in as the product default."""
    assert "from:'now-1d'" in _reloaded_catalog_url(monkeypatch)


def test_a_deployment_can_widen_the_default_window(monkeypatch):
    """Every document on the dev stack is from 2021-03..2022-03, so the
    `now-1d` product default opened every dashboard on a window holding zero
    of 279,147 documents (measured 2026-07-30). Arkime navigation hid the
    fault by defaulting to all-time, which is why only Arkime demoed well."""
    url = _reloaded_catalog_url(monkeypatch, AI_DEFAULT_TIME_FROM="now-5y")
    assert "from:'now-5y'" in url
    assert "to:'now'" in url


def test_an_explicitly_requested_range_still_beats_the_default():
    action = _build_action(
        "opensearch_dashboards:open", {"topic": "DNS", "time_from": "now-7d"}
    )
    assert "from:'now-7d'" in action["url"]


# --------------------------------------------------------- strelka:open

def test_strelka_open_navigates_instead_of_dead_ending():
    """``strelka:open`` is in the router vocabulary and its dashboard exists,
    but ``_build_action`` had no branch for it — so every file-scanning
    request returned the "no navigation available" info action (3/3 in the
    2026-07-20 rehearsal)."""
    action = _build_action("strelka:open", {"filters": {"file.mime_type": "application/pdf"}})

    assert action["type"] == "url", "still dead-ending on the info action"
    assert "/dashboards/app/dashboards" in action["url"]
    assert "file.mime_type" in action["url"]

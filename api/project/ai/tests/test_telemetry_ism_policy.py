"""Hermetic tests for the telemetry ISM rollover->delete retention policy (M3-I2-02).

No live cluster, no network: a fake OpenSearch client records the ISM policy
PUT + add-policy call and the template settings injection, and the assertions
are about *that*. What ships to a real cluster is exactly the calls recorded
here.

Why the ``main()`` tests at the bottom exist
--------------------------------------------
This initiative has shipped the *same* defect more than once: a seam that every
hermetic test injected, and that ``main()`` therefore never wired -- the CLI's
``telemetry_fn`` was never hooked up; the sibling tree's ``_git_sha()`` returned
``""`` the same way; both suites were green. A test that calls
``_put_telemetry_ism_policy(client, prefix)`` with the client and prefix handed
in is a test of its own arguments -- it cannot fail when ``main()`` forgets to
call it at all.

So the tests in the final section drive **``main()`` itself**, patching only
``_build_client`` (the one true I/O boundary), and assert on what ``main()``
hands the ISM plugin: the policy id it derived, the retention window it rendered
from the env, and the ``rollover_alias`` it injected into the template.
``test_main_registers_the_ism_policy`` is the mutation guard: deleting the
``_put_telemetry_ism_policy(...)`` line from ``main()`` makes it FAIL (recorded
in the commit message).
"""

from __future__ import annotations

import json

import pytest
from opensearchpy.exceptions import ConflictError, RequestError

from project.ai.agent.checkpoint import bootstrap

DEFAULT_PREFIX = "malcolm_ai_telemetry"
DEFAULT_INDEX = "malcolm_ai_telemetry-000001"
DEFAULT_POLICY_ID = "malcolm_ai_telemetry_ism"
DEFAULT_RETENTION = "90d"

#: Every env var that steers the telemetry ISM path, so a test starts from a
#: known-clean slate rather than inheriting one from the ambient shell.
_ISM_ENV_VARS = (
    "AI_CHECKPOINT_INDEX_PREFIX",
    "AI_TRACES_INDEX_PREFIX",
    "AI_TELEMETRY_INDEX_PREFIX",
    "AI_TELEMETRY_RETENTION_DAYS",
)


# --------------------------------------------------------------------------
# Fakes
# --------------------------------------------------------------------------


def _conflict_error() -> ConflictError:
    """The 409 OpenSearch returns when a bare re-PUT of an existing policy
    omits seq_no/primary_term -- the normal second-bootstrap case."""
    return ConflictError(
        409,
        "version_conflict_engine_exception",
        {"error": {"type": "version_conflict_engine_exception", "reason": "exists"}},
    )


class _FakeIsm:
    """Records ISM policy PUTs + add-policy calls; models the re-PUT 409."""

    def __init__(self) -> None:
        self.policies: dict[str, dict] = {}
        self.put_policy_calls: list[tuple[str, dict]] = []
        self.add_policy_calls: list[tuple[str, str | None]] = []
        #: When set, the next ``put_policy`` raises it (unconditionally).
        self.put_raises: Exception | None = None

    def put_policy(self, policy, body=None, params=None, headers=None):  # noqa: ANN001
        self.put_policy_calls.append((policy, body))
        if self.put_raises is not None:
            raise self.put_raises
        if policy in self.policies:
            # ISM requires seq_no/primary_term to update; a bare re-PUT 409s.
            raise _conflict_error()
        self.policies[policy] = body
        return {"_id": policy, "acknowledged": True}

    def add_policy(self, index, body=None, params=None, headers=None):  # noqa: ANN001
        self.add_policy_calls.append((index, (body or {}).get("policy_id")))
        return {"failures": False, "updated_indices": 1}


class _FakeIndices:
    def __init__(self) -> None:
        self.templates: dict[str, dict] = {}
        self.indices: dict[str, dict] = {}
        self.create_calls: list[str] = []

    def put_index_template(self, name: str, body: dict) -> dict:
        self.templates[name] = body
        return {"acknowledged": True}

    def exists(self, index: str) -> bool:
        return index in self.indices

    def create(self, index: str, body: dict | None = None) -> dict:
        self.create_calls.append(index)
        self.indices[index] = body or {}
        return {"acknowledged": True}


class _FakePlugins:
    def __init__(self) -> None:
        self.index_management = _FakeIsm()


class _FakeClient:
    def __init__(self) -> None:
        self.indices = _FakeIndices()
        self.plugins = _FakePlugins()

    @property
    def ism(self) -> _FakeIsm:
        return self.plugins.index_management


@pytest.fixture
def client() -> _FakeClient:
    return _FakeClient()


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in _ISM_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


def _delete_min_age(policy_body: dict) -> str:
    """Pull the ``min_index_age`` off the transition into the delete state."""
    for state in policy_body["policy"]["states"]:
        for transition in state.get("transitions", []):
            if transition.get("state_name") == "delete":
                return transition["conditions"]["min_index_age"]
    raise AssertionError("no transition to 'delete' state in policy")


# --------------------------------------------------------------------------
# The shipped JSON artifact
# --------------------------------------------------------------------------


def test_ism_policy_path_points_at_the_shipped_file() -> None:
    assert bootstrap.TELEMETRY_ISM_POLICY_JSON_PATH.name == (
        "malcolm_ai_telemetry_ism_policy.json"
    )
    assert bootstrap.TELEMETRY_ISM_POLICY_JSON_PATH.is_file()


def test_ism_policy_json_is_a_rollover_then_delete_policy() -> None:
    """The artifact on disk is a valid, standalone-readable rollover->delete
    policy: a hot state that rolls the alias, and a delete state reached by a
    min_index_age transition. Guards against someone shipping a rollover-only
    (retain-forever) or delete-only (never-rolls) policy.
    """
    policy = json.loads(bootstrap.TELEMETRY_ISM_POLICY_JSON_PATH.read_text())["policy"]

    states = {s["name"]: s for s in policy["states"]}
    assert policy["default_state"] == "hot"
    assert "hot" in states and "delete" in states

    hot_actions = [a for a in states["hot"]["actions"]]
    assert any("rollover" in a for a in hot_actions), "hot state must roll the alias"
    assert any("delete" in a for a in states["delete"]["actions"])

    # The delete state is actually reachable from hot on an age condition.
    hot_transitions = states["hot"]["transitions"]
    assert any(t["state_name"] == "delete" for t in hot_transitions)


def test_ism_policy_json_carries_an_ism_template() -> None:
    """ism_template is what auto-attaches the policy to rolled -00000N indices."""
    policy = json.loads(bootstrap.TELEMETRY_ISM_POLICY_JSON_PATH.read_text())["policy"]
    assert policy["ism_template"], "ism_template must exist for auto-attach"
    assert policy["ism_template"][0]["index_patterns"] == ["malcolm_ai_telemetry-*"]


# --------------------------------------------------------------------------
# Env-tunable retention window
# --------------------------------------------------------------------------


def test_retention_defaults_to_90_days_when_env_unset(clean_env: None) -> None:
    assert bootstrap._telemetry_retention_days() == 90


def test_retention_honors_the_env_override(
    clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AI_TELEMETRY_RETENTION_DAYS", "30")
    assert bootstrap._telemetry_retention_days() == 30


def test_retention_default_sits_in_the_30_to_90_band(clean_env: None) -> None:
    assert 30 <= bootstrap._telemetry_retention_days() <= 90


def test_non_numeric_retention_fails_loud(
    clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A garbage override must raise, not silently retain forever (the precedent
    is ``int(os.environ.get(...))`` in routes.py, which also raises)."""
    monkeypatch.setenv("AI_TELEMETRY_RETENTION_DAYS", "forever")
    with pytest.raises(ValueError):
        bootstrap._telemetry_retention_days()


# --------------------------------------------------------------------------
# Policy rendering
# --------------------------------------------------------------------------


def test_render_writes_the_retention_onto_the_delete_transition() -> None:
    body = bootstrap._render_telemetry_ism_policy(DEFAULT_PREFIX, 45)
    assert _delete_min_age(body) == "45d"


def test_render_default_matches_the_baked_json_default() -> None:
    """Rendering at the default (90) reproduces the standalone JSON's value --
    the on-disk artifact and the code agree on the default."""
    body = bootstrap._render_telemetry_ism_policy(DEFAULT_PREFIX, 90)
    assert _delete_min_age(body) == DEFAULT_RETENTION


def test_render_rewrites_ism_template_patterns_from_the_prefix() -> None:
    """A smoke/test prefix must not attach its policy to production indices."""
    body = bootstrap._render_telemetry_ism_policy("smoke_telemetry", 90)
    patterns = [p for t in body["policy"]["ism_template"] for p in t["index_patterns"]]
    assert patterns == ["smoke_telemetry-*"]


def test_render_does_not_mutate_the_rollover_action() -> None:
    """Retention rendering touches only the delete transition, never the
    rollover thresholds (those stay the baked ~1d / ~10gb defaults)."""
    body = bootstrap._render_telemetry_ism_policy(DEFAULT_PREFIX, 30)
    hot = next(s for s in body["policy"]["states"] if s["name"] == "hot")
    rollover = next(a["rollover"] for a in hot["actions"] if "rollover" in a)
    assert rollover == {"min_index_age": "1d", "min_size": "10gb"}


# --------------------------------------------------------------------------
# _put_telemetry_ism_policy -- registration + attach + idempotency
# --------------------------------------------------------------------------


def test_put_ism_policy_registers_under_the_derived_id(
    client: _FakeClient, clean_env: None
) -> None:
    bootstrap._put_telemetry_ism_policy(client, DEFAULT_PREFIX)

    assert [pid for pid, _ in client.ism.put_policy_calls] == [DEFAULT_POLICY_ID]
    assert DEFAULT_POLICY_ID in client.ism.policies


def test_put_ism_policy_ships_the_env_derived_retention(
    client: _FakeClient, clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The env var must reach the *rendered body that is PUT*, not just the
    helper's local -- this is the seam that has silently no-op'd before."""
    monkeypatch.setenv("AI_TELEMETRY_RETENTION_DAYS", "30")

    bootstrap._put_telemetry_ism_policy(client, DEFAULT_PREFIX)

    (_, body) = client.ism.put_policy_calls[0]
    assert _delete_min_age(body) == "30d"


def test_put_ism_policy_defaults_retention_when_env_unset(
    client: _FakeClient, clean_env: None
) -> None:
    bootstrap._put_telemetry_ism_policy(client, DEFAULT_PREFIX)

    (_, body) = client.ism.put_policy_calls[0]
    assert _delete_min_age(body) == DEFAULT_RETENTION


def test_put_ism_policy_attaches_to_the_initial_index(
    client: _FakeClient, clean_env: None
) -> None:
    """ism_template only auto-applies to indices created *after* the policy;
    -000001 already exists by then, so it must be attached explicitly."""
    bootstrap._put_telemetry_ism_policy(client, DEFAULT_PREFIX)

    assert client.ism.add_policy_calls == [(DEFAULT_INDEX, DEFAULT_POLICY_ID)]


def test_put_ism_policy_honors_a_custom_prefix(
    client: _FakeClient, clean_env: None
) -> None:
    bootstrap._put_telemetry_ism_policy(client, "smoke_telemetry")

    assert [pid for pid, _ in client.ism.put_policy_calls] == ["smoke_telemetry_ism"]
    assert client.ism.add_policy_calls == [
        ("smoke_telemetry-000001", "smoke_telemetry_ism")
    ]
    (_, body) = client.ism.put_policy_calls[0]
    patterns = [p for t in body["policy"]["ism_template"] for p in t["index_patterns"]]
    assert patterns == ["smoke_telemetry-*"]


def test_put_ism_policy_is_idempotent_on_a_reput_409(
    client: _FakeClient, clean_env: None
) -> None:
    """A second bootstrap re-PUTs the same policy; ISM 409s (needs seq_no to
    update). That must be swallowed, exactly like the index helpers swallow
    already-exists."""
    bootstrap._put_telemetry_ism_policy(client, DEFAULT_PREFIX)

    bootstrap._put_telemetry_ism_policy(client, DEFAULT_PREFIX)  # must not raise

    assert [pid for pid, _ in client.ism.put_policy_calls] == [
        DEFAULT_POLICY_ID,
        DEFAULT_POLICY_ID,
    ]
    # The add-policy attach still runs on the second pass (idempotent by API).
    assert client.ism.add_policy_calls == [
        (DEFAULT_INDEX, DEFAULT_POLICY_ID),
        (DEFAULT_INDEX, DEFAULT_POLICY_ID),
    ]


def test_put_ism_policy_reraises_a_non_conflict_error(
    client: _FakeClient, clean_env: None
) -> None:
    """Only 409/already-exists is benign. A 400 for any other reason -- e.g. a
    malformed policy body -- must stay loud, not be mistaken for idempotency."""
    client.ism.put_raises = RequestError(
        400,
        "mapper_parsing_exception",
        {"error": {"type": "mapper_parsing_exception", "reason": "bad"}},
    )

    with pytest.raises(RequestError):
        bootstrap._put_telemetry_ism_policy(client, DEFAULT_PREFIX)


# --------------------------------------------------------------------------
# rollover_alias template injection (the setting the rollover ACTION reads)
# --------------------------------------------------------------------------


def test_template_put_injects_the_rollover_alias_setting(
    client: _FakeClient,
) -> None:
    """The rollover action fails with 'Missing rollover_alias index setting'
    unless every index in the series carries it. Injecting it into the TEMPLATE
    (not just -000001) is what makes rolled -00000N indices carry it too."""
    bootstrap._put_telemetry_template(client, DEFAULT_PREFIX)

    settings = client.indices.templates[DEFAULT_PREFIX]["template"]["settings"]
    assert settings[bootstrap.TELEMETRY_ROLLOVER_ALIAS_SETTING] == DEFAULT_PREFIX


def test_rollover_alias_matches_the_bare_write_alias_not_the_index() -> None:
    """The rollover_alias must name the write alias (bare prefix), not the
    numbered index -- else rollover rolls the wrong (or no) alias."""
    c = _FakeClient()
    bootstrap._put_telemetry_template(c, DEFAULT_PREFIX)
    alias = c.indices.templates[DEFAULT_PREFIX]["template"]["settings"][
        bootstrap.TELEMETRY_ROLLOVER_ALIAS_SETTING
    ]
    assert alias == DEFAULT_PREFIX
    assert not alias.endswith("-000001")


# --------------------------------------------------------------------------
# main() wiring -- patches ONLY _build_client. Everything else is real main().
# --------------------------------------------------------------------------


@pytest.fixture
def wired_main(monkeypatch: pytest.MonkeyPatch, client: _FakeClient) -> _FakeClient:
    monkeypatch.setattr(
        bootstrap, "_build_client", lambda: (client, "https://opensearch:9200")
    )
    return client


def test_main_registers_the_ism_policy(
    wired_main: _FakeClient, clean_env: None
) -> None:
    """MUTATION-VERIFIED: deleting ``_put_telemetry_ism_policy(...)`` from
    main() fails this test.

    main() is handed no policy, no id and no retention -- it must resolve all
    three itself, register the policy AND attach it to the initial index.
    """
    rc = bootstrap.main()

    assert rc == 0
    assert DEFAULT_POLICY_ID in wired_main.ism.policies
    assert wired_main.ism.add_policy_calls == [(DEFAULT_INDEX, DEFAULT_POLICY_ID)]


def test_main_renders_default_retention_into_the_policy(
    wired_main: _FakeClient, clean_env: None
) -> None:
    """The default must live in ``main()``'s path, not only in a test's env."""
    assert bootstrap.main() == 0

    body = wired_main.ism.policies[DEFAULT_POLICY_ID]
    assert _delete_min_age(body) == DEFAULT_RETENTION


def test_main_renders_the_env_retention_override_into_the_policy(
    wired_main: _FakeClient, clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The env override must survive the whole main() path to the PUT body."""
    monkeypatch.setenv("AI_TELEMETRY_RETENTION_DAYS", "30")

    assert bootstrap.main() == 0

    body = wired_main.ism.policies[DEFAULT_POLICY_ID]
    assert _delete_min_age(body) == "30d"


def test_main_honors_the_telemetry_prefix_for_the_policy(
    wired_main: _FakeClient, clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A custom prefix must steer BOTH the policy id and its ism_template."""
    monkeypatch.setenv("AI_TELEMETRY_INDEX_PREFIX", "custom_telemetry")

    assert bootstrap.main() == 0

    assert "custom_telemetry_ism" in wired_main.ism.policies
    assert wired_main.ism.add_policy_calls == [
        ("custom_telemetry-000001", "custom_telemetry_ism")
    ]
    assert DEFAULT_POLICY_ID not in wired_main.ism.policies


def test_main_injects_rollover_alias_into_the_telemetry_template(
    wired_main: _FakeClient, clean_env: None
) -> None:
    """The rollover_alias setting must reach the template main() actually PUTs."""
    assert bootstrap.main() == 0

    settings = wired_main.indices.templates[DEFAULT_PREFIX]["template"]["settings"]
    assert settings[bootstrap.TELEMETRY_ROLLOVER_ALIAS_SETTING] == DEFAULT_PREFIX


def test_main_is_idempotent_end_to_end(
    wired_main: _FakeClient, clean_env: None
) -> None:
    """Two bootstraps against one cluster: the second re-PUTs (409, swallowed)
    and re-attaches, and main() still returns 0."""
    assert bootstrap.main() == 0
    assert bootstrap.main() == 0

    assert DEFAULT_POLICY_ID in wired_main.ism.policies
    assert [pid for pid, _ in wired_main.ism.put_policy_calls] == [
        DEFAULT_POLICY_ID,
        DEFAULT_POLICY_ID,
    ]

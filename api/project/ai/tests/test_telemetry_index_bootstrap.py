"""Hermetic tests for the telemetry index bootstrap + write alias (M3-I1-02).

No live cluster, no network: a fake OpenSearch client records what bootstrap
hands it, and the assertions are about *that*. What ships to a real cluster is
exactly the calls recorded here.

Why the ``main()`` tests at the bottom exist
--------------------------------------------
This initiative has now shipped the *same* defect twice: a seam that every
hermetic test injected, and that ``main()`` therefore never wired. The CLI's
``telemetry_fn`` was never hooked up and the only live path silently emitted
half-empty rows; the sibling tree's ``_git_sha()`` returned ``""`` the same
way. Both suites were green. A test that calls ``_ensure_telemetry_index(...)``
with the client, the prefix and the alias all handed in is a test of its own
arguments -- it cannot fail when ``main()`` forgets to call it at all.

So the tests in the final section drive **``main()`` itself**, patching only
``_build_client`` (the one true I/O boundary), and assert on what ``main()``
hands the callee: the prefix it resolved, the template it registered and the
alias it created. Each was mutation-verified by deleting the corresponding
wiring line from ``main()`` and confirming a FAIL. See the module's commit
message for the recorded results.

Scope note: the end-to-end drain round-trip and the mapping-vs-contract
assertion belong to ``M3-I1-05``; the field contract itself is pinned by
``test_telemetry_index_template.py`` (M3-I1-01). Neither is duplicated here.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from opensearchpy.exceptions import RequestError

from project.ai.agent.checkpoint import bootstrap

#: The resolved OQ-003 name. Underscores, not hyphens.
DEFAULT_PREFIX = "malcolm_ai_telemetry"
DEFAULT_INDEX = "malcolm_ai_telemetry-000001"

#: Every env var ``main()`` reads, so a test can guarantee a clean slate rather
#: than inherit one from the ambient shell.
_BOOTSTRAP_ENV_VARS = (
    "AI_CHECKPOINT_INDEX_PREFIX",
    "AI_TRACES_INDEX_PREFIX",
    "AI_TELEMETRY_INDEX_PREFIX",
)


def _already_exists_error() -> RequestError:
    """The exact exception OpenSearch raises when two bootstraps race."""
    return RequestError(
        400,
        "resource_already_exists_exception",
        {"error": {"type": "resource_already_exists_exception", "reason": "exists"}},
    )


class _FakeIndices:
    """Records template PUTs and index creations; models already-exists races."""

    def __init__(self) -> None:
        self.templates: dict[str, dict] = {}
        self.indices: dict[str, dict] = {}
        self.put_template_calls: list[str] = []
        self.create_calls: list[str] = []
        #: Index names for which the next ``create`` raises already-exists,
        #: simulating a concurrent bootstrap winning the race between our
        #: ``exists`` check and our ``create``.
        self.race_on: set[str] = set()

    def put_index_template(self, name: str, body: dict) -> dict:
        self.put_template_calls.append(name)
        self.templates[name] = body  # a PUT upserts, exactly as OpenSearch does
        return {"acknowledged": True}

    def exists(self, index: str) -> bool:
        return index in self.indices

    def create(self, index: str, body: dict | None = None) -> dict:
        self.create_calls.append(index)
        if index in self.race_on:
            raise _already_exists_error()
        if index in self.indices:
            raise _already_exists_error()
        self.indices[index] = body or {}
        return {"acknowledged": True}

    # --- read helpers the assertions use --------------------------------

    def aliases_of(self, index: str) -> dict:
        return self.indices[index].get("aliases", {})


class _FakeIndexManagement:
    """Records ISM policy PUTs + add-policy calls (M3-I2-02 wires this in main()).

    Added when M3-I2-02 taught ``main()`` to register the rollover->delete ISM
    policy: a real OpenSearch client always exposes
    ``client.plugins.index_management``, so the ``main()`` tests below -- which
    inject this fake at the ``_build_client`` seam -- need the same surface or
    ``main()`` would ``AttributeError`` and return 1. The ISM *behaviour* is
    asserted in ``test_telemetry_ism_policy.py``; here it only needs to not blow
    up the pre-existing wiring assertions.
    """

    def __init__(self) -> None:
        self.policies: dict[str, dict] = {}
        self.put_policy_calls: list[str] = []
        self.add_policy_calls: list[tuple[str, str | None]] = []

    def put_policy(self, policy, body=None, params=None, headers=None):  # noqa: ANN001
        self.put_policy_calls.append(policy)
        self.policies[policy] = body
        return {"acknowledged": True}

    def add_policy(self, index, body=None, params=None, headers=None):  # noqa: ANN001
        self.add_policy_calls.append((index, (body or {}).get("policy_id")))
        return {"failures": False, "updated_indices": 1}


class _FakePlugins:
    def __init__(self) -> None:
        self.index_management = _FakeIndexManagement()


class _FakeClient:
    def __init__(self) -> None:
        self.indices = _FakeIndices()
        self.plugins = _FakePlugins()


@pytest.fixture
def client() -> _FakeClient:
    return _FakeClient()


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unset every prefix env var so 'default' tests test the default."""
    for var in _BOOTSTRAP_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


# --------------------------------------------------------------------------
# Template registration
# --------------------------------------------------------------------------


def test_put_telemetry_template_registers_under_the_prefix(client: _FakeClient) -> None:
    bootstrap._put_telemetry_template(client, DEFAULT_PREFIX)

    assert client.indices.put_template_calls == [DEFAULT_PREFIX]
    assert client.indices.templates[DEFAULT_PREFIX]["index_patterns"] == [
        "malcolm_ai_telemetry-*"
    ]


def test_put_telemetry_template_ships_the_m3_i1_01_artifact(client: _FakeClient) -> None:
    """The body PUT is the template M3-I1-01 shipped, not an inlined copy.

    Pins the two properties the rest of M3 is built on: ``dynamic:strict`` (an
    unmapped column must be a loud failure) and ``mapping_version``, which
    M3-I2-02's ISM policy and M3-I1-05's contract check both key on.
    """
    bootstrap._put_telemetry_template(client, DEFAULT_PREFIX)
    body = client.indices.templates[DEFAULT_PREFIX]

    on_disk = json.loads(bootstrap.TELEMETRY_TEMPLATE_JSON_PATH.read_text())
    assert body["priority"] == on_disk["priority"] == 200
    assert body["template"]["mappings"]["dynamic"] == "strict"
    assert body["template"]["mappings"]["_meta"]["mapping_version"] == 1


def test_put_telemetry_template_rewrites_patterns_for_a_custom_prefix(
    client: _FakeClient,
) -> None:
    """A smoke/test prefix must not register a template matching production."""
    bootstrap._put_telemetry_template(client, "smoke_telemetry")

    assert client.indices.templates["smoke_telemetry"]["index_patterns"] == [
        "smoke_telemetry-*"
    ]


def test_put_telemetry_template_is_idempotent(client: _FakeClient) -> None:
    """Registering twice upserts to the same body -- no error, no duplicate."""
    bootstrap._put_telemetry_template(client, DEFAULT_PREFIX)
    first = json.loads(json.dumps(client.indices.templates[DEFAULT_PREFIX]))

    bootstrap._put_telemetry_template(client, DEFAULT_PREFIX)

    assert client.indices.put_template_calls == [DEFAULT_PREFIX, DEFAULT_PREFIX]
    assert len(client.indices.templates) == 1
    assert client.indices.templates[DEFAULT_PREFIX] == first


def test_telemetry_template_path_points_at_the_shipped_file() -> None:
    assert bootstrap.TELEMETRY_TEMPLATE_JSON_PATH.name == (
        "malcolm_ai_telemetry_index_template.json"
    )
    assert bootstrap.TELEMETRY_TEMPLATE_JSON_PATH.is_file()


# --------------------------------------------------------------------------
# Concrete index + rollover write alias
# --------------------------------------------------------------------------


def test_ensure_telemetry_index_creates_000001(client: _FakeClient) -> None:
    bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)

    assert client.indices.create_calls == [DEFAULT_INDEX]
    assert DEFAULT_INDEX in client.indices.indices


def test_ensure_telemetry_index_creates_the_write_alias(client: _FakeClient) -> None:
    """The alias is the whole point: producers address ``{prefix}``, and
    M3-I2-02's ISM rollover policy attaches to it. ``is_write_index: true`` is
    what makes the alias writable and what lets rollover repoint it later.
    """
    bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)

    aliases = client.indices.aliases_of(DEFAULT_INDEX)
    assert aliases == {DEFAULT_PREFIX: {"is_write_index": True}}


def test_write_alias_is_the_bare_prefix_not_the_numbered_index(
    client: _FakeClient,
) -> None:
    """Guards the off-by-one that would make the alias equal its own index."""
    bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)

    (alias_name,) = client.indices.aliases_of(DEFAULT_INDEX)
    assert alias_name == DEFAULT_PREFIX
    assert alias_name != DEFAULT_INDEX
    assert not alias_name.endswith("-000001")


def test_ensure_telemetry_index_honors_a_custom_prefix(client: _FakeClient) -> None:
    bootstrap._ensure_telemetry_index(client, "smoke_telemetry")

    assert "smoke_telemetry-000001" in client.indices.indices
    assert client.indices.aliases_of("smoke_telemetry-000001") == {
        "smoke_telemetry": {"is_write_index": True}
    }


def test_ensure_telemetry_index_is_a_noop_when_the_index_exists(
    client: _FakeClient,
) -> None:
    bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)
    assert client.indices.create_calls == [DEFAULT_INDEX]

    bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)

    # Second call short-circuits on the exists check -- no second create.
    assert client.indices.create_calls == [DEFAULT_INDEX]


def test_ensure_telemetry_index_tolerates_a_concurrent_create_race(
    client: _FakeClient,
) -> None:
    """``exists`` says no, then a rival bootstrap wins before our ``create``.

    ``resource_already_exists_exception`` must be swallowed, not raised: two
    API containers starting together is the normal case, not an error.
    """
    client.indices.race_on.add(DEFAULT_INDEX)

    bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)  # must not raise

    assert client.indices.create_calls == [DEFAULT_INDEX]


def test_ensure_telemetry_index_reraises_unrelated_request_errors(
    client: _FakeClient,
) -> None:
    """Only already-exists is benign. A 400 for any other reason -- e.g. the
    strict mapping rejecting the template -- must stay loud.
    """

    def _boom(index: str, body: dict | None = None) -> dict:
        raise RequestError(
            400,
            "invalid_index_name_exception",
            {"error": {"type": "invalid_index_name_exception", "reason": "bad"}},
        )

    client.indices.create = _boom  # type: ignore[method-assign]

    with pytest.raises(RequestError):
        bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)


def test_telemetry_index_is_independent_of_checkpoint_and_traces(
    client: _FakeClient,
) -> None:
    """P5.1: a NET-NEW third index that extends neither sibling."""
    bootstrap._ensure_telemetry_index(client, DEFAULT_PREFIX)
    bootstrap._ensure_traces_index(client, "malcolm_ai_traces")
    bootstrap._ensure_index(client, "malcolm_ai_checkpoints")

    assert set(client.indices.indices) == {
        DEFAULT_INDEX,
        "malcolm_ai_traces-000001",
        "malcolm_ai_checkpoints-000001",
    }
    # Only the telemetry index carries a write alias; the siblings are
    # addressed by their concrete names and must not have grown one.
    assert client.indices.aliases_of("malcolm_ai_traces-000001") == {}
    assert client.indices.aliases_of("malcolm_ai_checkpoints-000001") == {}


# --------------------------------------------------------------------------
# main() wiring -- the tests that would have caught the telemetry_fn defect
#
# These patch ONLY _build_client. Everything else is the real main().
# --------------------------------------------------------------------------


@pytest.fixture
def wired_main(monkeypatch: pytest.MonkeyPatch, client: _FakeClient) -> _FakeClient:
    """Run the real ``main()`` against a fake client at the I/O boundary."""
    monkeypatch.setattr(
        bootstrap, "_build_client", lambda: (client, "https://opensearch:9200")
    )
    return client


def test_main_wires_the_telemetry_path(wired_main: _FakeClient, clean_env: None) -> None:
    """MUTATION-VERIFIED: deleting ``_ensure_telemetry_index(...)`` from main()
    fails this test; deleting ``_put_telemetry_template(...)`` fails it too.

    This is the test the CLI's ``telemetry_fn`` never had. It injects no
    prefix, no template and no alias -- ``main()`` must resolve all three
    itself, or nothing here passes.
    """
    rc = bootstrap.main()

    assert rc == 0
    # main() registered the telemetry template...
    assert DEFAULT_PREFIX in wired_main.indices.templates
    assert wired_main.indices.templates[DEFAULT_PREFIX]["index_patterns"] == [
        "malcolm_ai_telemetry-*"
    ]
    # ...and created the concrete index behind its write alias.
    assert DEFAULT_INDEX in wired_main.indices.indices
    assert wired_main.indices.aliases_of(DEFAULT_INDEX) == {
        DEFAULT_PREFIX: {"is_write_index": True}
    }


def test_main_defaults_the_telemetry_prefix_when_env_is_unset(
    wired_main: _FakeClient, clean_env: None
) -> None:
    """The default must live in ``main()``, not only in the test's env setup."""
    assert bootstrap.main() == 0

    assert wired_main.indices.create_calls == [
        "malcolm_ai_checkpoints-000001",
        "malcolm_ai_traces-000001",
        DEFAULT_INDEX,
    ]


def test_main_honors_ai_telemetry_index_prefix(
    wired_main: _FakeClient, clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The env var must reach the callee -- both the index AND its alias."""
    monkeypatch.setenv("AI_TELEMETRY_INDEX_PREFIX", "custom_telemetry")

    assert bootstrap.main() == 0

    assert "custom_telemetry-000001" in wired_main.indices.indices
    assert wired_main.indices.aliases_of("custom_telemetry-000001") == {
        "custom_telemetry": {"is_write_index": True}
    }
    assert wired_main.indices.templates["custom_telemetry"]["index_patterns"] == [
        "custom_telemetry-*"
    ]
    # The default name must be entirely absent when overridden.
    assert DEFAULT_INDEX not in wired_main.indices.indices
    assert DEFAULT_PREFIX not in wired_main.indices.templates


def test_main_telemetry_prefix_is_independent_of_its_siblings(
    wired_main: _FakeClient, clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Three env vars, three prefixes: overriding one must not move another.

    Guards the copy-paste bug where the third helper is wired to the second's
    variable -- which would still pass every default-valued test.
    """
    monkeypatch.setenv("AI_CHECKPOINT_INDEX_PREFIX", "cp")
    monkeypatch.setenv("AI_TRACES_INDEX_PREFIX", "tr")
    monkeypatch.setenv("AI_TELEMETRY_INDEX_PREFIX", "tm")

    assert bootstrap.main() == 0

    assert set(wired_main.indices.templates) == {"cp", "tr", "tm"}
    assert set(wired_main.indices.indices) == {"cp-000001", "tr-000001", "tm-000001"}
    assert wired_main.indices.aliases_of("tm-000001") == {"tm": {"is_write_index": True}}


def test_main_is_idempotent_end_to_end(wired_main: _FakeClient, clean_env: None) -> None:
    """Two bootstraps against one cluster: the second creates nothing new."""
    assert bootstrap.main() == 0
    first_creates = list(wired_main.indices.create_calls)

    assert bootstrap.main() == 0

    assert wired_main.indices.create_calls == first_creates
    assert DEFAULT_INDEX in wired_main.indices.indices


def test_main_tolerates_a_telemetry_create_race(
    wired_main: _FakeClient, clean_env: None
) -> None:
    """A rival bootstrap winning the telemetry race must not fail the run."""
    wired_main.indices.race_on.add(DEFAULT_INDEX)

    assert bootstrap.main() == 0

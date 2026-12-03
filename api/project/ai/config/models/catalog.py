"""Model catalog — auto-discovers model definitions from *.yml files.

Each *.yml file in this directory defines one model endpoint: provider,
connection details, model name, timeout, max tokens.

Optional fields (absent == not declared; a card that omits them loads exactly
as it did before the field existed):
  optional, fallback_chain, quant_tier, params_B, size_GB.

Card loading is offline by contract — it reads YAML and resolves env vars, and
never calls a model server. `quant_tier`/`params_B`/`size_GB` are STATIC values
on the card; see `project.ai.tests.quant_metadata` for the live `/api/show` +
`/api/tags` tool that sources them for a human to paste in.

Environment variable interpolation:
  Values like ${OLLAMA_URL:-http://ollama:11434} are resolved at load time.
  ${VAR} uses the env var (empty string if unset).
  ${VAR:-default} uses the env var or the default if unset/empty.
"""

import glob
import logging
import math
import os
import re

import yaml

from ..loader import resolve_env_recursive

logger = logging.getLogger(__name__)

_YAML_DIR = os.path.dirname(__file__)

# Sentinel for "key not present" — distinguishes from key present with value None.
_MISSING = object()

# Allowed values for the langchain_provider field. `None` is allowed and means
# "this card is reachable only via any-llm, not via a native LangChain provider".
ALLOWED_LANGCHAIN_PROVIDERS = (
    'langchain_ollama',
    'langchain_anthropic',
    'langchain_openai',
    None,
)

# M2-I2-02 (prop-grounding-0709/P4.2): the quantization tiers a card's
# ``quant_tier`` may declare. Deliberately a CLOSED set: the point of
# validating membership is to catch format/case typos (``q4_k_m``, ``Q4_K_M``)
# that would silently fail to join with ``benchmark_report.quant_of``, which
# matches tier strings exactly. Adding a legitimately new tier is a one-line
# change here — loud and deliberate, which is the intent.
#
# ``benchmark_report.QUANT_ORDER`` (the report's x-axis ordinal) must stay a
# SUBSET of this set; ``test_quant_metadata.py`` pins that relationship so the
# two vocabularies cannot drift apart silently.
ALLOWED_QUANT_TIERS = (
    'q2_K',
    'q3_K_S', 'q3_K_M', 'q3_K_L',
    'q4_0', 'q4_1', 'q4_K_S', 'q4_K_M',
    'q5_0', 'q5_1', 'q5_K_S', 'q5_K_M',
    'q6_K',
    'q8_0',
    'fp16',
    'f32',
)

# A tag's parameter-count segment, e.g. the ``14b`` of ``phi4:14b-q4_K_M`` or
# the ``0.5b`` of ``qwen2.5:0.5b``.
_PARAMS_SEGMENT_RE = re.compile(r'^(\d+(?:\.\d+)?)b$', re.IGNORECASE)


def quant_tier_from_tag(tag):
    """Derive a card's quant tier from its Ollama tag. Pure — never networks.

    ``phi4:14b-q4_K_M`` -> ``'q4_K_M'``; ``mistral:7b-instruct-v0.3-q5_K_M``
    -> ``'q5_K_M'``; ``llama3.2:3b`` -> ``None``.

    Returns ``None`` rather than guessing when the tag carries no recognized
    tier suffix. An un-suffixed Ollama tag resolves to that model's default
    quant (usually q4_K_M) server-side, but the *tag* does not say so, and
    inferring it here would put an unverified number on a customer-facing
    axis. Match is exact and case-sensitive against
    :data:`ALLOWED_QUANT_TIERS`, so a typo yields ``None``, never a wrong tier.
    """
    if not isinstance(tag, str) or not tag:
        return None
    _, _, variant = tag.partition(':')
    if not variant:
        return None
    segment = variant.rsplit('-', 1)[-1]
    return segment if segment in ALLOWED_QUANT_TIERS else None


def params_B_from_tag(tag):
    """Derive the ADVERTISED parameter count (billions) from an Ollama tag.

    ``phi4:14b-q4_K_M`` -> ``14.0``; ``qwen2.5:0.5b`` -> ``0.5``;
    ``llama3.1:8b-instruct-q4_K_M`` -> ``8.0``. Returns ``None`` when no
    parameter segment is present. Pure — never networks.

    This is the tag's *advertised* figure (the canonical "phi4 is a 14B
    model" name), NOT the exact weight count. ``/api/show`` reports the exact
    value (``model_info['general.parameter_count']``, e.g. 14.7B for phi4);
    see ``project.ai.tests.quant_metadata`` to source that live.
    """
    if not isinstance(tag, str) or not tag:
        return None
    _, _, variant = tag.partition(':')
    if not variant:
        return None
    for segment in variant.split('-'):
        match = _PARAMS_SEGMENT_RE.match(segment)
        if match:
            return float(match.group(1))
    return None


class ModelDef:
    """A loaded model definition."""

    # NOTE (cross-initiative, binding): this tuple is EXTENDED additively, never
    # restructured or reordered. prop-dspy-route-0709 M2/P3.1 will append
    # `temperature`/`seed` here in the same shape. New fields go on the END so
    # every existing entry keeps its position. Agreed 2026-07-16 with that
    # session; prop-grounding-0709/M2-I2-02 landed the quant fields first.
    __slots__ = ('name', 'description', 'provider', 'langchain_provider',
                 'connection', 'model', 'max_tokens', 'structured_output',
                 'optional', 'fallback_chain', 'raw',
                 # M2-I2-02: additive, optional quant metadata (P4.2).
                 'quant_tier', 'params_B', 'size_GB')

    def __init__(self, data):
        self.raw = data
        self.name = data.get('name', 'unnamed')
        self.description = data.get('description', '')
        self.provider = data.get('provider', 'ollama')
        self.langchain_provider = data.get('langchain_provider')
        self.connection = data.get('connection', {})
        self.model = data.get('model', '')
        self.max_tokens = int(data.get('max_tokens', 512))
        self.structured_output = data.get('structured_output', 'json')
        self.optional = data.get('optional', False)
        # M2-I2-04: defensive-routing fallback chain (ADR-007). Optional list
        # of model IDs to try in order when this card's structured-output
        # invocation fails. Loader validates every ID against the catalog at
        # discovery time (see ``_validate_fallback_chain``).
        raw_chain = data.get('fallback_chain')
        if raw_chain is None:
            self.fallback_chain = []
        else:
            self.fallback_chain = list(raw_chain)
        # M2-I2-02: additive, optional quant metadata (prop-grounding-0709/P4.2).
        # All three default to None — a card that omits them loads exactly as it
        # did before these fields existed, which is the whole point.
        #
        # These are STATIC card values. Loading a card NEVER touches the network:
        # `quant_tier`/`params_B` are derivable offline from the Ollama tag (see
        # `quant_tier_from_tag` / `params_B_from_tag`), and `size_GB` — the real
        # on-disk/VRAM footprint — is sourced live via
        # `project.ai.tests.quant_metadata` and pasted in by a human.
        #
        # Values are validated by `ModelCatalog._validate_quant_metadata` BEFORE
        # this constructor runs (mirroring `_validate_langchain_provider`), so a
        # bad value fails loudly with its file path rather than reaching a
        # customer-facing matrix.
        self.quant_tier = data.get('quant_tier')
        raw_params = data.get('params_B')
        self.params_B = None if raw_params is None else float(raw_params)
        raw_size = data.get('size_GB')
        self.size_GB = None if raw_size is None else float(raw_size)

    @property
    def url(self):
        return self.connection.get('url', '')

    @property
    def api_key(self):
        """Resolve API key: either a direct value or read from an env var name."""
        key_env = self.connection.get('api_key_env')
        if key_env:
            return os.environ.get(key_env, '')
        return self.connection.get('api_key', '')

    @property
    def timeout(self):
        try:
            return int(self.connection.get('timeout', 30))
        except (ValueError, TypeError):
            return 30

    def is_available(self):
        """Check if this model has enough config to attempt a call."""
        if self.provider == 'ollama':
            return bool(self.url and self.model)
        if self.provider in ('openai_compatible', 'vllm'):
            return bool(self.url and self.api_key and self.model)
        if self.provider == 'anthropic':
            return bool(self.api_key and self.model)
        return False

    def __repr__(self):
        return f"ModelDef(name={self.name!r}, provider={self.provider!r}, model={self.model!r})"


class ModelCatalog:
    """Auto-discovers model definitions from *.yml files in the models directory."""

    def __init__(self, default_model='llama-3_2-3b', directory=None):
        self._models = {}
        self._default_model = default_model
        self._discover(directory or _YAML_DIR)
        # M2-I2-04: cross-card validation. Must happen after all cards have
        # been loaded so chain entries can reference any card discovered in
        # the same pass.
        self._validate_fallback_chains()

    def _discover(self, directory):
        # Track origin path per model name so cross-card validation errors
        # can point back to the offending YAML file.
        self._model_paths = {}
        for path in sorted(glob.glob(os.path.join(directory, '*.yml'))):
            try:
                with open(path, 'r') as f:
                    raw = yaml.safe_load(f) or {}
            except Exception:
                logger.exception("Failed to load model file: %s", path)
                continue
            if 'name' not in raw:
                continue
            self._validate_langchain_provider(raw, path)
            self._validate_quant_metadata(raw, path)
            resolved = resolve_env_recursive(raw)
            model_def = ModelDef(resolved)
            self._models[model_def.name] = model_def
            self._model_paths[model_def.name] = path
            logger.debug("Loaded model: %s (%s)", model_def.name, path)

    def _validate_fallback_chains(self):
        """Validate every model's ``fallback_chain`` entries against the catalog.

        Runs once after ``_discover`` completes (so forward-references are
        legal). For each card with a non-empty chain, every entry must be a
        known model ID and must not be the card itself (a card may not
        directly fallback to itself; longer cycles are not detected here —
        the runtime cap in ``agent/safety._invoke_with_fallback_chain``
        bounds chain walks at 5 attempts regardless).

        Raises ``ValueError`` on the first unknown / self-referential entry.
        """
        known_ids = set(self._models.keys())
        for name, model_def in self._models.items():
            chain = model_def.fallback_chain
            if not chain:
                continue
            path = self._model_paths.get(name, '<unknown>')
            for entry in chain:
                if not isinstance(entry, str) or not entry:
                    raise ValueError(
                        f"Model card {path!r} has invalid fallback_chain "
                        f"entry {entry!r}; entries must be non-empty model "
                        f"ID strings."
                    )
                if entry == name:
                    raise ValueError(
                        f"Model card {path!r} fallback_chain contains "
                        f"self-reference {entry!r}; a card may not fallback "
                        f"to itself."
                    )
                if entry not in known_ids:
                    raise ValueError(
                        f"Model card {path!r} fallback_chain references "
                        f"unknown model ID {entry!r}; known IDs: "
                        f"{sorted(known_ids)!r}"
                    )

    @staticmethod
    def _validate_quant_metadata(raw, path):
        """Validate a card's optional quant metadata BEFORE ``ModelDef`` is built.

        All three fields are optional and additive — absent or explicitly null
        is always legal and means "not declared". But a field that IS declared
        must be well-formed, because these values land on a customer-facing
        fitness matrix: a silently-wrong ``size_GB`` in a whitepaper is far
        worse than a card that refuses to load.

        Rejects, with the offending file path:
          * ``quant_tier`` not in :data:`ALLOWED_QUANT_TIERS` (catches the
            case/format typos that would break the ``quant_of`` join)
          * ``params_B`` / ``size_GB`` that are not real numbers, or are
            bools (``isinstance(True, int)`` is a genuine trap), or are
            non-positive, or are NaN/inf.

        Runs against the RAW dict, pre-env-interpolation, exactly like
        ``_validate_langchain_provider``. ``resolve_env_recursive`` passes
        non-strings through untouched, so a numeric literal stays numeric; a
        ``${VAR}`` reference would arrive here as a str and be rejected —
        correct, since quant metadata is a static physical fact about the
        weights, not a deployment-dependent value.
        """
        tier = raw.get('quant_tier', _MISSING)
        if tier is not _MISSING and tier is not None:
            if not isinstance(tier, str) or tier not in ALLOWED_QUANT_TIERS:
                raise ValueError(
                    f"Model card {path!r} has invalid 'quant_tier' value "
                    f"{tier!r}. Allowed tiers: {list(ALLOWED_QUANT_TIERS)!r}. "
                    f"Note the match is case-sensitive ('q4_K_M', not 'Q4_K_M')."
                )

        for field in ('params_B', 'size_GB'):
            value = raw.get(field, _MISSING)
            if value is _MISSING or value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(
                    f"Model card {path!r} has invalid {field!r} value "
                    f"{value!r} of type {type(value).__name__}; expected a "
                    f"positive number (e.g. {field}: 14.0)."
                )
            if not math.isfinite(value) or value <= 0:
                raise ValueError(
                    f"Model card {path!r} has invalid {field!r} value "
                    f"{value!r}; expected a finite positive number."
                )

    @staticmethod
    def _validate_langchain_provider(raw, path):
        """Require explicit langchain_provider on every model card.

        The key MUST be present in the YAML; null is an allowed value
        ("any-llm-only") but a missing key is rejected at load time. The loader
        never infers from `provider:` — every card declares the value explicitly.
        Raises ValueError with the offending file path on missing or invalid value.
        """
        value = raw.get('langchain_provider', _MISSING)
        if value is _MISSING:
            raise ValueError(
                f"Model card {path!r} is missing required field 'langchain_provider'. "
                f"Every card must declare this explicitly; allowed values: "
                f"langchain_ollama, langchain_anthropic, langchain_openai, or null."
            )
        if value not in ALLOWED_LANGCHAIN_PROVIDERS:
            raise ValueError(
                f"Model card {path!r} has invalid 'langchain_provider' value "
                f"{value!r}. Allowed values: langchain_ollama, langchain_anthropic, "
                f"langchain_openai, or null."
            )

    def get(self, name):
        return self._models.get(name)

    def get_available(self, name):
        model = self._models.get(name)
        if model and model.is_available():
            return model
        return None

    def all_models(self):
        return dict(self._models)

    def available_models(self):
        return {k: v for k, v in self._models.items() if v.is_available()}

    @property
    def default_model(self):
        return self._default_model

    def summary(self):
        result = {}
        for name, model in self._models.items():
            result[name] = {
                'provider': model.provider,
                'model': model.model,
                'available': model.is_available(),
                'optional': model.optional,
            }
        return result

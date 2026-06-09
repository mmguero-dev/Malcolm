"""Model catalog — auto-discovers model definitions from *.yml files.

Each *.yml file in this directory defines one model endpoint: provider,
connection details, model name, timeout, max tokens.

Environment variable interpolation:
  Values like ${OLLAMA_URL:-http://ollama:11434} are resolved at load time.
  ${VAR} uses the env var (empty string if unset).
  ${VAR:-default} uses the env var or the default if unset/empty.
"""

import glob
import logging
import os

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


class ModelDef:
    """A loaded model definition."""

    __slots__ = ('name', 'description', 'provider', 'langchain_provider',
                 'connection', 'model', 'max_tokens', 'structured_output',
                 'optional', 'fallback_chain', 'raw')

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

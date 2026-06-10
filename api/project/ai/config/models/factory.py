"""LangChain ``BaseChatModel`` construction from :class:`ModelCatalog` cards.

Promoted out of ``api/project/ai/tests/benchmark_models.py`` so production
graph entrypoints (`routes._get_confirm_graph`, MCP server, future workers)
can resolve a model card to a runnable LangChain chat model without pulling
the benchmark module — keeping the catalog (pure-data) separate from the
factory (LangChain-binding) so tests that don't need a real provider stay
import-light.

Provider routing follows the card's ``langchain_provider`` field. Only the
three providers the safety branches know how to use are supported:

* ``langchain_ollama``    -> ``ChatOllama``
* ``langchain_anthropic`` -> ``ChatAnthropic``
* ``langchain_openai``    -> ``ChatOpenAI`` (vllm / litellm / openai-compatible)
"""

from __future__ import annotations

import logging
from typing import Callable

from langchain_core.language_models import BaseChatModel

from .catalog import ModelCatalog, ModelDef

logger = logging.getLogger(__name__)


def build_chat_model(model_def: ModelDef) -> BaseChatModel:
    """Instantiate a LangChain ``BaseChatModel`` for the given catalog card.

    Raises ``RuntimeError`` for unsupported providers or missing credentials.
    Callers in the routing/safety path should defer construction until they
    actually need to invoke the model, since import of ``langchain_anthropic``
    et al. can be slow.
    """
    provider = model_def.langchain_provider
    if provider == "langchain_ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model_def.model,
            base_url=model_def.url,
            num_predict=model_def.max_tokens,
        )
    if provider == "langchain_anthropic":
        from langchain_anthropic import ChatAnthropic

        api_key = model_def.api_key
        if not api_key:
            raise RuntimeError(
                f"model {model_def.name!r}: ANTHROPIC_API_KEY not set; "
                f"connection.api_key_env={model_def.connection.get('api_key_env')!r}"
            )
        return ChatAnthropic(
            model=model_def.model,
            max_tokens=model_def.max_tokens,
            api_key=api_key,
        )
    if provider == "langchain_openai":
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model_def.model,
            base_url=model_def.url,
            max_tokens=model_def.max_tokens,
            api_key=model_def.api_key or "no-key",
        )
    raise RuntimeError(
        f"model {model_def.name!r}: unsupported langchain_provider "
        f"{provider!r}; supported: langchain_ollama / "
        f"langchain_anthropic / langchain_openai."
    )


def build_model_lookup(
    catalog: ModelCatalog,
) -> Callable[[str], BaseChatModel | None]:
    """Return a ``(model_id) -> BaseChatModel | None`` callable for fallback walks.

    Used by :func:`project.ai.agent.safety._invoke_with_fallback_chain` to
    resolve subsequent models in a card's ``fallback_chain`` after the
    initial call fails. Returns ``None`` for unknown IDs, unavailable cards
    (missing creds / URL), or any construction error — the fallback walker
    treats ``None`` as "skip this entry" and moves on.

    Built models are cached per-id so a long-running graph reuses connections.
    """
    cache: dict[str, BaseChatModel] = {}

    def lookup(model_id: str) -> BaseChatModel | None:
        if model_id in cache:
            return cache[model_id]
        model_def = catalog.get(model_id)
        if model_def is None or not model_def.is_available():
            return None
        try:
            model = build_chat_model(model_def)
        except Exception:
            logger.exception(
                "build_model_lookup: failed to construct model %r", model_id
            )
            return None
        cache[model_id] = model
        return model

    return lookup

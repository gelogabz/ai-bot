"""LLM backends, all reached through the OpenAI-compatible API.

Three providers are supported, chosen with ``--provider``:

- ``openrouter`` (default) — a scoped free model; needs ``OPENROUTER_API_KEY``.
- ``ollama`` — whatever models you have running locally; no key, no cost. There
  is no fixed model: the app detects what is installed and uses it.
- ``gemini`` — Google's free tier; needs ``GEMINI_API_KEY``.

Because Gemini and Ollama both expose an OpenAI-compatible endpoint, one code
path drives every provider.
"""

import os
from dataclasses import dataclass

from openai import OpenAI


class ProviderError(RuntimeError):
    """Raised with a user-facing message when a provider cannot be used."""


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    api_key_env: str
    default_model: str = ""
    needs_key: bool = True
    local: bool = False


PROVIDERS = {
    "openrouter": Provider(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        api_key_env="OPENROUTER_API_KEY",
        # The project key is scoped to this one free model; keep it in sync with
        # the guardrail on the OpenRouter key if it ever changes.
        default_model="nvidia/nemotron-3.5-lightning:free",
    ),
    "ollama": Provider(
        name="ollama",
        base_url="http://localhost:11434/v1",
        api_key_env="OLLAMA_API_KEY",
        default_model="",  # no fixed model: detected from the local server
        needs_key=False,
        local=True,
    ),
    "gemini": Provider(
        name="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        api_key_env="GEMINI_API_KEY",
        default_model="gemini-3.5-flash-lite",
    ),
}

_OLLAMA_HELP = """\
Cannot reach a local Ollama server at http://localhost:11434.

To use the local provider:
  1. Install Ollama:            https://ollama.com/download
  2. Start it:                  ollama serve
  3. Pull a model:              ollama pull llama3.2   (or any model you like)
  4. Re-run this command — the app will use whatever you have installed.

Or pick a hosted provider instead:  --provider openrouter   (needs OPENROUTER_API_KEY)
                                    --provider gemini       (needs GEMINI_API_KEY)"""


def resolve_key(provider):
    key = os.environ.get(provider.api_key_env)
    if provider.needs_key and not key:
        raise ProviderError(
            f"{provider.name}: set {provider.api_key_env} (see .env.example). "
            f"OpenRouter and Gemini both have free tiers."
        )
    return key or "ollama"


def make_client(provider):
    return OpenAI(base_url=provider.base_url, api_key=resolve_key(provider))


def available_models(provider, client):
    """Model ids this provider can serve.

    Local providers are queried live; hosted providers report their configured
    model. Raises ``ProviderError`` if a local server cannot be reached.
    """
    if not provider.local:
        return [provider.default_model] if provider.default_model else []

    try:
        return sorted(model.id for model in client.models.list().data)
    except Exception as error:  # connection refused, timeout, etc.
        raise ProviderError(_OLLAMA_HELP) from error


def resolve_model(provider, requested, models):
    """Choose the model to call: an explicit choice, else a sensible default."""
    if provider.local:
        if requested:
            if requested not in models:
                installed = ", ".join(models) or "(none)"
                raise ProviderError(
                    f"Ollama does not have the model '{requested}'.\n"
                    f"Installed: {installed}\n"
                    f"Pull it with:  ollama pull {requested}"
                )
            return requested
        if not models:
            raise ProviderError(
                "Ollama is running but has no models installed.\n"
                "Pull one first, for example:  ollama pull llama3.2"
            )
        return models[0]

    return requested or provider.default_model


def prepare(provider, requested_model=None):
    """Build a client, discover models, pick one. Returns (client, model, status)."""
    client = make_client(provider)
    models = available_models(provider, client)
    model = resolve_model(provider, requested_model, models)
    status = f"{provider.name} ready"
    if provider.local:
        status += f" ({', '.join(models)})"
    return client, model, status

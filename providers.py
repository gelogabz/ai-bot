"""LLM backends, all reached through the OpenAI-compatible API.

Three providers are supported, chosen with ``--provider``:

- ``openrouter`` (default) — free community models; needs ``OPENROUTER_API_KEY``.
- ``ollama`` — a model running on your own machine; no key, no cost. The tool
  checks the server first and prints setup steps if nothing is running.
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
    default_model: str
    needs_key: bool = True
    local: bool = False


PROVIDERS = {
    "openrouter": Provider(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        api_key_env="OPENROUTER_API_KEY",
        default_model="google/gemma-4-31b-it:free",
    ),
    "ollama": Provider(
        name="ollama",
        base_url="http://localhost:11434/v1",
        api_key_env="OLLAMA_API_KEY",
        default_model="llama3.2",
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
  3. Pull a tool-capable model: ollama pull llama3.2
  4. Re-run this command.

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


def ensure_ready(provider, client, model=None):
    """Validate the provider before the first request. Returns a status line."""
    if not provider.local:
        return f"{provider.name} ready"

    try:
        model_ids = [m.id for m in client.models.list().data]
    except Exception as error:  # connection refused, timeout, etc.
        raise ProviderError(_OLLAMA_HELP) from error

    if not model_ids:
        raise ProviderError(
            "Ollama is running but has no models installed.\n"
            "Pull one first, for example:  ollama pull llama3.2"
        )

    if model and model not in model_ids:
        available = ", ".join(sorted(model_ids))
        raise ProviderError(
            f"Ollama is running, but the model '{model}' is not installed.\n"
            f"Installed models: {available}\n"
            f"Either pull it (ollama pull {model}) or pass --model with one of the above."
        )
    return f"ollama ready ({', '.join(sorted(model_ids))})"

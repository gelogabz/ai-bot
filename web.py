"""A tiny local web server for Bayan — the bettergov.ph assistant.

    uv run python web.py            # http://localhost:8000
    uv run python web.py --port 8080

Standard library only. It serves a single-page UI and streams answers from
``/api/ask`` as newline-delimited JSON, so the reply appears as it is written.
Retrieval reuses the same corpus and BM25 index as the CLI.
"""

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from dotenv import load_dotenv

import assistant
import providers
from corpus import load_documents
from retrieval import BM25Index

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"

INDEX = BM25Index(load_documents())
DEFAULT_PROVIDER = None  # filled in main()
OLLAMA_MODELS = []  # installed local models, detected at startup


def pick_default_provider():
    """Prefer a hosted key if present, otherwise a running local Ollama."""
    if os.environ.get("OPENROUTER_API_KEY"):
        return "openrouter"
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    if OLLAMA_MODELS:
        return "ollama"
    return "openrouter"


def detect_ollama_models():
    try:
        client = providers.make_client(providers.PROVIDERS["ollama"])
        return sorted(model.id for model in client.models.list().data)
    except Exception:
        return []


def provider_config():
    defaults = {name: provider.default_model for name, provider in providers.PROVIDERS.items()}
    if OLLAMA_MODELS and "llama3.2" not in OLLAMA_MODELS:
        defaults["ollama"] = OLLAMA_MODELS[0]
    return {
        "providers": sorted(providers.PROVIDERS),
        "default_provider": DEFAULT_PROVIDER,
        "defaults": defaults,
        "ollama_models": OLLAMA_MODELS,
        "documents": len(INDEX.documents),
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # close-delimited responses stream cleanly

    def log_message(self, *args):  # keep the console quiet
        pass

    # -- static files ------------------------------------------------------
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send_file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        elif self.path == "/api/config":
            self._send_json(provider_config())
        else:
            self.send_error(404)

    # -- ask ---------------------------------------------------------------
    def do_POST(self):
        if self.path != "/api/ask":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            payload = json.loads(self.rfile.read(length) or "{}")
        except json.JSONDecodeError:
            self.send_error(400, "invalid JSON")
            return
        self._stream_answer(payload)

    def _stream_answer(self, payload):
        question = (payload.get("question") or "").strip()
        provider_name = payload.get("provider") or DEFAULT_PROVIDER
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        if not question:
            return self._event({"error": "Ask a question first."})

        provider = providers.PROVIDERS.get(provider_name)
        if provider is None:
            return self._event({"error": f"Unknown provider: {provider_name}"})

        results = INDEX.search(question, k=int(payload.get("k", 6)))
        passages = [doc for doc, _ in results]
        self._event({"sources": [self._source(doc, score) for doc, score in results]})
        if not passages:
            return self._event({"error": "Nothing in the snapshot matched that question."})

        model = payload.get("model") or provider.default_model
        try:
            client = providers.make_client(provider)
            providers.ensure_ready(provider, client, model)
            for token in assistant.stream_answer(client, model, question, passages):
                self._event({"token": token})
        except providers.ProviderError as error:
            self._event({"error": str(error)})
        except Exception as error:  # network or API failure mid-stream
            self._event({"error": f"{provider_name}: {error}"})
        self._event({"done": True})

    @staticmethod
    def _source(document, score):
        return {
            "title": document.title,
            "url": document.url,
            "kind": document.kind,
            "score": round(score, 2),
        }

    # -- helpers -----------------------------------------------------------
    def _event(self, obj):
        self.wfile.write((json.dumps(obj) + "\n").encode())
        self.wfile.flush()

    def _send_json(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path, content_type):
        try:
            body = path.read_bytes()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    global DEFAULT_PROVIDER, OLLAMA_MODELS
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run the Bayan web assistant.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    OLLAMA_MODELS = detect_ollama_models()
    DEFAULT_PROVIDER = pick_default_provider()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Bayan is serving on http://{args.host}:{args.port}")
    print(f"Retrieved from {len(INDEX.documents)} documents \u00b7 default provider: {DEFAULT_PROVIDER}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()

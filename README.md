# Bayan

A grounded question-answering assistant for **[bettergov.ph](https://bettergov.ph/)** —
the volunteer-run portal of the Republic of the Philippines. Ask about a
government service, a permit, or the agency that handles it; Bayan retrieves the
relevant pages from a snapshot of the site and answers **only** from them, with
citations.

> **A fan project.** Bayan is an independent, unaffiliated experiment. I built it
> because I think bettergov.ph is one of the most useful things to happen to
> Philippine public services in a long time, and I wanted an excuse to work
> closely with their content. It is **not affiliated with, endorsed by, or
> connected to** bettergov.ph or the volunteers who run it — everything here
> comes from their public site, and everything built on top of it is my own work,
> so any mistakes are mine, not theirs. If you find this useful, please go
> support them directly: bettergov.ph is a volunteer-run civic effort, and they
> deserve the credit and the help.

![The Bayan web interface answering a question about NBI clearance](docs/screenshots/ui.png)

## What it does

- **Answers from the site, not the model's memory.** Every reply is written from retrieved passages and carries bracketed citations like `[2]` that link back to the source page.
- **Two corpora, one index.** The site's own directory index (services, government offices, agency websites) plus its rendered `/guides/*` how-to pages — about 1,100 documents, ranked with BM25.
- **Says when it doesn't know.** If the snapshot has no answer, it says so and points at the nearest related service instead of inventing one.
- **Three model backends, one code path.** OpenRouter (free models, the default), a local Ollama model, or Google Gemini's free tier — all through the OpenAI-compatible API.
- **Runs offline for retrieval.** `--offline` prints the ranked passages without calling a model, so the retriever can be inspected on its own.

Retrieval is deterministic and model-free. The model only ever sees the passages
that were retrieved, which is what keeps the answers tied to the source.

## How it works

```
question ─▶ BM25 retriever ─▶ top-k passages ─▶ grounded prompt ─▶ LLM ─▶ answer + citations
              (corpus.py)        (retrieval.py)      (prompts.py)     (assistant.py)
```

The corpus is a committed snapshot (`data/services.json`, `data/guides.json`)
produced by the scripts in `tools/`, so the assistant runs with no network
access and the same answers every time. The guides are rendered from the live
site with a headless browser because bettergov.ph is a client-rendered React app.

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11+ |
| Retrieval | Hand-written BM25 (`retrieval.py`), no dependencies |
| Models | `openai` SDK against OpenRouter, Ollama, or Gemini's OpenAI-compatible endpoint |
| Web UI | Standard-library `http.server`, streamed newline-delimited JSON |
| Data capture | `urllib` for the index, Playwright for the rendered guides |
| Tests | pytest — 14 tests |

## Screenshots

| | |
|---|---|
| ![Command line](docs/screenshots/cli.png) | ![Passport question](docs/screenshots/ui-passport.png) |
| The same engine on the command line | A second question, with its sources |

## Design notes

The interface is a *civic record*: warm paper, ink text, one civic-blue accent,
and a single gold mark. It is deliberately plain — this is a tool for finding a
government service, so trust comes from legibility, not decoration. Type does the
work: **Public Sans** (the family designed for US government services) for the
interface and **JetBrains Mono** for citations, relevance scores and URLs, which
all read as data. Citations sit inline as small numbered chips that jump to the
source list, echoing a footnote.

The command-line output keeps the same shape: a rule, the question, the numbered
sources with their retrieval scores, then the answer.

## Running it

```sh
uv sync
cp .env.example .env      # add a key for the provider you want
```

Ask a question on the command line:

```sh
uv run python main.py "How do I renew my Philippine passport?"
uv run python main.py "requirements for an NBI clearance" --k 8
uv run python main.py "how much is PhilHealth" --provider ollama
uv run python main.py "steps to get a TIN" --offline        # retrieval only
```

Run the web interface:

```sh
uv run python web.py        # http://localhost:8000
```

### Choosing a model

| Provider | Cost | Setup |
|---|---|---|
| `openrouter` (default) | Free model | `OPENROUTER_API_KEY` from [openrouter.ai/keys](https://openrouter.ai/keys) — the key is scoped to one free model |
| `ollama` | Free, local | Install [Ollama](https://ollama.com/download) and pull any model (`ollama pull llama3.2`); the app uses whatever you have installed |
| `gemini` | Free tier | `GEMINI_API_KEY` from [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |

There is no hard-coded local model: Ollama is queried for the models you have
installed, and the first is used (or `--model` picks a specific one). The web UI
lists your installed models in a dropdown; if Ollama is not running, the option
is disabled and the field says so rather than failing silently.

Tests and data refresh:

```sh
uv run pytest
uv run python tools/fetch_index.py      # refresh the services/agencies snapshot
NODE_PATH=<playwright> node tools/render_guides.cjs data/guides.txt data/guides.json
```

## Layout

```
main.py            command-line entry point
web.py             standard-library web server (streams /api/ask)
corpus.py          loads the snapshot into typed documents; chunks the guides
retrieval.py       BM25 index and search
providers.py       OpenRouter / Ollama / Gemini, all OpenAI-compatible
assistant.py       builds the grounded prompt and calls the model
prompts.py         the system prompt and context formatting
data/              committed snapshot: services.json, guides.json
tools/             fetch_index.py, render_guides.cjs
web/               the single-page interface
legacy/            the original Boot.dev coding-agent exercise this grew from
```

## Notes

- **The snapshot is a point in time.** Requirements and fees change; the assistant reminds the user to confirm on the official site, and `tools/fetch_index.py` refreshes the directory on demand.
- **The index is capped at 1,000 records by the site.** bettergov.ph serves at most 1,000 documents per index, so the snapshot matches what the site itself searches over.
- **Guides carry the depth, the index carries the breadth.** BM25 is a strong baseline here because the queries are short and the documents are specific; no embeddings service is needed, which keeps the project free and offline.
- **The original coding agent is preserved** under `legacy/` — this project reuses its function-calling spirit (tools the model can lean on) but points it at a real public service instead of a sandbox.

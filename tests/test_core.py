"""Tests for the corpus loader, retriever, prompts and provider setup."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import corpus  # noqa: E402
import prompts  # noqa: E402
import providers  # noqa: E402
from retrieval import BM25Index, tokenize  # noqa: E402


@pytest.fixture(scope="module")
def index():
    return BM25Index(corpus.load_documents())


def test_corpus_loads_services_and_guides(index):
    kinds = {doc.kind for doc in index.documents}
    assert {"service", "agency", "office", "guide"} <= kinds
    assert len(index.documents) > 900


def test_long_guides_are_chunked():
    guide = {"slug": "sample", "title": "Sample", "url": "u", "text": "word " * 900}
    docs = corpus._guide_documents(guide)
    assert len(docs) > 1
    assert docs[0].id == "sample#0"


def test_tokenizer_drops_stopwords():
    assert tokenize("How do I get a passport?") == ["passport"]


def test_passport_query_ranks_a_passport_source(index):
    results = index.search("how to renew a philippine passport", k=5)
    assert results
    top_titles = " ".join(doc.title.lower() for doc, _ in results)
    assert "passport" in top_titles


def test_empty_query_returns_nothing(index):
    assert index.search("") == []


def test_prompt_numbers_passages():
    docs = corpus.load_documents()[:3]
    text = prompts.build_user_prompt("q", docs)
    assert "[1]" in text and "[3]" in text
    assert "QUESTION: q" in text


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(providers.ProviderError):
        providers.resolve_key(providers.PROVIDERS["openrouter"])


def test_ollama_key_not_required(monkeypatch):
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    assert providers.resolve_key(providers.PROVIDERS["ollama"]) == "ollama"

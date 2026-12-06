"""A small, dependency-free BM25 retriever.

BM25 scores each document against the query using term frequency, inverse
document frequency and document length. It is a strong baseline for short
directory records and costs nothing to run, so no embeddings service is needed.
"""

import math
import re
from collections import Counter

_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Common words carry no signal in a retrieval query and hurt precision.
_STOPWORDS = frozenset("""
a an and are as at be by for from how i in is it my of on or the to what when
where which who why with you your do does can need get
""".split())


def tokenize(text):
    return [token for token in _TOKEN_RE.findall(text.lower()) if token not in _STOPWORDS]


class BM25Index:
    def __init__(self, documents, k1=1.5, b=0.75):
        self.documents = list(documents)
        self.k1 = k1
        self.b = b
        self._tokens = [tokenize(doc.title + " " + doc.text) for doc in self.documents]
        self._counts = [Counter(tokens) for tokens in self._tokens]
        self._lengths = [len(tokens) for tokens in self._tokens]
        self._avg_length = (sum(self._lengths) / len(self._lengths)) if self._lengths else 0.0

        document_frequency = Counter()
        for counts in self._counts:
            document_frequency.update(counts.keys())
        total = len(self.documents)
        self._idf = {
            term: math.log(1 + (total - freq + 0.5) / (freq + 0.5))
            for term, freq in document_frequency.items()
        }

    def search(self, query, k=5):
        """Return the top ``k`` documents as ``[(document, score), ...]``."""
        query_terms = tokenize(query)
        if not query_terms or not self.documents:
            return []

        scored = []
        for index, document in enumerate(self.documents):
            score = self._score(query_terms, index)
            if score > 0:
                scored.append((document, score))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]

    def _score(self, query_terms, index):
        counts = self._counts[index]
        length = self._lengths[index] or 1
        score = 0.0
        for term in query_terms:
            frequency = counts.get(term, 0)
            if not frequency:
                continue
            idf = self._idf.get(term, 0.0)
            denominator = frequency + self.k1 * (1 - self.b + self.b * length / self._avg_length)
            score += idf * (frequency * (self.k1 + 1)) / denominator
        return score

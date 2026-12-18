"""Offline reference ranking. Exercise real retrieval filtering and /chat serialization."""
import json
import math
import os
import re
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from scripts import api

CORPUS = {
    "kebun": "Kelas kebun mulai Selasa",
    "gerabah": "Kelas gerabah mulai Jumat",
    "alat": "Pinjam alat kebun di lobi",
    "musik": "Latihan drum di studio",
}
CASES = [
    ("Kapan kelas kebun mulai?", {"kebun"}),
    ("Di mana pinjam alat?", {"alat"}),
    ("Jadwal kelas gerabah dan kebun", {"gerabah", "kebun"}),
    ("Lokasi latihan drum", {"musik"}),
    ("Berapa suhu bulan?", set()),
]


def tokens(text):
    return set(re.findall(r"\w+", text.lower()))


def rank(query, k):
    words = tokens(query)
    hits = []
    for source, text in CORPUS.items():
        doc = tokens(text)
        similarity = len(words & doc) / math.sqrt(max(1, len(words) * len(doc)))
        hits.append((text, 1 - similarity, source, 0))
    return sorted(hits, key=lambda hit: (hit[1], hit[2]))[:k]


def score(expected, rows, citations):
    retrieved = {row[2] for row in rows}
    cited = {item["source"] for item in citations}
    recall = len(expected & retrieved) / len(expected)
    precision = len(expected & retrieved & cited) / len(cited) if cited else 0
    return recall, precision


def evaluate(k=2):
    if k < 1:
        raise ValueError("k must be positive")
    scores = []
    abstentions = []
    embedder = Mock()
    embedder.embed_text.side_effect = lambda query: query
    retrieved = []
    search = api.search_top_k

    def capture(*args, **kwargs):
        retrieved[:] = search(*args, **kwargs)
        return retrieved

    with (
        patch.object(api, "search_top_k", side_effect=capture),
        patch.dict(os.environ, RAG_MAX_DISTANCE="0.99"),
        patch.object(api, "get_services", return_value=(Mock(), embedder)),
        patch.object(api, "ensure_session"),
        patch.object(api, "get_recent_messages", return_value=[]),
        patch.object(api, "add_message"),
        patch.object(api, "call_ollama", return_value="stub") as generate,
        patch("rag_agent.retriever.create_connection"),
        patch("rag_agent.retriever.fetchall") as fetch,
        TestClient(api.app) as client,
    ):
        for query, expected in CASES:
            generate.reset_mock()
            fetch.side_effect = lambda conn, sql, params: rank(json.loads(params[0]), params[1])
            response = client.post("/chat", json={"query": query, "k": k})
            response.raise_for_status()
            body = response.json()
            if expected:
                scores.append(score(expected, retrieved, body["sources"]))
            else:
                abstentions.append(body == {"answer": api.NO_EVIDENCE, "sources": []}
                                   and not generate.called)
    return {
        f"recall@{k}": sum(r for r, _ in scores) / len(scores),
        "citation_precision": sum(p for _, p in scores) / len(scores),
        "abstention_rate": sum(abstentions) / len(abstentions),
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))

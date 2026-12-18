import os
import unittest
from unittest.mock import Mock, patch

from scripts.evaluate import evaluate, score
from scripts.tidb_smoke import probe
from rag_agent.retriever import search_top_k


class Quality(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(evaluate(), {
            "recall@2": 1, "citation_precision": 0.75, "abstention_rate": 1,
        })
        self.assertEqual(evaluate(1)["recall@1"], 0.875)

    def test_missing_and_unretrieved(self):
        rows = [("a", 0, "a", 0)] * 2
        self.assertEqual(score({"a", "b"}, rows, []), (0.5, 0))
        self.assertEqual(score({"a", "b"}, rows, [{"source": "b"}]), (0.5, 0))

    @patch.dict(os.environ, RAG_MAX_DISTANCE="0.5")
    @patch("rag_agent.retriever.create_connection")
    @patch("rag_agent.retriever.fetchall")
    def test_filter(self, fetch, connect):
        embedder = Mock()
        embedder.embed_text.return_value = [1]
        good = ("ok", 0.5, "doc", 1)
        for rows in ([], [(" ", 0), ("bad", None), ("bad", float("nan")), ("far", 0.6)], [good]):
            fetch.return_value = rows
            self.assertEqual(search_top_k(None, embedder, "q"), [good] if good in rows else [])

    @patch.dict(os.environ, {}, clear=True)
    @patch("scripts.tidb_smoke.mysql.connector.connect")
    def test_sandbox(self, connect):
        self.assertFalse(probe())
        connect.assert_not_called()
        os.environ.update(TIDB_SANDBOX="1", TIDB_HOST="example.invalid", TIDB_USER="fake",
                          TIDB_PASSWORD="fake", TIDB_DATABASE="sandbox", TIDB_SSL_CA="ca.pem")
        cursor = connect.return_value.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (1,)
        self.assertTrue(probe())
        cursor.execute.assert_called_once_with("SELECT 1")
        for key in ("ssl_verify_identity", "ssl_verify_cert"):
            self.assertTrue(connect.call_args.kwargs[key])
        connect.return_value.close.assert_called_once()

import json
import math
import os

from typing import List, Tuple
from .db import create_connection, fetchall
from .config import AppConfig
from .embedding import Embedder

NO_EVIDENCE = "Bukti dari dokumen belum cukup untuk menjawab pertanyaan ini."


def search_top_k(config: AppConfig, embedder: Embedder, query: str, k: int = 5) -> List[Tuple[str, float, str, int]]:
	query_vec = embedder.embed_text(query)
	conn = create_connection(config)
	try:
		rows = fetchall(
			conn,
			"""
			SELECT text,
			/* distance: smaller is more similar */
			VEC_COSINE_DISTANCE(text_vec, CAST(%s AS VECTOR(1024))) AS distance,
			source,
			chunk_index
			FROM documents
			ORDER BY distance ASC
			LIMIT %s
			""",
			(params := (json.dumps(query_vec), k)),
		)
		# rows: List[Tuple[text, distance, source, chunk_index]]
		limit = float(os.getenv("RAG_MAX_DISTANCE", "2"))
		if not 0 <= limit <= 2:
			raise ValueError("RAG_MAX_DISTANCE must be between 0 and 2")
		return [
			row for row in rows
			if row[0] and row[0].strip() and row[1] is not None
			and math.isfinite(row[1]) and row[1] <= limit
		]
	finally:
		conn.close()

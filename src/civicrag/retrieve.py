"""Hybrid search: vector similarity plus keywords, merged by reciprocal rank fusion (RRF)."""
from .embed import embed_query, to_pgvector

SQL = """
WITH q AS (
    -- OR the words together: a full question rarely has every word in one record.
    SELECT replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery AS words
), vec AS (
    SELECT id, row_number() OVER (ORDER BY embedding <=> %(v)s::vector) AS rank
    FROM chunks
    WHERE %(hood)s::text IS NULL OR neighborhood = %(hood)s
    ORDER BY embedding <=> %(v)s::vector LIMIT 40
), kw AS (
    SELECT id, row_number() OVER (ORDER BY ts_rank(tsv, words) DESC, id) AS rank
    FROM chunks, q
    WHERE tsv @@ words AND (%(hood)s::text IS NULL OR neighborhood = %(hood)s)
    ORDER BY ts_rank(tsv, words) DESC, id LIMIT 40
)
SELECT c.source, c.source_id, c.content, c.neighborhood, c.url,
       coalesce(1.0 / (60 + vec.rank), 0) + coalesce(1.0 / (60 + kw.rank), 0) AS score
FROM vec FULL JOIN kw USING (id) JOIN chunks c USING (id)
ORDER BY score DESC, id LIMIT %(k)s
"""


def search(conn, question: str, k: int = 8, neighborhood: str | None = None) -> list[dict]:
    params = {"q": question, "v": to_pgvector(embed_query(question)), "hood": neighborhood, "k": k}
    # Look further than the default 40 so a neighborhood filter still leaves enough matches.
    conn.execute("SET LOCAL hnsw.ef_search = 400")
    rows = conn.execute(SQL, params).fetchall()
    return [{**r, "score": float(r["score"])} for r in rows]

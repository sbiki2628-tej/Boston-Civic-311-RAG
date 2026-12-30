from datetime import date
def get_stats(conn, since: date, neighborhood: str | None = None) -> list[dict]:
    hood = " ".join((neighborhood or "").split()).lower() or None
    return conn.execute(
        """
        SELECT request_type,
               count(*) AS requests,
               count(*) FILTER (WHERE closed_at IS NULL) AS still_open
        FROM service_requests
        WHERE opened_at >= %(since)s
          AND (%(hood)s::text IS NULL OR LOWER(neighborhood) = %(hood)s::text)
        GROUP BY request_type
        ORDER BY requests DESC, request_type
        """,
        {"since": since, "hood": hood},).fetchall()

def get_coverage(conn) -> dict:
    return conn.execute(
        """SELECT min(opened_at)::date AS first_date, max(opened_at)::date AS last_date
           FROM service_requests"""
    ).fetchone()


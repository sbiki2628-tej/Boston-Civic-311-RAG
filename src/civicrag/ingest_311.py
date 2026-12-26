"""Load recent Boston 311 requests from Analyze Boston (a CKAN site).

    python -m civicrag.ingest_311 --list                  # show the available files
    python -m civicrag.ingest_311 --inspect               # show the columns in the chosen file
    python -m civicrag.ingest_311 --days 30 --limit 2000  # load rows

Safe to run again: rows are upserted, and unchanged text is not re-embedded.
Re-reading the last N days also picks up older cases that have since closed.
"""
import argparse
import hashlib
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from .db import connect
from .embed import embed_documents, to_pgvector

API = "https://data.boston.gov/api/3/action"
PACKAGE = "311-service-requests"
PAGE_URL = f"https://data.boston.gov/dataset/{PACKAGE}"
PAGE_SIZE = 500
BOSTON = ZoneInfo("America/New_York")

# our name -> possible city column names, first match wins.
# The city can rename columns. Run --inspect and add the new name here.
FIELDS = {
    "case_id": ["case_enquiry_id", "case_id"],
    "opened_at": ["open_dt", "open_date"],
    "closed_at": ["closed_dt", "close_date", "closed_date"],
    "status": ["case_status", "status"],
    "request_type": ["type", "service_name", "case_topic"],
    "detail": ["closure_reason", "closure_comments"],
    "neighborhood": ["neighborhood"],
    "street": ["location_street_name", "street_name"],
    "latitude": ["latitude"],
    "longitude": ["longitude"],
}
REQUIRED = ("case_id", "opened_at", "request_type")


def ckan(client: httpx.Client, action: str, **params) -> dict:
    r = client.get(f"{API}/{action}", params=params)
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        raise RuntimeError(f"CKAN {action} failed: {body.get('error')}")
    return body["result"]


def list_resources(client: httpx.Client) -> list[dict]:
    found = ckan(client, "package_show", id=PACKAGE)["resources"]
    return [r for r in found if r.get("datastore_active")]


def pick_latest(resources: list[dict]) -> dict:
    """Newest year in the name wins. Use --resource if this picks the wrong file."""
    def year(r):
        return max((int(y) for y in re.findall(r"20\d\d", r["name"])), default=0)

    if not resources:
        raise RuntimeError("No queryable 311 files found. Check " + PAGE_URL)
    return max(resources, key=year)


def map_columns(columns: list[str]) -> dict[str, str]:
    mapping = {k: next((c for c in names if c in columns), None) for k, names in FIELDS.items()}
    missing = [k for k in REQUIRED if not mapping[k]]
    if missing:
        raise RuntimeError(f"No column for {missing}. Update FIELDS. City columns: {columns}")
    return {k: v for k, v in mapping.items() if v}


def _date(value) -> datetime | None:
    # Boston publishes local times, so any timezone is dropped.
    return datetime.fromisoformat(str(value)).replace(tzinfo=None) if value else None


def _float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize(raw: dict, mapping: dict[str, str]) -> dict:
    row = {k: raw.get(mapping[k]) if k in mapping else None for k in FIELDS}
    row = {k: (v.strip() or None) if isinstance(v, str) else v for k, v in row.items()}
    row["case_id"] = str(row["case_id"])
    row["opened_at"], row["closed_at"] = _date(row["opened_at"]), _date(row["closed_at"])
    row["latitude"], row["longitude"] = _float(row["latitude"]), _float(row["longitude"])
    return row


def to_text(row: dict) -> str:
    """The sentence that gets embedded and shown to the LLM."""
    text = f"311 request: {row['request_type']}"
    if row["street"]:
        text += f" on {row['street']}"
    if row["neighborhood"]:
        text += f" in {row['neighborhood']}"
    text += f". Opened {row['opened_at']:%Y-%m-%d}."
    if row["status"]:
        text += f" Status: {row['status']}."
    if row["closed_at"]:
        text += f" Closed {row['closed_at']:%Y-%m-%d}."
    if row["detail"]:
        text += f" City notes: {row['detail']}"
    return text


def fetch(client: httpx.Client, resource_id: str, days: int, limit: int):
    """Yield normalized rows, newest first, until they are older than `days`."""
    info = ckan(client, "datastore_search", resource_id=resource_id, limit=0)
    mapping = map_columns([f["id"] for f in info["fields"]])
    cutoff = datetime.now(BOSTON).replace(tzinfo=None) - timedelta(days=days)
    offset = 0
    while offset < limit:
        records = ckan(
            client, "datastore_search", resource_id=resource_id, offset=offset,
            limit=min(PAGE_SIZE, limit - offset), sort=f"{mapping['opened_at']} desc",
        )["records"]
        if not records:
            return
        for raw in records:
            row = normalize(raw, mapping)
            if row["opened_at"] is None or not row["request_type"]:
                continue
            if row["opened_at"] < cutoff:
                return
            yield row
        offset += len(records)


def save(conn, rows: list[dict], resource_id: str) -> int:
    """Upsert rows. Returns how many chunks were new or changed."""
    rows = list({r["case_id"]: r for r in rows}.values())
    if not rows:
        return 0
    texts = {r["case_id"]: to_text(r) for r in rows}
    hashes = {cid: hashlib.sha256(t.encode()).hexdigest() for cid, t in texts.items()}
    known = {
        r["source_id"]: r["content_hash"]
        for r in conn.execute(
            "SELECT source_id, content_hash FROM chunks WHERE source = '311' AND source_id = ANY(%s)",
            [list(texts)],
        )
    }
    changed = [r for r in rows if known.get(r["case_id"]) != hashes[r["case_id"]]]
    vectors = embed_documents([texts[r["case_id"]] for r in changed]) if changed else []

    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO service_requests (case_id, opened_at, closed_at, status, request_type,
                   neighborhood, street, latitude, longitude, resource_id)
               VALUES (%(case_id)s, %(opened_at)s, %(closed_at)s, %(status)s, %(request_type)s,
                   %(neighborhood)s, %(street)s, %(latitude)s, %(longitude)s, %(resource_id)s)
               ON CONFLICT (case_id) DO UPDATE SET opened_at = EXCLUDED.opened_at,
                   closed_at = EXCLUDED.closed_at, status = EXCLUDED.status,
                   request_type = EXCLUDED.request_type, neighborhood = EXCLUDED.neighborhood,
                   street = EXCLUDED.street, latitude = EXCLUDED.latitude,
                   longitude = EXCLUDED.longitude, resource_id = EXCLUDED.resource_id,
                   ingested_at = now()""",
            [{**r, "resource_id": resource_id} for r in rows],
        )
        if changed:
            cur.executemany(
                """INSERT INTO chunks (source, source_id, content, content_hash, neighborhood,
                       url, embedding)
                   VALUES ('311', %s, %s, %s, %s, %s, %s::vector)
                   ON CONFLICT (source, source_id, chunk_index) DO UPDATE SET
                       content = EXCLUDED.content, content_hash = EXCLUDED.content_hash,
                       neighborhood = EXCLUDED.neighborhood, url = EXCLUDED.url,
                       embedding = EXCLUDED.embedding""",
                [
                    (r["case_id"], texts[r["case_id"]], hashes[r["case_id"]], r["neighborhood"],
                     PAGE_URL, to_pgvector(v))
                    for r, v in zip(changed, vectors, strict=True)
                ],
            )
    return len(changed)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--list", action="store_true", help="show the available files")
    p.add_argument("--inspect", action="store_true", help="show columns and one sample row")
    p.add_argument("--resource", help="resource ID, if the automatic choice is wrong")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--limit", type=int, default=2000)
    args = p.parse_args()

    with httpx.Client(timeout=60, follow_redirects=True) as client:
        if args.list:
            for r in list_resources(client):
                print(r["id"], r["name"])
            return
        rid = args.resource or pick_latest(list_resources(client))["id"]
        print("Using resource", rid)
        if args.inspect:
            result = ckan(client, "datastore_search", resource_id=rid, limit=1)
            print("Columns:", [f["id"] for f in result["fields"]])
            print("Sample:", result["records"])
            return
        rows = list(fetch(client, rid, args.days, args.limit))
    with connect() as conn:
        changed = save(conn, rows, rid)
    print(f"Read {len(rows)} rows; {changed} new or changed.")
    if not rows:
        print("Nothing recent. Try --list, then --resource, or a larger --days.")


if __name__ == "__main__":
    main()

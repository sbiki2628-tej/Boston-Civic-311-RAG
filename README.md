# Boston Civic RAG

Ask questions about what is happening in Boston neighborhoods and get answers that cite
public city records. Starts with 311 service requests from [Analyze Boston](https://data.boston.gov).

## How it works

```
Analyze Boston API -> ingest_311.py -> Postgres --+-- service_requests -> /v1/stats   (counts, in SQL)
                                                  +-- chunks (pgvector + full text) -> /v1/search -> /v1/ask   (API: to build)
```

- **Counts use SQL, not the LLM.** A model that sees 8 records cannot say how many exist.
- **Search is hybrid.** Vectors catch "rats" vs "rodent"; keywords catch exact street names.
- **Re-running ingest is safe.** Rows are upserted and only changed text is embedded again.

## Run it

Needs Python 3.11+ and Docker.

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
docker compose up -d --wait
python -m civicrag.db                                # create tables
python -m civicrag.ingest_311 --inspect              # check the city's columns first
python -m civicrag.ingest_311 --days 30 --limit 2000
uvicorn civicrag.api:app --reload                    # http://localhost:8000/docs
```

The first ingest downloads a small embedding model. Generating answers needs `ANTHROPIC_API_KEY`
in `.env`; everything else works without it.

```bash
pytest                 # once you have written some tests
python evals/run.py    # retrieval check on the data you ingested
```

## Layout

| Path | Purpose |
|---|---|
| `db/schema.sql` | Tables and indexes |
| `src/civicrag/ingest_311.py` | Fetch, clean, embed and store 311 data |
| `src/civicrag/retrieve.py` | Hybrid search |
| `src/civicrag/answer.py` | Prompt, LLM call, citation check |
| `src/civicrag/api.py` | REST API (to build, see `BUILD.md`) |
| `evals/` | Questions with expected results |

## Known limits

- 311 shows what people *report*, not everything that happens. Reporting varies by neighborhood.
- The citation check confirms that a cited record exists, not that it supports the claim.
- Street and coordinates are stored. Think about privacy before showing individual cases publicly.

## Roadmap

- [ ] Planning documents and meeting minutes (PDF extraction, chunking, page-level citations)
- [ ] Scheduled ingest with run logs
- [ ] "Near me" search with PostGIS
- [ ] MCP server exposing search and stats
- [ ] Mobile-first web page

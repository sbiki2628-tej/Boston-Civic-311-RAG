# Boston Civic RAG

Ask questions about what is happening in Boston neighborhoods and get answers that cite
public city records. Starts with 311 service requests from [Analyze Boston](https://data.boston.gov).

## How it works

```
Analyze Boston API
        |
  ingest_311.py
        |
     Postgres
        +-- service_requests --> get_stats       (counts, in SQL) --+
        |                                                           +--> LLM --> /v1/ask
        +-- chunks ------------> search_records  (hybrid search) ---+
```

For each question, the LLM chooses which tool to call: `get_stats`, `search_records`, or both.

- **Counts use SQL, not the LLM.** A model that sees 8 records cannot say how many exist.
- **Search is hybrid.** Vectors match "rats" to "rodent"; keywords match exact street names.
- **Citations are checked.** An answer that cites a record that does not exist is marked
  `"grounded": false`.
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
python -m civicrag.ingest_311 --days 30 --limit 2000 # play around with the different date range and limits, 311 is individual complaints and not an official source, so data over different date ranges may not be of the same
uvicorn civicrag.api:app --reload                    # http://localhost:8000/docs: because there is no current frontend the fastapi docs will be the primary way to examine the output of the methods until soon into the future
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
| `src/civicrag/embed.py` | Embedding model |
| `src/civicrag/retrieve.py` | Hybrid search |
| `src/civicrag/stats.py` | Counts in SQL |
| `src/civicrag/answer.py` | System prompt, tool definitions, LLM loop, citation check |
| `src/civicrag/api.py` | REST API |
| `src/civicrag/config.py` | Settings, read from `.env` |
| `evals/` | Questions with expected results |

## Known limits

- 311 shows what people *report*, not everything that happens. Reporting varies by neighborhood.
- The citation check confirms that a cited record exists, not that it supports the claim.
- Street and coordinates are stored. Think about privacy before showing individual cases publicly.
- Counts only include the data you loaded. If a question asks about earlier dates, the count will be too low, and the answer may not say so.
- There is no login or rate limit, so do not put this on the public internet as it is, exercise caution in Anthropic API Key use
## Roadmap

- [ ] Automated tests
- [ ] Tell users which dates the data covers
- [ ] Planning documents and meeting minutes (PDF extraction, chunking, page-level citations)
- [ ] Scheduled ingest with run logs
- [ ] "Near me" search with PostGIS
- [ ] MCP server exposing search and stats
- [ ] Mobile-first web page

## How this was built

This project started from an AI-generated scaffold that covered the database schema, 311 ingest,
hybrid search and the citation check. The REST API, SQL stats and LLM tool calling were built on
top of it. In the past most of my experience with LLMs were in the use and development of concentrated features
on a prexisting project I hand wrote the scaffolding for, so this was an interesting change of scenerie and definitely
saved some time
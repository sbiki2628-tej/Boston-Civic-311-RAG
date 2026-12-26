# What to build

Everything except the API and the tests is written. Delete this file when you are done.

## API (`src/civicrag/api.py`)

| Endpoint | Input | Returns | Uses |
|---|---|---|---|
| `GET /v1/health` | none | status and number of chunks | `db.connect` |
| `GET /v1/search` | `q`, optional `neighborhood`, `k` | matching records | `retrieve.search` |
| `GET /v1/stats` | `since`, optional `neighborhood` | request counts by type | your own SQL on `service_requests` |
| `POST /v1/ask` | JSON: `question`, optional `neighborhood` | answer with sources | `retrieve.search`, then `answer.answer` |

Decisions to make:

- How does each request get a database connection, and what closes it?
- What limits do `q`, `question` and `k` need?
- What should `/v1/ask` return when `ANTHROPIC_API_KEY` is empty, or when the LLM call fails?
- How do you pass user input to SQL safely?

## Tests (`tests/`)

Set `EMBEDDER=hash` **before** importing `civicrag`, so tests run offline and fast.

Good first tests, with no database needed:

- `ingest_311.map_columns` raises an error when a required column is missing
- `ingest_311.pick_latest` chooses the newest year
- `ingest_311.to_text` leaves out empty fields
- `answer.check_citations` catches a citation to a record that does not exist

Then, with the database:

- Saving the same rows twice reports 0 changes the second time
- `retrieve.search` respects the neighborhood filter
- Each endpoint returns the right data, and a 4xx for bad input

Two things to work out: how to keep tests away from your real data, and how to test
`/v1/ask` without calling the real LLM. (Look up FastAPI dependency overrides and pytest
`monkeypatch`.)

CI runs `pytest`, which fails when there are no tests, so CI stays red until you add one.

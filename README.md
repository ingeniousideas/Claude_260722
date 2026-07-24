# TradeStream API — PoC

Proof-of-concept FastAPI + SQLModel backend for the TradeStream wealth
management feature (UK Banking Technology Lab / Innovation Lab).

## Run it

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Interactive docs (Swagger UI) will be available at `http://127.0.0.1:8000/docs`
once running.

## Module layout

| File               | Responsibility                                                            |
|--------------------|----------------------------------------------------------------------------|
| `models.py`        | SQLModel tables + Pydantic response schemas                               |
| `database.py`      | In-memory SQLite engine, session dependency, startup seeding              |
| `external_client.py` | Simulated external market data provider (stand-in for yfinance/Alpha Vantage) |
| `services.py`      | Business logic: cache-first/external-fallback strategy, aggregation math  |
| `routes.py`        | Thin FastAPI route handlers, wired via `Depends`                          |
| `main.py`          | App instantiation + startup lifecycle (seeding)                           |

## Data & caching model

- The database is `sqlite:///:memory:`, shared across requests via a
  SQLAlchemy `StaticPool` connection (a plain in-memory SQLite DB is
  otherwise scoped to a single connection/thread).
- On startup, `AAPL`, `MSFT`, and `TSLA` are seeded into the default
  portfolio, with `AAPL` (60%) and `MSFT` (40%) mapped to `tech-sector`.
- Price/performance data is cached **per (ticker, timeframe)**. The
  first request for a given combination is a cache miss, is served by
  the simulated external provider, and is persisted to SQLite. Every
  subsequent request for that same combination is served from cache.
  Each response's `dataSource` field reflects which path was taken —
  this is the audit trail for data provenance.

## Example requests

```bash
# List portfolio tickers
curl http://127.0.0.1:8000/v1/portfolio/tickers

# Individual asset performance (first call = external_fallback, then cache)
curl "http://127.0.0.1:8000/v1/assets/AAPL/performance?timeframe=1month"

# Sector group aggregated performance
curl "http://127.0.0.1:8000/v1/assets/groups/tech-sector/performance?timeframe=1month"
```

## Error behaviour

- Unknown ticker/group (not local, not found externally) → `404`
- Invalid `timeframe` (must be `1day`, `1week`, `1month`, or `1year`) → `422`
- Simulated external provider failure/timeout → `503`

## Notes for productionisation

This is an Innovation Lab PoC, not a production build. Before this goes
near real customer data or real market data feeds, at minimum you'd want:
persistent storage (not in-memory SQLite), a real market data integration
with proper retry/circuit-breaker handling, authentication/authorization
on the routes, structured audit logging (not just a response field),
input sanitisation on `ticker`/`groupId` path params, and automated tests.

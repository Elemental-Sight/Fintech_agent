# VN FinIntel MVP

Multi-agent, **retrieval-first** Vietnamese equities assistant: Yahoo Finance OHLCV, deterministic indicators (pandas), RSS news with optional Grok sentiment/synthesis, and stubbed report ingestion — exposed via **FastAPI** + minimal **Streamlit** UI.

**Not financial advice.** Outputs distinguish facts / assumptions / opinions when LLM synthesis is enabled.

## Quick start (local)

1. Start **PostgreSQL** and **Redis** (or use Docker Compose for everything).

2. Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy ..\.env.example .env   # fill XAI_API_KEY for LLM features
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

3. Streamlit (optional):

```powershell
cd frontend_streamlit
pip install -r requirements.txt
set API_BASE_URL=http://127.0.0.1:8000
streamlit run app.py
```

4. Open `http://127.0.0.1:8000/docs` (Swagger) or Streamlit on port **8501**.

## Docker Compose

From repo root:

```powershell
docker compose up --build
```

- API: `http://localhost:8000`
- Streamlit: `http://localhost:8501` (calls API at `http://api:8000` inside the compose network)

Set `XAI_API_KEY` in your environment or an `.env` file beside `docker-compose.yml` for LLM routes.

## Folder tree (important paths)

```
Fintech_agent/
├── backend/
│   ├── app/
│   │   ├── agents/           # Router, Market, News, Reports, Advisory (typed contracts)
│   │   ├── adapters/         # Yahoo, RSS, PDF — swap providers here
│   │   ├── api/routes/       # FastAPI routers
│   │   ├── cache/            # Redis key helpers + client factory
│   │   ├── core/             # Settings, logging, Grok client
│   │   ├── db/               # Async SQLAlchemy session
│   │   ├── indicators/     # SMA/EMA/RSI/MACD (deterministic)
│   │   ├── memory/           # Postgres chat persistence
│   │   ├── models/           # ORM models
│   │   ├── orchestration/    # End-to-end pipeline + concurrency
│   │   ├── schemas/          # Pydantic API + plan contracts
│   │   └── utils/            # Date range resolution
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend_streamlit/
├── docker-compose.yml
├── .env.example
├── scripts/sample_requests.http
├── ARCHITECTURE_DECISIONS.md
├── FUTURE_UPGRADE.md
├── TODO_PRODUCTION.md
└── docs/
```

## Sample API calls

See `scripts/sample_requests.http` (VS Code REST Client / IntelliJ HTTP).

## Tests

```powershell
cd backend
python -m pytest
```

## Documentation

| Doc | Purpose |
|-----|---------|
| `docs/architecture.md` | Diagrams, cache/token notes, module boundaries |
| `ARCHITECTURE_DECISIONS.md` | ADRs |
| `FUTURE_UPGRADE.md` | Scaling / Kafka / vector DB hooks |
| `TODO_PRODUCTION.md` | Hardening checklist |

## MVP limitations (short)

- Single Yahoo adapter for OHLCV (`.VN` suffix); no entitlement-checked VNDirect/SSI yet.
- RSS sources are configurable strings; HTML scraping of portals is out of scope.
- Reports: stub unless `REPORT_PDF_URL` points to a downloadable PDF.
- One advisory LLM call per chat turn (token-bounded JSON facts as input).

See **STEP 3 review** in `docs/architecture.md` (scaling, tokens, security).

# Production hardening backlog

## Temporary MVP shortcuts

- `KNOWN_TICKERS` whitelist / heuristics in `agents/router.py` — extend or replace with exchange directory API.
- Report ingestion defaults to **stub** unless `REPORT_PDF_URL` set.
- RSI implementation uses simple rolling averages — upgrade to Wilder smoothing if compliance demands.

## Hardcoded logic to replace

- RSS URLs in `Settings.rss_feed_urls`.
- Sector keywords in `_sector_hint`.
- Default models in `core/config.py`.

## Security gaps

- No authentication/authorization on REST endpoints.
- Open CORS (`allow_origins=["*"]`) — tighten per deployment.
- Secrets only via env vars — add secret manager integration.

## Monitoring gaps

- No metrics (latency histograms, LLM token usage, Yahoo error rates).
- No tracing between agents.

## Rate limiting gaps

- Unlimited `/v1/chat` calls — add Redis token bucket per IP/API key.

## Retry strategy gaps

- Yahoo retries exist; RSS does not exponential backoff globally.
- LLM calls lack jittered retries for 429/5xx.

## Reliability gaps

- Postgres migrations via `create_all` — migrate to Alembic revisioned migrations.
- No health dependency checks beyond `/health`.

## Data compliance

- No retention policy / GDPR erase hooks for chat tables.

## Advisory compliance

- Disclaimer included — wire jurisdiction-specific text + user acknowledgment tracking for production.

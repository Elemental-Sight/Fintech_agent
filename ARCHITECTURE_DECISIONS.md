# Architecture decisions (ADR-style)

## ADR-001 — Monolith-modular FastAPI service

**Decision:** Single deployable API with internal packages (`agents`, `adapters`, `orchestration`) instead of microservices.

**Why:** Fastest MVP iteration, simplest ops, meets `<5s` target when paired with caching.

**Tradeoff:** Shared memory means one bad adapter can impact all routes.

**Upgrade path:** Extract workers first (PDF ingestion), then optionally split read-heavy market paths behind a gateway.

---

## ADR-002 — Yahoo Finance as default OHLCV adapter

**Decision:** Normalize tickers to `{TICKER}.VN` and fetch daily bars via `yfinance` in a thread pool.

**Why:** Works without commercial contracts; adequate for MVP demos.

**Tradeoff:** Rate limits, delayed data, occasional gaps.

**Upgrade path:** Implement `VNDirectAdapter`, `SSIAdapter`, etc., conforming to `OHLCVProvider` protocol in `adapters/base.py`.

---

## ADR-003 — Deterministic indicators in pandas

**Decision:** Implement SMA/EMA/RSI/MACD with vectorized pandas ops instead of `pandas-ta`.

**Why:** Removes fragile binary deps across platforms while honoring “no LLM for math”.

**Tradeoff:** RSI uses simple rolling averages (not Wilder) — acceptable for MVP visuals.

**Upgrade path:** Swap internals with TA-Lib/pandas-ta inside `indicators/compute.py` only.

---

## ADR-004 — Redis + Postgres split

**Decision:** Redis for ephemeral caches; Postgres for sessions/messages only.

**Why:** Redis TTL aligns with market data volatility; Postgres keeps auditability for chat without storing OHLCV rows.

**Tradeoff:** Two infra dependencies.

**Upgrade path:** Redis Cluster; Postgres read replicas; optional separation of chat DB.

---

## ADR-005 — Grok via OpenAI-compatible HTTP

**Decision:** Thin `httpx` client hitting `/v1/chat/completions` with JSON responses for structured stages.

**Why:** Minimal SDK surface; easy provider swap.

**Tradeoff:** Provider-specific quirks (`response_format`) must be monitored.

**Upgrade path:** Abstraction interface `LLMClient` with Azure/OpenAI adapters.

---

## ADR-006 — Streamlit over Next.js for MVP UI

**Decision:** Minimal Streamlit chat shell.

**Why:** Lowest frontend effort; backend-first mandate.

**Tradeoff:** UX + embedding limits.

**Upgrade path:** Next.js dashboard consuming the same REST API.

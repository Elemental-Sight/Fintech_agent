# Architecture (MVP)

## ASCII diagram

```
Client (Streamlit) ──HTTP JSON──► FastAPI
                                   │
                     Router Agent (heuristic + optional Grok JSON)
                                   │
              ┌────────────────────┼────────────────────┐
              ▼                    ▼                    ▼
      Market Data Agent      News Agent           Report Agent
      (Yahoo + pandas)       (RSS + Grok φ)       (PDF/Grok φ)
              │                    │                    │
              └──────────── Redis cache / Postgres sessions ────┘
                                   │
                            Advisory Agent (Grok φ)
```

φ = LLM usage (summarization / classification / synthesis only — never for OHLCV math).

## Agent interaction (happy path)

1. **Router** builds `IntentPlan` (tickers, date window, indicators, flags).
2. **Market** (optional) pulls OHLCV via adapter → computes indicators → caches aggregates.
3. **News** (optional) pulls RSS → trims snippets → sentiment JSON (cached).
4. **Reports** (optional) stub or PDF text extraction → bullets JSON.
5. **Advisory** consumes **compact JSON facts only** → returns facts / assumptions / opinions.

## Caching (Redis)

| Key | TTL | Purpose |
|-----|-----|---------|
| `ohlcv:yahoo:{sym}:{start}:{end}` | 1h | Serialized OHLCV DataFrame |
| `meta:{sym}` | 24h | Yahoo metadata blob |
| `ind:{sym}:{hash(specs)}` | 1h | Serialized indicator snapshot |
| `news:{scope}:{hash}` | 30m | Article list + sentiment |
| `sent:{hash(text)}` | 24h | Sentiment classification |

## Token strategy

- Never embed raw OHLCV tables in prompts — only stats + last indicator values.
- Router uses **heuristics first**; Grok JSON router only if `XAI_API_KEY` is set.
- News sentiment batches many headlines into **one** structured call.
- Advisory is **one** synthesis call on truncated JSON (~12k chars max).

## Dependency graph (modules)

```
main ─► routes ─► orchestration.pipeline ─► agents ─► adapters / indicators / llm
                         │                       │
                         └── memory ─► postgres
                         └── redis (cache)
schemas ◄──► routes, agents
```

## Module profiles

| Area | CPU-bound | IO-bound | Token-expensive | Scaling-sensitive |
|------|-----------|----------|-----------------|-------------------|
| `indicators/compute.py` | Yes | No | No | Horizontal workers |
| `adapters/yahoo.py` | Some | Yes (network) | No | Rate limits |
| `agents/news.py` | Low | Yes | Yes (sentiment) | Batch + cache |
| `agents/advisory.py` | Low | Yes | Yes (synthesis) | Strong model, strict inputs |

## Future components (not in MVP)

- **Kafka**: market tick ingest / news fan-out.
- **Redis Streams**: job queues replacing inline `asyncio.gather` for heavy PDFs.
- **Vector DB**: issuer filings + broker research RAG.
- **Kubernetes**: scale API + workers independently once limits emerge.

## STEP 3 — MVP review (concise)

**Scaling bottlenecks:** synchronous Yahoo fetch per request (mitigated by Redis); Postgres session writes per chat turn.

**Token inefficiencies:** Router LLM duplicates work when heuristics suffice — disable key or prefer rules for known phrases.

**Latency:** Advisory waits for slowest retrieval; partial futures / streaming responses are future work.

**Security:** No auth, no tenant isolation, open CORS — dev only.

**Architecture weaknesses:** Single provider lock-in (Yahoo + xAI); RSS URLs require ops tuning.

Critical refactors were **avoided** for MVP; see `TODO_PRODUCTION.md` for hardening order.

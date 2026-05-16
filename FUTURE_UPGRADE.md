# Future upgrade plan

## Current MVP limitations

- Yahoo-only OHLCV; no licensed Vietnam venue feed.
- RSS ingestion without durable crawling or deduplication beyond link hashes.
- Reports rely on stub text unless `REPORT_PDF_URL` is manually supplied.
- Session summarization truncates assistant output — no vector memory.

## Scaling bottlenecks

- Yahoo Finance threadpool calls — introduce circuit breakers and shared rate-limit buckets per IP.
- Redis single instance — becomes hotspot under burst traffic.
- Postgres writes per chat message — batch or async queue if chat volume grows.

## Microservice split candidates

| Candidate service | Trigger |
|-------------------|---------|
| `ingestion-worker` | PDF/report pipelines exceed HTTP timeouts |
| `market-gateway` | Multiple licensed feeds + normalization complexity |
| `news-enricher` | NLP queue depth grows beyond Redis TTL usefulness |

## Vector DB integration points

- Embed chunked broker PDFs + issuer disclosures after OCR.
- Store embeddings keyed by `{tenant_id, ticker, doc_hash}`.

Attach vector retrieval **before** Advisory agent — facts JSON gains `retrieved_chunks[]`.

## Realtime streaming upgrades

- Replace polling Yahoo with websocket vendor feeds (when licensed).
- Stream partial Advisory tokens over WebSockets/SSE for perceived latency wins.

## Authentication upgrade path

- API keys per tenant → OAuth2 broker → optional mTLS for institutional lanes.

## Observability upgrade path

- OpenTelemetry traces around each agent boundary.
- Structured logs with `session_id`, `plan_hash`, cache hit flags.

## Institutional analytics upgrade path

- Batch jobs (Airflow/Dagster) computing cross-sectional factors nightly.
- Dedicated OLAP (BigQuery/ClickHouse) fed from Kafka topics.

## Technology anchors (future only)

- **Kafka:** vendor ticks, news firehose, audit trail.
- **Redis Streams:** durable queue for PDF parsing jobs.
- **Vector DB:** Pinecone/Weaviate/pgvector for research RAG.
- **Airflow:** scheduled ingestion reconciliations.
- **Kubernetes:** scale API vs workers independently once metrics justify ops cost.
- **GPU inference:** only if hosting local embedding/rerank models.

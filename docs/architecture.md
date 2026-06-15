# StockSense TW — Architecture

## End-to-end data flow

```mermaid
flowchart LR
    subgraph Sources
        FM[FinMind API\nTWSE/TPEX data]
        SD[(Offline FinMind\nsnapshot.json)]
    end

    subgraph Ingestion
        P[Producer\nstocksense-ingest]
    end

    subgraph "Message Queue (Redpanda / Kafka API)"
        T1[[topic: stock.metrics.raw]]
        T2[[topic: user.interactions]]
    end

    subgraph "Stream + batch processing"
        C1[Metrics consumer\nupsert prices+metrics]
        C2[Sentiment consumer\nwindowed aggregation]
        C3[Refinement layer\ncross-sectional ranks,\nmomentum, vol, range]
    end

    subgraph "Storage (Postgres)"
        DB[(stock_prices\nstock_metrics\nstock_features\ninteractions\nstock_sentiment)]
    end

    subgraph Delivery
        API[FastAPI]
        UI[Streamlit dashboard]
    end

    USER((Retail investor))
    CLAUDE{{Claude\nuser's own key}}

    FM --> P
    SD --> P
    P -->|price + metric msgs| T1
    T1 --> C1 --> DB
    DB --> C3 --> DB
    API -->|read metrics/prices/features/sentiment| DB
    UI -->|HTTP| API
    USER -->|questionnaire + BYO key| UI
    API -->|metrics + user inputs| CLAUDE
    CLAUDE -->|structured analysis + sentiment| API
    API -->|anonymized interaction| T2
    T2 --> C2 --> DB
    API -->|crowd sentiment| UI --> USER
```

## ASCII fallback

```
 FinMind API ─┐
              ├─► Producer ─► [Kafka: stock.metrics.raw] ─► Metrics consumer ─► Postgres
 sample.json ─┘                                                                  ▲  │ ▲
                                       Refinement layer (batch): ────────────────┘  │ │
                                       cross-sectional ranks, momentum, vol ─────────┘ │
 Retail user ─► Streamlit ─HTTP─► FastAPI ─reads metrics/prices/features/sentiment─────┘
      ▲   │                         │                                                  │
      │   └─ questionnaire + BYO ───┤                                                  │
      │                             ├─► Claude (user's key) ─► structured analysis ────┤
      │                             │       (grounded in refined signals)              │
      └──── crowd sentiment ◄───────┤                                                  │
            + B2B data feed         └─► [Kafka: user.interactions] ─► Sentiment ───────┘
                                                                       consumer
                                                                    (windowed agg)
```

## Why these components (course tooling)

| Layer | Choice | Why |
|---|---|---|
| **Ingestion** | Python producer (FinMind live / committed snapshot) | Decoupled from storage; idempotent keys per ticker |
| **Message queue** | Redpanda (Kafka API) | Decouples ingest/serve/aggregate; single-binary, laptop-friendly; identical client code to Kafka |
| **Stream processing** | Two Python consumers | One materializes the metric/price store; one does **windowed sentiment aggregation** on each new interaction |
| **Batch refinement** | `features.py` (`stocksense-build-features`) | **Cracks the crude:** turns raw prices+metrics into derived signals — cross-sectional percentile ranks across the universe, momentum, volatility, range position. Runs as a batch (cross-sectional ranks need all stocks at once) and is auto-triggered, debounced, by the metrics consumer so the layer stays fresh under live ingestion |
| **SQL store** | Postgres | Relational metrics/prices + JSONB `extra` for schema-flexible metric context; serves low-latency reads |
| **Delivery** | FastAPI + Streamlit | API as a clean contract; Streamlit for an all-Python, easy-to-run demo UI |
| **Intelligence** | Claude (BYO key) | Turns numbers + user context into a personalized, interpretable analysis; structured output doubles as the sentiment signal |

## The data-refinement chain (why this isn't an LLM wrapper)

Raw data has no value; value emerges from **refinement**. Two refinement stages
sit between the public inputs and the customer, and both produce things a user
*cannot* get by pasting raw numbers into an LLM:

1. **Feature refinement (batch):** the price series + the whole tracked universe
   are processed into derived signals — percentile ranks vs peers (valuation,
   yield, growth, momentum), realized volatility, trend, 52-week range position.
   These require cross-stock processing, not a single lookup. They feed the
   analysis prompt, so the LLM reasons over *our* signals, not commodity numbers.
2. **Interaction refinement (stream):** anonymized interactions are aggregated
   into per-ticker sentiment + behavior (mood, momentum, crowd-vs-model gap,
   contrarian flags, the objective/risk mix of who's interested). This dataset
   doesn't exist cleanly anywhere and grows more valuable with usage.

## The two value loops

1. **Personalization loop (per user) — the funnel.** refined signals + metrics +
   (objective, risk, belief) → Claude → a tailored, plain-language analysis
   grounded in signals a basic app doesn't expose. *Raises interpretability for
   one user; also the mechanism that collects the data for loop 2.*
2. **Aggregation loop (across users) — the data asset.** every analysis emits an
   anonymized interaction → windowed aggregation → a **real-time market-mood +
   behavioral dataset**, exposed as a B2B feed (`/sentiment/feed`, CSV).
   *Monetizes the aggregate — value no single user can produce alone, and a data
   network-effect moat a feature-copy doesn't replicate.*

## Scalability sketch (10×–100×)

- **Ingestion:** partition the watchlist across producer instances; FinMind calls are independent per ticker.
- **Queue:** topics are partitioned by `stock_id`; add partitions + consumer-group members to scale consumers horizontally with preserved per-ticker ordering.
- **Stream processing:** the windowed aggregation is per-ticker and commutative; at 100× swap the per-event recompute for a true streaming framework (Spark Structured Streaming / Flink) doing tumbling/sliding windows, or precompute incremental aggregates.
- **Storage:** reads are the hot path; add read replicas and cache the "top metrics" + "sentiment" responses (e.g. Redis) since they change at most per ingest/interaction. Partition `stock_prices` by date.
- **LLM cost:** BYO-key pushes the dominant variable cost onto the user; the platform's own cost is near-zero per query. A managed tier would use prompt caching on the stable system prompt to cut input cost.

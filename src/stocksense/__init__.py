"""StockSense TW — agentic Taiwan-stock analytics platform.

Packages:
    config            Central settings loaded from environment / .env
    db                Postgres helpers (connection, upserts, queries)
    kafka_io          Thin producer/consumer wrappers over confluent-kafka
    watchlist         Default tracked tickers + display names
    ingestion         FinMind -> Kafka producer
    stream            Kafka -> Postgres consumers (metrics sink, sentiment aggregator)
    api               FastAPI delivery layer + Claude analysis agent
    ui                Streamlit dashboard
    demand            Real demand evidence (public-data findings, App Store
                      reviews/ratings, competitor pricing) + reproducible collectors
"""

__version__ = "0.1.0"

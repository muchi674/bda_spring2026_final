"""Central configuration, loaded once from the environment (and .env if present).

Every other module imports `settings` from here so there is a single source of
truth for connection strings, topic names, and defaults.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the repository root if it exists. Real environment variables
# always take precedence over the file.
_REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_REPO_ROOT / ".env", override=False)


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


_DEFAULT_WATCHLIST = "2330,2317,2454,2603,2882,3008,2412,1303,2881,3037"


@dataclass(frozen=True)
class Settings:
    # Kafka / Redpanda
    kafka_bootstrap_servers: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
    topic_metrics_raw: str = os.getenv("TOPIC_METRICS_RAW", "stock.metrics.raw")
    topic_interactions: str = os.getenv("TOPIC_INTERACTIONS", "user.interactions")

    # Postgres
    pg_host: str = os.getenv("POSTGRES_HOST", "localhost")
    pg_port: int = int(os.getenv("POSTGRES_PORT", "5432"))
    pg_db: str = os.getenv("POSTGRES_DB", "stocksense")
    pg_user: str = os.getenv("POSTGRES_USER", "stocksense")
    pg_password: str = os.getenv("POSTGRES_PASSWORD", "stocksense")

    # FinMind ingestion
    finmind_token: str = os.getenv("FINMIND_TOKEN", "")
    watchlist: list[str] = field(
        default_factory=lambda: _split_csv(os.getenv("WATCHLIST", _DEFAULT_WATCHLIST))
    )

    # LLM agent
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    default_llm_model: str = os.getenv("DEFAULT_LLM_MODEL", "claude-opus-4-8")

    # API
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    api_base_url: str = os.getenv("API_BASE_URL", "http://localhost:8000")

    @property
    def pg_dsn(self) -> str:
        return (
            f"host={self.pg_host} port={self.pg_port} dbname={self.pg_db} "
            f"user={self.pg_user} password={self.pg_password}"
        )


settings = Settings()

# Directory holding the SQL schema and offline sample data shipped with the package.
DATA_DIR = Path(__file__).resolve().parent / "data"

-- StockSense TW — Postgres schema
-- Applied automatically by docker-compose (mounted into the postgres init dir)
-- and idempotently by the consumers on startup (db.ensure_schema()).

-- ───────────────────────────────────────────────────────────────────────────
-- Raw-ish landing tables written by the stream consumers from Kafka.
-- ───────────────────────────────────────────────────────────────────────────

-- Daily price bars per ticker.
CREATE TABLE IF NOT EXISTS stock_prices (
    stock_id    TEXT        NOT NULL,
    trade_date  DATE        NOT NULL,
    open        DOUBLE PRECISION,
    high        DOUBLE PRECISION,
    low         DOUBLE PRECISION,
    close       DOUBLE PRECISION,
    volume      BIGINT,
    ingested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (stock_id, trade_date)
);

-- The "top metrics" snapshot per ticker. One row per (stock_id, metric_key),
-- always reflecting the latest value the pipeline has seen. Stored long/tidy so
-- new metrics can be added without schema migrations; JSONB `extra` carries any
-- metric-specific context (units, as-of date, source).
CREATE TABLE IF NOT EXISTS stock_metrics (
    stock_id    TEXT        NOT NULL,
    metric_key  TEXT        NOT NULL,
    metric_label TEXT       NOT NULL,
    value       DOUBLE PRECISION,
    unit        TEXT,
    as_of       DATE,
    rank        INT         NOT NULL DEFAULT 100,  -- lower = more important; drives "top N"
    extra       JSONB       NOT NULL DEFAULT '{}'::jsonb,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (stock_id, metric_key)
);

-- ───────────────────────────────────────────────────────────────────────────
-- Refinement layer: derived signals computed from the raw prices + metrics.
-- This is the "crack the crude" stage — cross-sectional percentile ranks,
-- momentum, volatility, range position, etc. None of these can be read off a
-- public data portal or reproduced by pasting raw numbers into an LLM, because
-- they require processing the price series AND ranking across the whole tracked
-- universe. Stored long/tidy (one row per signal) like stock_metrics.
CREATE TABLE IF NOT EXISTS stock_features (
    stock_id       TEXT        NOT NULL,
    feature_key    TEXT        NOT NULL,
    feature_label  TEXT        NOT NULL,
    value          DOUBLE PRECISION,
    display        TEXT,                       -- pre-formatted value for the UI
    interpretation TEXT,                       -- one-line plain-language meaning
    rank           INT         NOT NULL DEFAULT 100,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (stock_id, feature_key)
);

-- ───────────────────────────────────────────────────────────────────────────
-- Product data: anonymized user interactions and the real-time sentiment
-- aggregates derived from them (the "premium" data product).
-- ───────────────────────────────────────────────────────────────────────────

-- One row per analysis the agent produced. The user's API key is NEVER stored;
-- only their structured inputs and the model's structured sentiment output.
CREATE TABLE IF NOT EXISTS interactions (
    id              BIGSERIAL   PRIMARY KEY,
    event_id        TEXT        UNIQUE,          -- idempotency key from the producer
    stock_id        TEXT        NOT NULL,
    objective       TEXT,                        -- e.g. long_term_growth, income, short_term_trade
    risk_tolerance  TEXT,                        -- low / medium / high
    user_belief     TEXT,                        -- bullish / bearish / neutral (what the user thinks)
    model           TEXT,
    sentiment_label TEXT,                        -- bullish / bearish / neutral (the model's read)
    sentiment_score DOUBLE PRECISION,            -- -1.0 .. +1.0
    confidence      DOUBLE PRECISION,            -- 0.0 .. 1.0
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_interactions_stock_time
    ON interactions (stock_id, created_at DESC);

-- Rolling per-ticker sentiment, recomputed by the sentiment consumer on every
-- new interaction. This is what the premium dashboard / data feed reads.
CREATE TABLE IF NOT EXISTS stock_sentiment (
    stock_id            TEXT        PRIMARY KEY,
    window_interactions INT         NOT NULL DEFAULT 0,   -- # interactions in the rolling window
    avg_sentiment       DOUBLE PRECISION,                 -- mean model sentiment score
    bullish_share       DOUBLE PRECISION,                 -- fraction labeled bullish
    bearish_share       DOUBLE PRECISION,
    neutral_share       DOUBLE PRECISION,
    user_vs_model_gap   DOUBLE PRECISION,                 -- mean(user belief) - mean(model) : crowd over/under-confidence
    avg_confidence      DOUBLE PRECISION,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Richer aggregate fields (added idempotently so existing DBs upgrade cleanly).
-- These turn the sentiment row into a behavioral data product, not just a mood gauge.
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS top_objective     TEXT;
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS top_risk          TEXT;
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS sentiment_recent  DOUBLE PRECISION;  -- newest half of window
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS sentiment_prior   DOUBLE PRECISION;  -- older half
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS sentiment_momentum DOUBLE PRECISION; -- recent - prior
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS contrarian        TEXT;              -- crowd-vs-model divergence flag
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS objective_mix     JSONB DEFAULT '{}'::jsonb;
ALTER TABLE stock_sentiment ADD COLUMN IF NOT EXISTS risk_mix          JSONB DEFAULT '{}'::jsonb;

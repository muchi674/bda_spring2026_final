# StockSense TW — Designing a System That Monetizes Data

**Big Data Systems · Spring 2026 · National Taiwan University — Final Project**

- **Student ID:** R14922185
- **GitHub repository:** <https://github.com/muchi674/bda_spring2026_final>

> **What it is, in one sentence.** StockSense TW turns the metrics a Taiwanese
> retail investor already half-ignores into a *personalized, plain-language*
> analysis tailored to their goal, risk tolerance, and their own thesis — then
> resells the *aggregate* of those interactions as a real-time market-mood signal.

This report is written to be read alongside the repository: the README explains
how to run the system, `docs/architecture.md` holds the architecture diagram, and
`demand/` holds the real public data, sources, and reproducible collectors behind
the evidence in §2.

---

## 1. Target customer

**Primary wedge:** *young Taiwanese retail investors — the **under-30** cohort the
official statistics track — who already trade through a mobile broker app but feel
they are "investing blind".*

This is a large, fast-growing, and specific segment (figures sourced and verified
in §2): under-30s were **68.54%** of December 2024 net new brokerage accounts and
grew **+32% YoY**, **~2.2 million** under-30s now hold accounts (17% of all
natural-person accounts), and **over 1 million** under-30s actively traded in
Q1 2025 *(TWSE/TDCC, 2024–2025)*. These users are digitally native, comfortable
paying small monthly fees for apps, and — crucially — **under-served by their
current tools** (the broker apps they rely on average just ★3.13 on the App
Store; see §2.3).

**The job they are trying to do today.** "I want to decide whether this stock is
right for *me* and my situation, without needing a finance degree." Today they
cobble this together from:

- their broker app (永豐金, 富邦, 國泰, 玉山富果, …) — shows price, KD, PER, but
  does not interpret them;
- free data portals (Goodinfo, Anue) — more numbers, still no interpretation;
- forums (PTT Stock, Dcard 理財, Mobile01) — opinions and herd behavior, no
  structured personal analysis;
- generic LLM chatbots (ChatGPT / Claude) — but they don't know which numbers
  matter, how to frame the question, or how their stock compares to its peers, so
  they get a generic answer about whatever they happened to paste in.

**Why we are a better answer than the status quo.** Incumbents compete on
*more data*; StockSense competes on *interpretation tailored to the individual*,
and it does two things a user cannot easily assemble alone:

1. **Personalization.** It asks the three questions that actually change the
   answer — objective, risk tolerance, and the user's own belief — and engages
   with the user's thesis instead of ignoring it.
2. **Refined, non-obvious inputs.** It grounds the explanation not in raw numbers
   anyone can read, but in signals our pipeline computes: where the stock's
   valuation, yield, growth and momentum rank *across the whole tracked universe*
   (cross-sectional percentiles), plus momentum, volatility and 52-week range
   position derived from the price history.

The second point is also the direct answer to *"why not just ask ChatGPT?"*: a
chatbot handed the public numbers cannot produce peer-relative ranks or process a
price series — those require our cross-stock, time-series refinement layer
(§3.2). StockSense is the missing layer between "a wall of numbers" and "a
decision I understand."

**Who we are *not* targeting (and why that's deliberate):** professional/active
traders (served by XQ-class terminals), and passive index investors (served by
robo-advisors). The wedge is the large middle: engaged-but-uncertain retail
investors who want to make their *own* decisions but lack interpretation.

**Second customer — the data buyer, and why the first customer creates them.**
Every personalized analysis emits an anonymized interaction; aggregated across
users, these become a per-ticker **market-mood and behavioral dataset** (average
sentiment, sentiment momentum, the crowd-vs-model "over-confidence" gap,
contrarian flags, and the objective/risk mix of who is interested) that does not
exist cleanly anywhere else. That dataset is a second product — saleable to media
desks, brokers, and funds (retail sentiment is a recognized contrarian input) as
a feed or embedded widget (the system already exposes it at `/sentiment/feed`,
JSON/CSV). The relationship is deliberate: **the consumer wedge is the acquisition
funnel that manufactures the proprietary dataset the second customer pays for**,
and that dataset compounds with usage — a data network effect a feature-copy by an
incumbent cannot replicate (see §3.5).

---

## 2. Evidence of demand and willingness to pay

> **A note on method and honesty.** We did **not** run a survey — so this report
> contains **no survey numbers**. The evidence below comes from *real public data*:
> official TWSE/TDCC market statistics (gathered via a multi-source web-research
> pass in which every quantitative claim was adversarially verified and kept only
> if it survived a 3-vote check), Apple App Store ratings/reviews we collected
> through Apple's public APIs, and competitor prices checked against each vendor's
> own page. Every figure carries a source and date; items we could not verify are
> flagged as such. Full URLs are in `demand/public_data/sources.csv`; the
> reproducible collectors/scripts are under `demand/`. (A designed survey
> instrument exists in `demand/survey/instrument.md` as planned future primary
> validation — it has not been fielded, so we report nothing from it.)

#### 2.1 The target segment is large and the fastest-growing in the market
Official TWSE/TDCC data (relayed by CTEE/CNA/TDCC) shows young investors driving
account growth:

- Under-30s were **68.54%** of December 2024 *net new* account openings, and
  under-30 openings grew **+32% YoY** in 2024 — the highest of any age band
  *(TWSE via CTEE, 2025-01-03; CNA, 2025-05-06)*.
- As of March 2025, **~2.2 million (17%)** of ~13.26M natural-person accounts were
  under-30, and by end-2023 the cumulative 20–30 cohort passed **50% of its
  population** for the first time *(TWSE via CNA, 2024-01-02 & 2025-05-06)*.
- **Over 1 million** under-30s actively traded in Q1 2025 *(TWSE market_insights,
  2025-05-14)*. The total market reached **13.77M** accounts by end-2025
  *(TWSE via CNA, 2026-01-02)*.

This is a precise, large, fast-growing wedge — not "everyone who invests."
*(Caveat: the 0–19 band is partly guardian-opened minor accounts; "new openings"
are net figures.)*

#### 2.2 A decision-support gap is visible in behavior (indirect)
- In Q1 2025 under-30s were **~21% of traders but only ~5% of trading value** —
  many small, active positions *(TWSE via CNA, 2025-05-06)*.
- Among under-30s, **34.15%** use dollar-cost-averaging and **5.1%** day-trade;
  market-wide day trading runs **>110k accounts/day, >30% of value**
  *(TWSE market_insights; SKIS/UDN)*.

A very large, very active young cohort holding thin, often speculative positions
is *consistent with* a need for better interpretation and decision support.
**This is indirect evidence:** we did **not** find a direct financial-literacy
survey (or citable PTT/Dcard-reliance data) quantifying the comprehension gap, so
we do not assert it — validating it directly is the purpose of the unfielded
survey instrument.

#### 2.3 App Store reception — real ratings and reviews we collected
Via Apple's public APIs (`demand/reviews/`, collected 2026-06-15):

- Dedicated **data/analysis apps average ★4.60 across ~173,000 ratings** (三竹股市
  ★4.76/123,966; 籌碼K線 ★4.72/48,056; 股市爆料同學會 ★4.66/31,977) — heavy,
  enthusiastic demand for tools *beyond* a broker's raw quotes.
- **Broker trading apps average ★3.13**, several poorly rated (玉山 E-Trader ★1.82,
  富邦 e點通 ★2.14).
- Of **2,622** collected reviews, the dominant complaints are stability,
  order/login and usability/complexity; a **smaller but real novice comprehension
  gap** appears (jargon, "don't know how to use"). *Honestly,* the literal "won't
  explain the metrics" complaint is a minority — and the crash/execution pains are
  ones StockSense does **not** fix (we are not a broker). What the data supports is
  a comprehension/usability barrier for novices plus a proven appetite for
  analysis tools — the slice we target.

#### 2.4 Willingness to pay — verified competitor pricing
Checked against each vendor's page (2026-06-15):

- **CMoney 籌碼K線:** NT$4,680/yr (≈NT$390/mo) or NT$2,880/6-mo *(cmoney.tw)*.
- **XQ 全球贏家 (嘉實):** modules **NT$500–1,000/mo** *(xq.com.tw/annualplan)*.
- **TradingView (TW):** USD **$12.95–$199.95/mo** billed annually *(tw.tradingview.com/pricing)*.

Taiwanese investors already pay **~NT$390–1,000/mo** for serious analysis tools.
By our qualitative read of the products surveyed, interpretation is generic and
**none personalize** to the user's goal/risk/belief. StockSense's **NT$99–199/mo
(or near-zero with BYO-key)** sits below that band while adding the missing
interpretation + personalization layer.

#### 2.5 The premium data product has real analogues
A retail-sentiment signal is a proven, durable concept: the **AAII Investor
Sentiment Survey** has run since **1987** *(aaii.com)*, and **LSEG MarketPsych**
sells NLP-driven sentiment data (2M+ items/day) B2B to funds and banks
*(marketpsych.com / lseg.com)*. We found **no Taiwan-specific** retail-sentiment
feed — i.e. the aggregate StockSense would generate does not appear to exist
locally, which is the opening for the premium product.

#### 2.6 What the evidence justifies
A defensible, conservative read: an **enormous, fast-growing young cohort**
(>1M active under-30 traders) that already **pays NT$390–1,000/mo** for analysis
tools and shows **behavioral signs of a decision-support gap**, served by
incumbents that don't interpret or personalize. That supports a low paid tier
(below the incumbent band) plus a near-zero-cost BYO-key freemium funnel, and a
genuinely novel B2B sentiment dataset. **What we have not yet proven** (and would
validate before scaling): the comprehension gap *directly* (via the survey) and
exact paid-conversion/ARPU — we make no fabricated WTP claim here.

---

## 3. System design (technical system)

The end-to-end flow is shown below. Two refinement stages sit between the public
inputs and the customer: a **batch feature layer** (raw prices/metrics → cross-
sectional signals) and a **streaming aggregation layer** (interactions → the
sentiment data asset), both anchored on a shared Postgres store.

![StockSense TW end-to-end architecture](architecture.svg)

### 3.1 Data sources (ingestion)
- **FinMind API** (`stocksense-ingest --live`) — free, Taiwan-specific TWSE/TPEX
  data: daily OHLCV, PER/PBR/dividend yield, monthly revenue (→ YoY). Fetched per
  ticker, rate-limited politely. Verified live (no token needed): e.g. TSMC at
  NT$2,310, P/E 31.1, yield 0.95% on the snapshot date.
- **Bundled offline dataset** (`--sample`, default) — a **real FinMind snapshot**
  of the watchlist (committed JSON, dated), so the whole system runs accurately
  with no network or token. Refresh with `scripts/snapshot_finmind.py`.
- **User-generated data** — every analysis interaction (anonymized) is itself an
  ingested data source that feeds the sentiment product.

### 3.2 Storage & processing (course tooling)
- **Message queue — Redpanda (Kafka API).** Two topics (`stock.metrics.raw`,
  `user.interactions`) decouple ingestion, storage, and aggregation; messages are
  keyed by `stock_id` to preserve per-ticker ordering and enable partition-level
  scaling. Identical client code would run against a full Kafka cluster.
- **Stream processing — two consumers.** (1) a *metrics sink* that upserts prices
  and metrics into Postgres; (2) a *sentiment aggregator* that, on every new
  interaction, recomputes a **rolling windowed aggregate** per ticker (avg
  sentiment, sentiment momentum, bullish share, a crowd-vs-model "over-confidence
  gap", contrarian flags, and the objective/risk mix of interested users). This is
  the stream-processing core of the data product.
- **Batch refinement — the "crack the crude" stage.** A feature layer
  (`features.py`) turns the raw price series + metrics into **derived signals**:
  cross-sectional percentile ranks across the whole tracked universe (valuation,
  dividend yield, revenue growth, momentum), realized volatility, trend vs moving
  average, and 52-week range position. These require *processing* (a time series)
  and *cross-stock ranking* — they are **not** readable off a free data portal and
  **cannot** be reproduced by pasting raw numbers into an LLM. It runs as a batch
  (percentiles need every stock at once) and is auto-triggered (debounced) by the
  metrics consumer so it stays fresh under live ingestion.
- **SQL store — Postgres.** Relational tables for prices, metrics (long/tidy with
  a JSONB `extra` column so new metrics need no migration), the derived
  `stock_features` signals, interactions, and the materialized `stock_sentiment`
  aggregate. Serves all low-latency reads.

### 3.3 Intelligence (the agentic layer)
The `/analyze` endpoint composes a prompt from the stored top-10 metrics, the
**refined signals** from §3.2, and the user's three answers, then calls **Claude**
(default `claude-opus-4-8`) with the user's **own API key (BYO)**. Because the
prompt is grounded in our derived signals (peer-relative percentiles, momentum,
range position), the output is *not* reproducible by a user with a generic chatbot
and the public numbers — the data refinement is what the model reasons over. **Structured outputs** return one JSON object
carrying both the human-facing `analysis_markdown` *and* a machine-readable
sentiment read — so a single call powers both value loops. The system prompt
forces the model to ground claims in the supplied numbers, engage with the user's
thesis, stay balanced, and **never issue a buy/sell directive** (it provides
education, not regulated advice). The key is used per request and never stored.

### 3.4 Delivery
- **FastAPI** — a clean HTTP contract: `/stocks`, `/stocks/{id}/metrics`,
  `/stocks/{id}/features` (the refined signals), `/analyze`, `/sentiment`, and the
  B2B `/sentiment/feed(.csv)` data feed; self-documented at `/docs`.
- **Streamlit dashboard** — the customer surface: per-stock metrics + refined
  signals + price chart, the questionnaire + analysis, and the premium "Market
  mood" tab (with the data-feed download).

### 3.5 How data becomes value (and why this is not an LLM wrapper)
An early version of this system was, fairly, just a wrapper: it piped *commodity*
public metrics straight to an LLM, adding nothing a user couldn't do themselves.
We deliberately redesigned around two **refinement** stages, because "raw data has
no value — value emerges from refinement":

- **Feature refinement (batch, §3.2)** makes loop 1 defensible: the analysis is
  grounded in peer-relative percentiles, momentum, and volatility that require
  cross-stock processing. A user with a chatbot and the public numbers cannot
  reproduce it.
- **Interaction refinement (stream)** *is* the product: the aggregated
  sentiment/behavioral dataset (mood, momentum, crowd-vs-model gap, contrarian
  flags, who-is-interested mix) does not exist cleanly elsewhere.

This yields two loops with a clear monetization story:

1. **Personalization loop (per user) — the acquisition funnel.** refined signals
   + metrics + (objective, risk, belief) → a tailored, interpretable explanation.
   It is valuable to a single user on day one *and* it is the mechanism that
   collects the interaction data for loop 2. We monetize it modestly (a low paid
   tier; near-zero cost on BYO-key).
2. **Aggregation loop (across users) — the data asset and the moat.** anonymized
   interactions → a real-time market-mood + behavioral dataset, exposed as a B2B
   feed (`/sentiment/feed`, CSV) saleable to media, brokers, or funds (retail
   sentiment is a known contrarian input). This is a **data network effect**:
   it compounds with usage and a feature-copy by an incumbent does not replicate
   it. The honest framing of the business is therefore *loop 1 manufactures the
   proprietary dataset that loop 2 sells.*

### 3.6 Scalability & cost (10×–100×)
- Partition the watchlist across producers; add topic partitions + consumer-group
  members to scale consumers horizontally with preserved per-ticker ordering.
- At 100×, replace the per-event recompute with a true streaming framework
  (Spark Structured Streaming / Flink) doing sliding/tumbling windows, or
  incremental aggregates.
- Reads dominate: add Postgres read replicas and cache the (slowly-changing) "top
  metrics" and "sentiment" responses (e.g. Redis); partition `stock_prices` by
  date.
- **LLM cost:** BYO-key pushes the dominant variable cost onto the user, so our
  per-query cost is near zero; a managed tier would use prompt caching on the
  stable system prompt to cut input cost.

### 3.7 Reproducibility & verification
The repository installs as a package (`pip install -e .` via conda or venv),
ships `docker-compose.yml` for the infra, and a one-command launcher
(`scripts/run_local.sh`). The full pipeline (ingestion → Kafka → consumer →
Postgres → batch refinement → API → sentiment aggregation) has been run and
verified end-to-end on both the bundled FinMind snapshot and live FinMind data;
see the README for exact commands.

---

## 4. Go-to-market difficulties

**Trust & adoption.** Finance is trust-sensitive and we are an unknown brand. We
mitigate by (a) being explicitly *educational, not advisory* — the agent never
issues buy/sell calls — which lowers both regulatory and trust risk; (b) always
showing the *numbers behind* every statement (interpretation, not a black-box
signal); and (c) letting users BYO their own LLM key, so they trust the model
vendor, not just us.

**Data-acquisition cost & risk.** FinMind's free tier covers the MVP; at scale we
would license a paid data feed (TEJ, or exchange data) — a known, budgetable
cost. Our demand evidence used only **public** sources (Apple's public iTunes/RSS
APIs and official TWSE/TDCC statistics), not HTML scraping; any future forum-based
sentiment ingestion (PTT/Dcard/Mobile01) would have to respect each site's
`robots.txt` and ToS.

**Legal & privacy (PDPA / regulatory).** Taiwan's PDPA governs personal data: we
store **no API keys** and only **anonymized** interaction attributes (no
identity), and the sentiment product is aggregate-only. Positioning the product
as financial *education* (not 投顧/advice) keeps us outside the FSC's
investment-advisory licensing regime — a boundary we must respect carefully in
marketing copy. LLM-generated text carries hallucination risk, mitigated by
grounding-in-metrics prompts and prominent disclaimers.

**Cold-start / chicken-and-egg.** The premium sentiment product needs interaction
volume to be meaningful. We bootstrap with the free, BYO-key personalization tier
(which is valuable to a single user *on day one*, independent of network effects)
and only surface sentiment once a ticker crosses a minimum interaction threshold.

**Competition & moat.** Incumbents have data and distribution; they could add an
"explain" button. Our defensibility is the **aggregated sentiment dataset** — a
data network effect that compounds with usage and that a feature-copy doesn't
replicate — plus the BYO-key cost structure that lets us undercut on price.

**Unit economics.** With BYO-key, marginal cost per analysis is ~zero (the user
pays the LLM). A managed paid tier priced **below the incumbent NT$390–1,000/mo
band** (§2.4) — say NT$99–199/mo — must cover LLM + infra. Because the BYO-key
freemium tier has near-zero variable cost, the model reaches contribution-positive
at modest scale, with infra (Redpanda + Postgres + a small API/UI host) as the
main fixed cost. *We make no paid-conversion or ARPU claim — that requires the
primary validation we have not yet run (§2.6).*

---

## 5. Rubric mapping

| Rubric criterion | Where addressed |
|---|---|
| Target customer (20%) | §1 |
| Demand evidence & data-acquisition (25%) | §2 + real public data, sources & reproducible collectors in `demand/` |
| Technical system & implementation (40%) | §3 + the repository (installable package, docker-compose, verified E2E) |
| Writing, diagrams, presentation (15%) | this report + `docs/architecture.md` |
| Bonus: go-to-market difficulties (+10%) | §4 |

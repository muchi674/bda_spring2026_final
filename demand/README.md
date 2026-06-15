# Demand Evidence & Data-Acquisition Process

This folder documents how we went from an idea ("young Taiwanese investors are
under-served by tools that show numbers but don't interpret them") to a
**defensible, cited claim about demand and willingness to pay**, using **real
public data only**.

> **Honesty note.** We did **not** run a survey, so the project reports **no
> survey numbers**. An earlier draft used synthetic/simulated data; that has been
> removed. Everything cited now comes from real public sources, and anything we
> could not verify is flagged as such.

## Evidence streams

The first four are **real data we collected**; the survey is a **designed
instrument we have not run** (listed as the planned next step, not as evidence).

| Stream | What it shows | Artifact / script |
|---|---|---|
| **Official market statistics** *(real)* | Size & explosive growth of the young-investor segment | `public_data/findings.md` + `public_data/sources.csv` |
| **App Store ratings + reviews** *(real)* | How incumbents are received; appetite for analysis tools; the novice comprehension gap | `reviews/fetch_app_ratings.py`, `reviews/fetch_appstore_reviews.py` → `reviews/analyze_reviews.py` |
| **Competitor pricing** *(real)* | Willingness-to-pay band (verified against vendor pages) | `competitors/competitors.csv` → `competitors/pricing_benchmark.py` |
| **Comparable sentiment products** *(real)* | That a retail-sentiment data product is viable (AAII, MarketPsych) | `public_data/findings.md` §5 |
| **Survey instrument** *(designed, NOT fielded — not evidence)* | Planned primary validation of the comprehension gap | `survey/instrument.md` |

## Reproduce

```bash
# Real App Store evidence (fetches from Apple's public APIs, then analyzes)
python demand/reviews/fetch_app_ratings.py
python demand/reviews/fetch_appstore_reviews.py
python demand/reviews/analyze_reviews.py

# Verified competitor pricing benchmark
python demand/competitors/pricing_benchmark.py

# The official-statistics findings (with source URLs) are written up in:
#   demand/public_data/findings.md   (sources in demand/public_data/sources.csv)
```

The analysis scripts use only the Python standard library. The fetch scripts use
`requests` (a project dependency). Committed copies of the fetched data
(`reviews/app_ratings_tw.csv`, `reviews/appstore_reviews_tw.csv`) let the analysis
run offline; re-fetch to refresh.

## Headline findings (real, cited — see `public_data/findings.md`)

- Under-30s were **68.54%** of Dec-2024 net new brokerage accounts and grew
  **+32% YoY**; **~2.2M** under-30s hold accounts; **>1M** actively traded in
  Q1 2025 *(TWSE/TDCC)*.
- Behavioral decision-support signal: under-30s are **~21% of traders but ~5% of
  value** (many small, active positions); day-trading is **>30% of market value**
  *(TWSE; indirect evidence — no direct literacy survey found)*.
- App Store: dedicated **analysis apps average ★4.60 over ~173k ratings** vs
  **broker apps ★3.13**; across 2,622 reviews the pains are mostly
  stability/execution/usability, with a smaller real novice-comprehension gap.
- WTP: Taiwanese investors already pay **~NT$390–1,000/mo** for analysis tools
  (CMoney, XQ; verified vendor pages). StockSense targets NT$99–199/mo or BYO-key.
- A Taiwan-specific retail-sentiment data feed **does not appear to exist** —
  the opening for the premium product (US analogues: AAII since 1987, LSEG
  MarketPsych B2B).

## Data ethics

- **App Store data** comes from Apple's **public iTunes Lookup + customer-reviews
  RSS APIs** — no auth, no HTML scraping; within Apple's terms.
- **Market statistics** are official TWSE/TDCC figures via the exchanges' releases
  and reputable outlets (CTEE, CNA, UDN, Yahoo) — see `public_data/sources.csv`.
- **Competitor prices** were read from each vendor's own public pricing page
  (dated; promotional prices fluctuate).
- We deliberately do **not** scrape PTT/Dcard/Mobile01 at scale; that would need
  to respect each site's `robots.txt`/ToS (see the report's go-to-market section).

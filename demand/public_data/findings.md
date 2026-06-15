# Demand Evidence from Public Data (cited)

**Method.** We did *not* run a survey. Instead we gathered demand evidence from
**real public data**: (a) a multi-source web research pass over official Taiwan
market statistics (TWSE / TDCC / FSC, via the exchanges' own releases and
reputable outlets CTEE, CNA, UDN, Yahoo), with each quantitative claim
adversarially verified (a claim was kept only if it survived a 3-vote check);
(b) Apple App Store ratings + reviews collected through Apple's public APIs
(see `../reviews/`); and (c) competitor pricing checked against each vendor's own
page (see `../competitors/`). Figures below carry source URLs and access/period
dates. Items we could **not** verify are flagged explicitly — we do not assert
them.

> Two claims surfaced during research were **refuted** in verification and are
> deliberately excluded: a "~68% retail share of trading" framing, and a
> "CMoney NT$790/month" price. We cite only what survived.

## 1. The young retail-investor segment is large and fast-growing

| Figure | Source | Period |
|---|---|---|
| Under-30s were **68.54%** of December 2024 *net new* account openings (22,262 of 32,480) | TWSE via CTEE | Dec 2024 |
| Under-30 new-account openings grew **+32% YoY** in 2024 (highest of all age bands) | TWSE via CNA | 2024 |
| In 2023, under-30s were **33.07%** of new accounts (163,103 of 493,110); under-19 first-time share rose 15.26% → **21.07%** | TDCC / CNA | 2022→2023 |
| Of full-year 2025's 551,784 new accounts, ages 0–30 ≈ **27.8%** (0–19: 94,239; 20–30: 59,061) | TWSE via CTEE | 2025 |
| As of Mar 2025, **~2.2 million (17%)** of ~13.26M natural-person accounts are under-30 | TWSE via CNA | Mar 2025 |
| By end-2023, cumulative 20–30 accounts hit **1,605,563 — >50%** of that cohort's population for the first time | TWSE via CNA | end-2023 |
| **>1 million** under-30s actively traded (成交人數) in Q1 2025 | TWSE market_insights | Q1 2025 |
| Total brokerage accounts: **13.22M** (end-2024) → **13.77M** (end-2025, +551,784) | TWSE via CTEE/CNA | 2024–2025 |
| Retail (natural persons) = **53.37%** of TWSE trading value; 4,115,281 active trading accounts | TWSE via Yahoo | Dec 2025 |

Sources: CTEE `20250103700045-439901`, `20260102700507-430201`; CNA `202401020280`,
`202505060068`, `202601020033`; TDCC press release `40289796…c90021`;
TWSE market_insights `8a8216…c003f`; Yahoo/TWSE (2026-01-14). Full URLs in
`sources.csv`.

> **Honest caveats.** "New openings" are net figures, and the 0–19 band is largely
> minor accounts opened by guardians, so it overstates self-directed young
> investors. Retail-share and active-account figures are market-wide, not the
> under-30 segment specifically.

## 2. Behavioral signal of a decision-support gap (indirect)

| Figure | Source | Period |
|---|---|---|
| Under-30s were **~21% of traders but only ~5% of trading value** | TWSE via CNA | Q1 2025 |
| Among under-30s, **~60,000 (5.1%) day-trade**; **34.15%** use 定期定額 (dollar-cost averaging) | TWSE market_insights | Q1 2025 |
| Market-wide day trading (當沖): **>110,000 accounts/day, >30% of trading value** | SKIS report / UDN | 2021 boom → persists |

This is **behavioral, indirect** evidence: a huge, highly-active young cohort
holding small positions and skewing speculative is *consistent with* a need for
better interpretation/decision support. **We did not find a direct
financial-literacy survey** quantifying young investors' ability to interpret
financial information, nor citable data on PTT/Dcard reliance — so we do not
claim those. (Validating this directly is exactly what the designed-but-not-yet-
fielded survey in `../survey/instrument.md` is for.)

## 3. App Store reception (our own collected data)

From Apple's public APIs (`../reviews/`, collected 2026-06-15):

- Dedicated **data/analysis apps average ★4.60 across ~173,000 ratings** (三竹股市
  ★4.76 / 123,966; 籌碼K線 ★4.72 / 48,056; 股市爆料同學會 ★4.66 / 31,977) — heavy,
  enthusiastic usage of tools that go beyond a broker's raw quotes.
- **Broker trading apps average ★3.13**, several poorly rated (玉山 E-Trader ★1.82,
  富邦 e點通 ★2.14, 凱基 ★2.74).
- Across 2,622 collected reviews, dominant complaints are stability, order/login,
  and usability/complexity; a smaller but real **novice comprehension gap** appears
  (jargon, "don't know how to use", "can't understand"). StockSense targets the
  comprehension/interpretation slice, not execution/stability (we are not a broker).

## 4. Willingness-to-pay benchmarks (verified vendor pricing)

- **CMoney 籌碼K線:** NT$4,680/yr (≈NT$390/mo) or NT$2,880/6-mo — `cmoney.tw` (2026-06-15, promotional).
- **XQ 全球贏家 (嘉實):** modules NT$500–1,000/mo (annual ≈NT$429–857/mo) — `xq.com.tw/annualplan` (2026-06-15).
- **TradingView (TW):** USD $12.95–$199.95/mo billed annually — `tw.tradingview.com/pricing` (2026-06-15).

→ Taiwanese investors already pay **~NT$390–1,000/mo** for serious analysis tools.
StockSense's NT$99–199/mo (or near-zero BYO-key) sits below that band.

## 5. Comparable "market sentiment" data products (for the B2B premium)

- **AAII Investor Sentiment Survey** — US retail sentiment, run continuously since
  **1987** (online since 2000), widely cited; proves the long-term relevance of a
  retail-sentiment signal (it is free, a membership nonprofit). `aaii.com/sentimentsurvey`
- **LSEG MarketPsych Analytics** — commercial NLP sentiment/event data (2M+
  items/day, 130,000+ companies) sold B2B to funds, banks, research firms.
  `marketpsych.com`, `lseg.com`. (Pricing not public.)
- **No Taiwan-specific retail-sentiment index/feed was found** — i.e. the premium
  data product StockSense would generate does not appear to exist locally.

## Open questions (what we'd validate next)
- Direct financial-literacy / decision-confidence survey data for young TW investors.
- Verified pricing for WantGoo VIP, Fugle premium, 理財寶.
- Whether any local social-sentiment (PTT/Dcard-derived) feed is sold, and at what price.

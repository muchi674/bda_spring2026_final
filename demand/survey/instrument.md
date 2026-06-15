# StockSense TW — User Survey Instrument

> **Status: designed, not yet fielded.** This is a primary-research instrument we
> built but have **not** run, so the project does **not** report any survey
> numbers. The demand evidence in the report comes from *real* public data instead
> (App Store ratings/reviews, competitor pricing, and official TWSE/TDCC
> statistics — see `demand/README.md`). This questionnaire is included as the
> planned next step for primary validation: deploy it (e.g. a Google Form to
> classmates / PTT Stock / Dcard), export responses to `survey_responses.csv` with
> the columns below, and `analyze_survey.py` will summarize them.

It is designed to take < 3 minutes and targets retail investors and
investing-curious respondents in the **under-30** cohort (the target wedge).

## Screening / profile
1. **Age band** — 18–24 / 25–34 / 35–44 / 45+
2. **Do you currently invest in the Taiwan stock market?** — Yes / No
3. **Which app/broker do you mainly use?** — 永豐金 / 富邦 / 國泰 / 玉山富果 / 群益 / 凱基 / Other

## Pain points
4. **What is your single biggest frustration when deciding whether to buy a stock?**
   (choose one)
   - I don't understand what the numbers mean
   - Too much data, no interpretation
   - Hard to know if a stock fits my goals
   - News is scattered and unhelpful
   - No second opinion on my own thesis
   - Fear of missing out / herd behavior

5. **"I wish my trading app *explained* the metrics and what they mean for me,
   instead of just showing them."** — agree 1 (strongly disagree) … 5 (strongly agree)

## The product concept
> *Imagine a tool that asks your investment goal, your risk tolerance, and your
> own view on a stock, then combines that with the key metrics and an AI model to
> give you a personalized, plain-language explanation — and shows you how the
> wider crowd currently feels about that stock.*

6. **How much would you pay per month for this?** — NT$0 / 49 / 99 / 149 / 199 / 249 / 299+
7. **Would you be willing to use your own AI API key (cheaper, you control cost)?** — Yes / No
8. **How interesting is the "real-time crowd sentiment per stock" feature to you?**
   — 1 (not at all) … 5 (very)

## Optional free-text
9. Anything else you wish your current tools did?

---

### Mapping to CSV columns
| Question | Column |
|---|---|
| 1 | `age_band` |
| 2 | `invests_already` (Y/N) |
| 3 | `platform_used` |
| 4 | `biggest_pain_point` |
| 5 | `wants_explanation_1to5` |
| 6 | `would_pay_monthly_twd` |
| 7 | `willing_to_byo_llm_key` (Y/N) |
| 8 | `interest_sentiment_feature_1to5` |

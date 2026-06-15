#!/usr/bin/env python3
"""Summarize survey responses into the demand signals we cite in the report.

Reads survey_responses.csv and prints:
  - sample size and % who already invest
  - distribution of "wants explanation" (1-5)
  - willingness-to-pay distribution + % willing to pay anything + median paid WTP
  - % willing to bring their own LLM key (validates the BYO-key model)
  - ranked pain points
  - interest in the sentiment feature

Run:  python demand/survey/analyze_survey.py
Stdlib only.
"""
from __future__ import annotations

import csv
import statistics
from collections import Counter
from pathlib import Path

CSV = Path(__file__).resolve().parent / "survey_responses.csv"


def main() -> None:
    if not CSV.exists():
        print(
            "No survey_responses.csv found.\n\n"
            "This survey instrument (see instrument.md) is DESIGNED but NOT yet fielded —\n"
            "the project reports no survey numbers. To run it: collect real responses,\n"
            "save them as survey_responses.csv with the instrument's columns, and re-run\n"
            "this script. The project's demand evidence instead comes from real public\n"
            "data (App Store reviews, competitor pricing, TWSE/TDCC stats)."
        )
        return
    rows = list(csv.DictReader(CSV.open(encoding="utf-8")))
    n = len(rows)
    invests = sum(r["invests_already"] == "Y" for r in rows)
    wants = [int(r["wants_explanation_1to5"]) for r in rows]
    wtp = [int(r["would_pay_monthly_twd"]) for r in rows]
    payers = [w for w in wtp if w > 0]
    byo = sum(r["willing_to_byo_llm_key"] == "Y" for r in rows)
    sentiment_interest = [int(r["interest_sentiment_feature_1to5"]) for r in rows]
    pains = Counter(r["biggest_pain_point"] for r in rows)

    print("=" * 64)
    print("StockSense TW — survey demand summary")
    print("=" * 64)
    print(f"Respondents: {n}")
    print(f"Already invest: {invests} ({invests/n:.0%})")
    print()
    print(f"Wants interpretation/explanation (1-5): mean {statistics.mean(wants):.2f}, "
          f"≥4: {sum(w>=4 for w in wants)/n:.0%}")
    print(f"Interest in market-sentiment feature (1-5): mean {statistics.mean(sentiment_interest):.2f}, "
          f"≥4: {sum(s>=4 for s in sentiment_interest)/n:.0%}")
    print()
    print(f"Willing to pay anything: {len(payers)}/{n} ({len(payers)/n:.0%})")
    if payers:
        print(f"  Among payers: median NT${int(statistics.median(payers))}/mo, "
              f"mean NT${statistics.mean(payers):.0f}/mo, max NT${max(payers)}")
    # Blended ARPU across the whole sample (payers + non-payers) — the number
    # that actually drives revenue modeling.
    print(f"  Blended ARPU across all respondents: NT${statistics.mean(wtp):.0f}/mo")
    print()
    print(f"Willing to bring own LLM API key (BYO): {byo}/{n} ({byo/n:.0%})")
    print()
    print("Top pain points:")
    for pain, cnt in pains.most_common():
        print(f"  {cnt:3d}  ({cnt/n:4.0%})  {pain}")
    print("=" * 64)


if __name__ == "__main__":
    main()

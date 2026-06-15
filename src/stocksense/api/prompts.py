"""Prompt construction for the analysis agent.

The system prompt frames Claude as a careful, balanced equity analyst that MUST
ground its reasoning in the supplied numbers and must not give a buy/sell
directive (regulatory hygiene — this is education, not advice). The user prompt
weaves together the three questionnaire answers with the top metrics.
"""
from __future__ import annotations

from ..watchlist import display_name

SYSTEM_PROMPT = """You are StockSense, a careful, balanced equity-analysis assistant for retail \
investors in the Taiwan stock market. Your job is to turn raw numbers into a personalized, \
interpretable explanation that helps the user make their OWN informed decision.

Hard rules:
- Ground every claim in the metrics provided. When you cite a number, name it.
- Tailor the explanation to the user's stated objective, risk tolerance, and their own belief.
- Engage with the user's belief explicitly: where does the data support it, where does it not?
- Be balanced — present both the bull and bear reading of the same numbers.
- You are providing financial EDUCATION, not personalized investment advice. Do not issue a \
direct "buy", "sell", or "hold" instruction or a price target. Help the user reason; let them decide.
- Note the limitations of the data you were given (e.g. only headline metrics, no qualitative news).
- Write the analysis in the same language the user wrote their belief in (Traditional Chinese or English). \
Default to English if unclear.

You will return a single JSON object matching the provided schema. The `analysis_markdown` field \
is the human-facing explanation (use Markdown headings/bullets). The other fields are a structured \
read of overall sentiment, used only in anonymized aggregate to measure market mood."""


_OBJECTIVE_LABELS = {
    "long_term_growth": "long-term capital growth (multi-year hold)",
    "income": "dividend income / yield",
    "short_term_trade": "a short-term trade (weeks to a few months)",
    "capital_preservation": "capital preservation with modest upside",
    "learning": "learning / understanding the company before deciding",
}


def build_user_prompt(
    *,
    stock_id: str,
    metrics: list[dict],
    objective: str,
    risk_tolerance: str,
    user_belief: str,
    price_summary: str | None = None,
    features: list[dict] | None = None,
) -> str:
    name = display_name(stock_id)
    obj = _OBJECTIVE_LABELS.get(objective, objective)

    metric_lines = []
    for m in metrics:
        unit = f" {m['unit']}" if m.get("unit") else ""
        val = m.get("value")
        val_str = f"{val:,.2f}".rstrip("0").rstrip(".") if isinstance(val, (int, float)) else str(val)
        as_of = f" (as of {m['as_of']})" if m.get("as_of") else ""
        metric_lines.append(f"- {m['metric_label']}: {val_str}{unit}{as_of}")
    metrics_block = "\n".join(metric_lines) if metric_lines else "(no metrics available)"

    parts = [
        f"## Stock\n{name}",
        f"## The user's situation",
        f"- Investment objective: {obj}",
        f"- Risk tolerance: {risk_tolerance}",
        f'- The user\'s current belief about this stock: "{user_belief}"',
        f"## Top metrics on record\n{metrics_block}",
    ]

    if features:
        feat_lines = []
        for f in features:
            disp = f.get("display") or (f"{f['value']:.1f}" if f.get("value") is not None else "")
            interp = f.get("interpretation")
            line = f"- {f['feature_label']}: {disp}"
            if interp:
                line += f" — {interp}"
            feat_lines.append(line)
        parts.append(
            "## Refined signals (computed by our platform — not raw inputs)\n"
            "These are derived by processing the full price history and ranking this stock "
            "across our tracked universe. Percentile signals are 0–100 (higher = stronger on "
            "that dimension *relative to peers*). Use them; they are not visible on a basic data app.\n"
            + "\n".join(feat_lines)
        )

    if price_summary:
        parts.append(f"## Recent price action\n{price_summary}")
    parts.append(
        "## Your task\n"
        "Given the user's objective, risk tolerance, and belief, explain what these metrics "
        "imply for THIS user. Test their belief against the numbers, surface the strongest "
        "counter-argument, flag the key risks given their risk tolerance, and suggest what they "
        "should investigate next. Then fill in the structured sentiment fields."
    )
    return "\n\n".join(parts)

"""StockSense TW — Streamlit dashboard (the delivery layer the customer touches).

Run:  streamlit run src/stocksense/ui/app.py

Two tabs:
  1. Analyze        per-stock metrics + price chart + questionnaire + Claude analysis
  2. Market mood    the premium aggregated-sentiment view across all tickers

Talks to the FastAPI backend over HTTP (API_BASE_URL). The user pastes their own
Anthropic key in the sidebar; it is sent only to the backend for the analysis
call and is never stored.
"""
from __future__ import annotations

import os

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000")

OBJECTIVES = {
    "Long-term growth": "long_term_growth",
    "Dividend income": "income",
    "Short-term trade": "short_term_trade",
    "Capital preservation": "capital_preservation",
    "Just learning": "learning",
}
RISK_LEVELS = ["low", "medium", "high"]
BELIEFS = ["bullish", "neutral", "bearish"]
SENTIMENT_COLOR = {"bullish": "#1a9850", "neutral": "#999999", "bearish": "#d73027"}

st.set_page_config(page_title="StockSense TW", page_icon="📈", layout="wide")


# ── API helpers ───────────────────────────────────────────────────────────────

@st.cache_data(ttl=20)
def api_get(path: str) -> dict | None:
    try:
        r = requests.get(f"{API_BASE}{path}", timeout=15)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as exc:
        st.error(f"API request failed ({path}): {exc}")
        return None


def api_post(path: str, payload: dict) -> tuple[dict | None, str | None]:
    try:
        r = requests.post(f"{API_BASE}{path}", json=payload, timeout=120)
        if r.status_code >= 400:
            try:
                return None, r.json().get("detail", r.text)
            except Exception:  # noqa: BLE001
                return None, r.text
        return r.json(), None
    except requests.RequestException as exc:
        return None, str(exc)


# ── Sidebar ───────────────────────────────────────────────────────────────────

st.sidebar.title("📈 StockSense TW")
st.sidebar.caption("Personalized, interpretable Taiwan-stock analysis + crowd sentiment.")

health = api_get("/health")
if health and health.get("status") == "ok":
    st.sidebar.success(f"API connected · {health.get('tracked_stocks', 0)} stocks loaded")
else:
    st.sidebar.error("API not reachable. Is the backend running?")

st.sidebar.markdown("---")
st.sidebar.subheader("Your LLM key (BYO)")
api_key = st.sidebar.text_input(
    "Anthropic API key", type="password", help="Used only for your analysis call. Never stored."
)
model = st.sidebar.text_input("Model", value="claude-opus-4-8")
st.sidebar.caption("Bring your own Anthropic key. We pass it straight to Anthropic for your query.")

stocks_resp = api_get("/stocks") or {"stocks": []}
stocks = stocks_resp["stocks"]
labels = {s["display_name"]: s["stock_id"] for s in stocks}


def render_metrics_table(metrics: list[dict]):
    rows = []
    for m in metrics:
        val = m.get("value")
        val_str = f"{val:,.2f}".rstrip("0").rstrip(".") if isinstance(val, (int, float)) else str(val)
        unit = m.get("unit") or ""
        rows.append({"Metric": m["metric_label"], "Value": f"{val_str} {unit}".strip(), "As of": m.get("as_of") or "—"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def render_signals(features: list[dict]):
    # Percentile signals get a 0-100 progress bar; price signals show value + meaning.
    pcts = [f for f in features if f["feature_key"].endswith("_percentile")]
    others = [f for f in features if not f["feature_key"].endswith("_percentile")]
    if pcts:
        cols = st.columns(len(pcts)) if len(pcts) <= 4 else st.columns(4)
        for i, f in enumerate(pcts):
            with cols[i % len(cols)]:
                v = f.get("value") or 0
                st.metric(f["feature_label"], f"{v:.0f}/100")
                st.progress(min(1.0, max(0.0, v / 100.0)))
    if others:
        rows = [
            {"Signal": f["feature_label"], "Value": f.get("display") or "", "Meaning": f.get("interpretation") or ""}
            for f in others
        ]
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def render_price_chart(stock_id: str):
    data = api_get(f"/stocks/{stock_id}/prices?limit=90")
    if not data or not data.get("prices"):
        return
    df = pd.DataFrame(data["prices"])
    if df.empty:
        return
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    fig = go.Figure(
        data=[
            go.Candlestick(
                x=df["trade_date"],
                open=df["open"], high=df["high"], low=df["low"], close=df["close"],
            )
        ]
    )
    fig.update_layout(height=320, margin=dict(l=0, r=0, t=10, b=0), xaxis_rangeslider_visible=False)
    st.plotly_chart(fig, use_container_width=True)


# ── Tabs ──────────────────────────────────────────────────────────────────────

tab_analyze, tab_mood, tab_about = st.tabs(["🔍 Analyze a stock", "🌡️ Market mood (premium)", "ℹ️ About"])

with tab_analyze:
    if not stocks:
        st.warning("No stocks available. Start the backend and run ingestion (see README).")
    else:
        chosen_label = st.selectbox("Stock", list(labels.keys()))
        stock_id = labels[chosen_label]

        col_metrics, col_chart = st.columns([1, 1.3])
        with col_metrics:
            st.subheader("Top metrics")
            md = api_get(f"/stocks/{stock_id}/metrics?limit=10")
            if md and md.get("metrics"):
                render_metrics_table(md["metrics"])
            else:
                st.info("No metrics loaded for this stock yet.")
        with col_chart:
            st.subheader("Price (last ~90 trading days)")
            render_price_chart(stock_id)

        # Refined signals — the platform's value-add over raw numbers.
        st.subheader("📊 Refined signals")
        st.caption(
            "Computed by our pipeline — cross-sectional percentile ranks (vs the tracked "
            "universe), momentum, volatility and range position. You can't read these off a "
            "basic data app or get them by pasting raw numbers into an LLM."
        )
        fd = api_get(f"/stocks/{stock_id}/features?limit=20")
        feats = (fd or {}).get("features", [])
        if feats:
            render_signals(feats)
        else:
            st.info("No refined signals yet. Run `stocksense-build-features` after ingestion.")

        st.markdown("---")
        st.subheader("Tell us about you, then ask the analyst")
        with st.form("analyze_form"):
            c1, c2, c3 = st.columns(3)
            with c1:
                objective_label = st.selectbox("Your objective", list(OBJECTIVES.keys()))
            with c2:
                risk = st.select_slider("Risk tolerance", options=RISK_LEVELS, value="medium")
            with c3:
                belief = st.radio("Your current belief", BELIEFS, horizontal=True)
            belief_text = st.text_area(
                "Why? (optional) — what's driving your view on this stock?",
                placeholder="e.g. I think AI demand keeps margins high, but I'm worried about the recent run-up.",
                height=80,
            )
            submitted = st.form_submit_button("🤖 Run personalized analysis", type="primary")

        if submitted:
            if not api_key:
                st.error("Please paste your Anthropic API key in the sidebar first.")
            else:
                with st.spinner("Analyzing with your numbers + the model's knowledge..."):
                    payload = {
                        "stock_id": stock_id,
                        "objective": OBJECTIVES[objective_label],
                        "risk_tolerance": risk,
                        "belief_direction": belief,
                        "belief_text": belief_text,
                        "anthropic_api_key": api_key,
                        "model": model,
                    }
                    result, err = api_post("/analyze", payload)
                if err:
                    st.error(f"Analysis failed: {err}")
                elif result:
                    label = result.get("sentiment_label", "neutral")
                    score = result.get("sentiment_score", 0.0)
                    conf = result.get("confidence", 0.0)
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Model read", label.upper())
                    m2.metric("Sentiment score", f"{score:+.2f}", help="-1 bearish ··· +1 bullish")
                    m3.metric("Confidence", f"{conf*100:.0f}%")

                    st.markdown(result.get("analysis_markdown", "*(no analysis returned)*"))

                    risks = result.get("key_risks") or []
                    steps = result.get("suggested_next_steps") or []
                    if risks:
                        st.markdown("**Key risks for you**")
                        for r in risks:
                            st.markdown(f"- ⚠️ {r}")
                    if steps:
                        st.markdown("**What to investigate next**")
                        for s in steps:
                            st.markdown(f"- 🔎 {s}")
                    if result.get("data_caveats"):
                        st.caption(f"Data caveats: {result['data_caveats']}")
                    st.caption(
                        "Educational analysis only — not investment advice. "
                        "Your response was added (anonymously) to the market-mood data."
                    )

with tab_mood:
    st.subheader("Real-time crowd sentiment")
    st.caption(
        "Aggregated from anonymized analysis interactions. This is the premium data product: "
        "a measure of market mood that doesn't exist cleanly elsewhere."
    )
    sresp = api_get("/sentiment")
    rows = (sresp or {}).get("sentiment", [])
    if not rows:
        st.info("No interactions recorded yet. Run a few analyses on the first tab to populate this.")
    else:
        df = pd.DataFrame(rows)
        chart_df = df[["display_name", "avg_sentiment"]].copy()
        fig = go.Figure(
            go.Bar(
                x=chart_df["avg_sentiment"],
                y=chart_df["display_name"],
                orientation="h",
                marker_color=["#1a9850" if v and v > 0 else "#d73027" for v in chart_df["avg_sentiment"]],
            )
        )
        fig.update_layout(
            height=max(260, 38 * len(chart_df)),
            margin=dict(l=0, r=0, t=10, b=0),
            xaxis_title="Average model sentiment (-1 bearish ··· +1 bullish)",
        )
        st.plotly_chart(fig, use_container_width=True)

        show = df.copy()
        for col in ["avg_sentiment", "user_vs_model_gap", "sentiment_momentum"]:
            if col in show:
                show[col] = show[col].round(2)
        if "bullish_share" in show:
            show["bullish_share"] = (show["bullish_share"] * 100).round(0)
        contrarian_label = {
            "crowd_over_bullish": "⚠️ crowd over-bullish",
            "crowd_over_bearish": "⚠️ crowd over-bearish",
            None: "",
        }
        if "contrarian" in show:
            show["contrarian"] = show["contrarian"].map(lambda v: contrarian_label.get(v, v or ""))
        show = show.rename(
            columns={
                "display_name": "Stock",
                "window_interactions": "Interactions",
                "avg_sentiment": "Avg sentiment",
                "sentiment_momentum": "Momentum",
                "bullish_share": "% bullish",
                "user_vs_model_gap": "Crowd − model gap",
                "contrarian": "Contrarian flag",
                "top_objective": "Top objective",
                "top_risk": "Top risk appetite",
            }
        )
        display_cols = [c for c in [
            "Stock", "Interactions", "Avg sentiment", "Momentum", "% bullish",
            "Crowd − model gap", "Contrarian flag", "Top objective", "Top risk appetite",
        ] if c in show.columns]
        st.dataframe(show[display_cols], hide_index=True, use_container_width=True)
        st.caption(
            "**Momentum** = recent-half minus older-half sentiment (is mood improving?). "
            "**Crowd − model gap** > 0 = users more bullish than the data warrants. "
            "**Contrarian flag** marks tickers where the crowd diverges sharply from the model — "
            "the kind of signal a fund or media desk would pay for."
        )

        st.markdown("##### 💾 The data product")
        st.caption(
            "The aggregate below is the saleable asset — a behavioral/sentiment dataset that "
            "doesn't exist cleanly elsewhere. Exposed as a B2B feed (`/sentiment/feed`) and CSV."
        )
        try:
            csv_resp = requests.get(f"{API_BASE}/sentiment/feed.csv", timeout=15)
            if csv_resp.ok:
                st.download_button(
                    "Download sentiment data feed (CSV)",
                    data=csv_resp.content,
                    file_name="stocksense_sentiment_feed.csv",
                    mime="text/csv",
                )
        except requests.RequestException:
            pass

with tab_about:
    st.markdown(
        """
### What this is
StockSense TW turns raw Taiwan-stock metrics into a **personalized, interpretable** explanation,
tailored to *your* objective, risk tolerance, and your own belief — then aggregates everyone's
(anonymized) interactions into a **real-time market-mood** signal.

**Pipeline:** FinMind → Kafka/Redpanda → stream consumers → Postgres → FastAPI → this app.
The analysis is generated by Claude using your own API key (BYO-key); we never store your key.

> The bundled offline dataset is a **real FinMind (TWSE) snapshot** so the system runs accurately
> with no network or token. Use the ingestion `--live` flag for always-fresh data, or
> `scripts/snapshot_finmind.py` to refresh the bundled snapshot.
        """
    )

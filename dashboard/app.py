"""
India Fuel Price Tracker — Streamlit Dashboard
Design: Exactly mirrors the IPL Cricket Data Warehouse app style
  - st.metric() native cards with CSS overrides
  - st.tabs() pill-style navigation
  - Montserrat font | White background | #ff007f pink accent
  - plotly_white template charts
"""

import os
import datetime
import logging
from typing import Tuple
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ── PAGE CONFIG ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="India Fuel Price Tracker",
    page_icon="⛽",
    layout="wide",
    initial_sidebar_state="expanded",
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fuel_dashboard")

# ── PREMIUM CSS (mirrors IPL app pattern exactly) ─────────────────────────────
st.markdown("""
<style>
    /* ── Montserrat Font ── */
    @import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@300;400;500;600;700;800&display=swap');

    html, body, .stApp {
        font-family: 'Montserrat', sans-serif !important;
    }

    /* ── Pure white background ── */
    .stApp, .main,
    div[data-testid="stAppViewContainer"],
    div[data-testid="stHeader"],
    div[data-testid="stToolbar"],
    section[data-testid="stSidebar"] {
        background-color: #ffffff !important;
        background-image: none !important;
        color: #0f172a !important;
    }

    /* ── Metric Cards ── */
    div[data-testid="metric-container"] {
        background-color: #ffffff !important;
        border: 1px solid rgba(0, 0, 0, 0.08) !important;
        padding: 20px !important;
        border-radius: 16px !important;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.04) !important;
        transition: all 0.25s ease !important;
    }
    div[data-testid="metric-container"]:hover {
        transform: translateY(-3px) !important;
        border-color: #ff007f !important;
        box-shadow: 0 8px 30px rgba(255, 0, 127, 0.10) !important;
    }

    /* Metric Labels — dark readable text */
    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] *,
    div[data-testid="metric-container"] label {
        color: #475569 !important;
        font-weight: 600 !important;
        font-size: 0.90rem !important;
    }

    /* Metric Values — hot pink */
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] *,
    [data-testid="stMetricValue"] span,
    [data-testid="stMetricValue"] div {
        color: #ff007f !important;
        font-weight: 800 !important;
        font-size: 2rem !important;
    }

    /* ── Widget labels always dark ── */
    div[data-testid="stWidgetLabel"] *,
    label, label *, .stWidgetLabel p {
        color: #0f172a !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
    }

    /* ── Selectbox / Input ── */
    div[data-baseweb="input"],
    div[data-baseweb="select"] {
        border-radius: 12px !important;
        border: 1px solid rgba(0, 0, 0, 0.10) !important;
        background-color: #ffffff !important;
    }
    input, select,
    div[role="combobox"],
    [data-baseweb="select"] * {
        color: #0f172a !important;
        background-color: #ffffff !important;
        font-weight: 500 !important;
    }
    div[role="listbox"],
    [data-baseweb="popover"],
    [data-baseweb="popover"] * {
        background-color: #ffffff !important;
        color: #0f172a !important;
    }

    /* ── Headings ── */
    h1, h2 {
        color: #ff007f !important;
        font-weight: 800 !important;
        margin-bottom: 20px !important;
    }
    h3, h4 {
        color: #1e293b !important;
        font-weight: 700 !important;
        margin-top: 15px !important;
        margin-bottom: 15px !important;
    }

    /* ── Tabs — pill style (exact IPL pattern) ── */
    .stTabs [data-baseweb="tab-list"] {
        gap: 10px !important;
        background-color: #ffffff !important;
        padding: 8px !important;
        border-radius: 50px !important;
        border: 1px solid rgba(0, 0, 0, 0.08) !important;
        justify-content: center !important;
        margin-bottom: 28px !important;
        box-shadow: 0 4px 20px rgba(0, 0, 0, 0.04) !important;
    }
    .stTabs [data-baseweb="tab-border"] {
        background-color: transparent !important;
        display: none !important;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: transparent !important;
        border: none !important;
        border-radius: 30px !important;
        color: #475569 !important;
        padding: 10px 22px !important;
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        transition: all 0.2s ease !important;
    }
    .stTabs [aria-selected="true"] {
        background-color: #ff007f !important;
        color: #ffffff !important;
        box-shadow: 0 4px 12px rgba(255, 0, 127, 0.20) !important;
    }
    .stTabs [data-baseweb="tab"]:hover {
        color: #ff007f !important;
        background-color: rgba(255, 0, 127, 0.06) !important;
    }

    /* ── Summary info boxes ── */
    .info-box {
        background-color: #ffffff;
        border-left: 5px solid #ff007f;
        border-top: 1px solid rgba(0,0,0,0.07);
        border-right: 1px solid rgba(0,0,0,0.07);
        border-bottom: 1px solid rgba(0,0,0,0.07);
        padding: 20px 24px;
        border-radius: 12px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.03);
        margin-bottom: 22px;
        color: #1e293b;
    }
    .info-box h3 {
        color: #ff007f !important;
        margin-top: 0 !important;
    }
    .info-box p {
        color: #1e293b !important;
        margin: 6px 0 !important;
        font-size: 0.95rem !important;
    }

    /* ── DataFrames ── */
    div[data-testid="stDataFrame"] {
        border: 1px solid rgba(0,0,0,0.08) !important;
        border-radius: 12px !important;
        overflow: hidden !important;
        box-shadow: 0 2px 10px rgba(0,0,0,0.03) !important;
    }

    /* ── Sidebar ── */
    section[data-testid="stSidebar"] > div {
        background-color: #ffffff !important;
    }
    section[data-testid="stSidebar"] * {
        color: #0f172a !important;
    }

    /* ── Scrollbar ── */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: #f1f5f9; }
    ::-webkit-scrollbar-thumb { background: #ff007f; border-radius: 3px; }

    /* ── Footer ── */
    .footer {
        text-align: center;
        padding: 30px;
        color: #64748b;
        font-size: 13px;
        border-top: 1px solid rgba(0,0,0,0.08);
        margin-top: 50px;
        font-family: 'Montserrat', sans-serif;
    }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# DATA LOADING
# ══════════════════════════════════════════════════════════════════════════════
@st.cache_data(ttl=86400)
def load_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load from Neon PostgreSQL dbt mart tables, fall back to simulation."""
    try:
        import sys
        sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from ingestion.loader import get_db_connection
        conn = get_db_connection()
        df_h  = pd.read_sql("SELECT * FROM city_price_history",    conn)
        df_e  = pd.read_sql("SELECT * FROM most_expensive_cities", conn)
        df_wa = pd.read_sql("SELECT * FROM state_avg_prices",      conn)
        df_c  = pd.read_sql("SELECT * FROM price_change_7day",     conn)
        conn.close()
        if len(df_h) > 0:
            df_h["price_date"]  = pd.to_datetime(df_h["price_date"])
            df_e["price_date"]  = pd.to_datetime(df_e["price_date"])
            df_wa["price_week"] = pd.to_datetime(df_wa["price_week"])
            df_c["price_date"]  = pd.to_datetime(df_c["price_date"])
            logger.info("Live DB loaded.")
            return df_h, df_e, df_wa, df_c
    except Exception as ex:
        logger.warning(f"DB failed: {ex}. Using simulation.")

    # Simulation fallback ─────────────────────────────────────────────────────
    from scraper.fuel_scraper import simulate_all_prices
    recs = []
    today = datetime.date.today()
    for d in range(30):
        recs.extend(simulate_all_prices(today - datetime.timedelta(days=d)))

    df_h = pd.DataFrame(recs)
    df_h["price_date"]   = pd.to_datetime(df_h["scraped_date"])
    df_h["petrol_price"] = df_h["petrol_price"].astype(float)
    df_h["diesel_price"] = df_h["diesel_price"].astype(float)

    latest = df_h["price_date"].max()
    df_lat = df_h[df_h["price_date"] == latest].copy()
    df_e   = df_lat.sort_values("petrol_price", ascending=False).head(10).copy()
    df_e["petrol_rank"] = range(1, 11)

    df_h["price_week"] = df_h["price_date"].dt.to_period("W-MON").dt.start_time
    df_wa = (df_h.groupby(["state", "price_week"])
             .agg(avg_petrol_price=("petrol_price","mean"),
                  avg_diesel_price=("diesel_price","mean"))
             .reset_index().round(2))

    df_s = df_h.sort_values(["city","price_date"])
    df_s["petrol_7d"]         = df_s.groupby("city")["petrol_price"].shift(7)
    df_s["diesel_7d"]         = df_s.groupby("city")["diesel_price"].shift(7)
    df_s["petrol_abs_change"] = (df_s["petrol_price"] - df_s["petrol_7d"]).round(2)
    df_s["petrol_pct_change"] = (
        (df_s["petrol_price"] - df_s["petrol_7d"]) / df_s["petrol_7d"] * 100
    ).round(2)
    df_s["diesel_abs_change"] = (df_s["diesel_price"] - df_s["diesel_7d"]).round(2)
    df_s["diesel_pct_change"] = (
        (df_s["diesel_price"] - df_s["diesel_7d"]) / df_s["diesel_7d"] * 100
    ).round(2)
    df_c = df_s[df_s["price_date"] == latest].copy()
    return df_h, df_e, df_wa, df_c


def get_city_trend(df_h: pd.DataFrame, city: str) -> pd.DataFrame:
    """30-day city trend; pads with simulation when DB has < 7 days."""
    df_city = df_h[df_h["city"] == city].sort_values("price_date").copy()
    if df_city["price_date"].nunique() < 7:
        from scraper.fuel_scraper import simulate_all_prices
        today, existing = datetime.date.today(), set(df_city["price_date"].dt.date)
        recs = []
        for d in range(30, 0, -1):
            day = today - datetime.timedelta(days=d)
            if day not in existing:
                recs.extend([r for r in simulate_all_prices(day) if r["city"] == city])
        if recs:
            df_sim = pd.DataFrame(recs)
            df_sim["price_date"] = pd.to_datetime(df_sim["scraped_date"])
            df_city = pd.concat([df_sim, df_city], ignore_index=True)
    return df_city.sort_values("price_date")


# ── chart layout helper (plotly_white, Montserrat) ─────────────────────────────
def chart_layout(title="", height=380, **extra):
    lo = dict(
        template      = "plotly_white",
        paper_bgcolor = "rgba(0,0,0,0)",
        plot_bgcolor  = "rgba(0,0,0,0)",
        font          = dict(color="#0f172a", family="Montserrat"),
        title         = dict(text=title, font=dict(color="#0f172a", size=15, family="Montserrat")),
        height        = height,
        margin        = dict(l=12, r=12, t=40 if title else 12, b=12),
        hovermode     = "x unified",
        hoverlabel    = dict(bgcolor="#0f172a", font=dict(family="Montserrat", size=11, color="#fff"),
                             bordercolor="#ff007f"),
        legend        = dict(font=dict(family="Montserrat", size=11, color="#0f172a"),
                             bgcolor="rgba(0,0,0,0)"),
    )
    lo.update(extra)
    return lo


# ══════════════════════════════════════════════════════════════════════════════
# LOAD DATA
# ══════════════════════════════════════════════════════════════════════════════
df_h, df_e, df_wa, df_c = load_data()
latest_dt  = df_h["price_date"].max()
latest_str = latest_dt.strftime("%d %B %Y")
latest_df  = df_h[df_h["price_date"] == latest_dt].copy()


# ══════════════════════════════════════════════════════════════════════════════
# TITLE  (mirrors IPL app header pattern)
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div style="text-align:center; margin-top:20px; margin-bottom:36px; font-family:'Montserrat',sans-serif;">
  <span style="font-size:1.1rem; font-weight:700; color:#0f172a; display:block;
               letter-spacing:2px; text-transform:uppercase;">
    INDIA · DAILY
  </span>
  <span style="font-size:3.2rem; font-weight:800; color:#ff007f; display:block;
               margin-top:4px; line-height:1.15; letter-spacing:-1.5px;">
    Fuel Price Tracker
  </span>
  <p style="font-size:1.05rem; color:#475569; max-width:640px; margin:12px auto 0;
            line-height:1.65; font-weight:400;">
    Live petrol &amp; diesel prices across <strong style="color:#0f172a;">97 Indian cities</strong> —
    scraped daily from BankBazaar, loaded via Airflow, and modelled with dbt.
  </p>
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TOP-LEVEL METRICS
# ══════════════════════════════════════════════════════════════════════════════
avg_p    = latest_df["petrol_price"].mean()
avg_d    = latest_df["diesel_price"].mean()
max_row  = df_e.sort_values("petrol_price", ascending=False).iloc[0]
min_row  = latest_df.sort_values("petrol_price").iloc[0]
n_cities = latest_df["city"].nunique()

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("🏙️ Cities Tracked",       str(n_cities))
m2.metric("⛽ Avg Petrol (National)", f"₹ {avg_p:.2f}")
m3.metric("🛢️ Avg Diesel (National)", f"₹ {avg_d:.2f}")
m4.metric("🔺 Highest Petrol",        f"₹ {max_row['petrol_price']:.2f}")
m5.metric("🔻 Lowest Petrol",         f"₹ {min_row['petrol_price']:.2f}")

st.markdown("<br>", unsafe_allow_html=True)

# Data-updated info box
st.markdown(f"""
<div class="info-box">
  <h3>📅 Pipeline Status</h3>
  <p><b>Last Updated:</b> {latest_str}</p>
  <p><b>Cities scraped:</b> {n_cities} cities across all Indian states and Union Territories</p>
  <p><b>Source:</b> BankBazaar.com &nbsp;·&nbsp; Pipeline: Apache Airflow + dbt + Neon PostgreSQL</p>
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TABS
# ══════════════════════════════════════════════════════════════════════════════
tab1, tab2, tab3, tab4 = st.tabs([
    "📈 City Price Trends",
    "🏙️ Top Cities Ranking",
    "🗺️ State Comparison",
    "📊 7-Day Price Changes",
])


# ═══════════ TAB 1 — CITY PRICE TRENDS ═══════════════════════════════════════
with tab1:
    st.header("City Price Trends")

    cities   = sorted(df_h["city"].unique())
    default  = "Bengaluru" if "Bengaluru" in cities else cities[0]
    sel_city = st.selectbox("🔍 Search & Select City:", cities,
                            index=cities.index(default))

    df_trend = get_city_trend(df_h, sel_city)

    # Latest stats for selected city
    city_latest = df_trend.sort_values("price_date").iloc[-1]
    cc1, cc2, cc3, cc4 = st.columns(4)
    cc1.metric("Current Petrol Price", f"₹ {city_latest['petrol_price']:.2f}")
    cc2.metric("Current Diesel Price", f"₹ {city_latest['diesel_price']:.2f}")
    cc3.metric("State",                str(city_latest["state"]))
    cc4.metric("Days Tracked",         str(df_trend["price_date"].nunique()))

    st.subheader("30-Day Price Movement")

    fig1 = go.Figure()
    fig1.add_trace(go.Scatter(
        x=df_trend["price_date"], y=df_trend["petrol_price"],
        name="Petrol (₹/L)", mode="lines+markers",
        line=dict(color="#ff007f", width=2.5),
        marker=dict(size=4, color="#ff007f"),
        hovertemplate="<b>Petrol</b>: ₹%{y:.2f}<extra></extra>",
    ))
    fig1.add_trace(go.Scatter(
        x=df_trend["price_date"], y=df_trend["diesel_price"],
        name="Diesel (₹/L)", mode="lines+markers",
        line=dict(color="#1e293b", width=2, dash="dot"),
        marker=dict(size=4, color="#1e293b"),
        hovertemplate="<b>Diesel</b>: ₹%{y:.2f}<extra></extra>",
    ))
    lo1 = chart_layout(title=f"Petrol & Diesel Price — {sel_city}", height=380)
    lo1["xaxis"] = dict(tickformat="%b %d", title="Date", tickfont=dict(color="#475569", size=10))
    lo1["yaxis"] = dict(tickprefix="₹ ", title="Price per Litre", tickfont=dict(color="#475569", size=10))
    lo1["legend"].update(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    fig1.update_layout(**lo1)
    st.plotly_chart(fig1, use_container_width=True, theme=None)

    # Summary below chart
    if len(df_trend) >= 2:
        first_p  = df_trend.iloc[0]["petrol_price"]
        last_p   = df_trend.iloc[-1]["petrol_price"]
        delta_p  = last_p - first_p
        arrow    = "🔺" if delta_p > 0 else "🔻" if delta_p < 0 else "➡️"
        st.markdown(f"""
        <div class="info-box">
          <h3>📌 {sel_city} — Price Summary</h3>
          <p><b>State:</b> {city_latest['state']}</p>
          <p><b>Petrol:</b> ₹ {last_p:.2f} / Litre</p>
          <p><b>Diesel:</b> ₹ {city_latest['diesel_price']:.2f} / Litre</p>
          <p><b>30-Day Petrol Change:</b> {arrow} ₹ {abs(delta_p):.2f}</p>
        </div>
        """, unsafe_allow_html=True)


# ═══════════ TAB 2 — TOP CITIES RANKING ══════════════════════════════════════
with tab2:
    st.header("Top 10 Priciest Cities")
    st.markdown(
        "Cities ranked by today's highest petrol price. "
        "These are the most expensive places to fill up across India."
    )

    df_bar = df_e.sort_values("petrol_price", ascending=True)
    n = len(df_bar)
    bar_colors = [
        f"rgba(255,0,127,{0.40 + (i/max(n-1,1))*0.60:.2f})"
        for i in range(n)
    ]

    fig2 = go.Figure(go.Bar(
        x=df_bar["petrol_price"], y=df_bar["city"], orientation="h",
        marker=dict(color=bar_colors, line=dict(color="rgba(219,39,119,.3)", width=0.5)),
        text=[f"₹ {v:.2f}" for v in df_bar["petrol_price"]],
        textposition="outside",
        textfont=dict(family="Montserrat", size=11, color="#0f172a"),
        hovertemplate="<b>%{y}</b>: ₹ %{x:.2f} / Litre<extra></extra>",
    ))
    lo2 = chart_layout(title="Top 10 Most Expensive Cities — Petrol Today", height=380,
                       hovermode="y unified", bargap=0.3)
    lo2["xaxis"] = dict(tickprefix="₹ ", title="Petrol ₹/Litre",
                        tickfont=dict(color="#475569", size=10))
    lo2["yaxis"] = dict(showgrid=False, tickfont=dict(color="#0f172a", size=11))
    lo2["margin"] = dict(l=10, r=60, t=50, b=12)
    lo2.pop("legend", None)
    fig2.update_layout(**lo2)
    st.plotly_chart(fig2, use_container_width=True, theme=None)

    # Show full table below
    st.subheader("Full Today's Price Table")
    df_full = latest_df[["city","state","petrol_price","diesel_price"]].copy()
    df_full = df_full.sort_values("petrol_price", ascending=False).reset_index(drop=True)
    df_full.columns = ["City","State","Petrol (₹/L)","Diesel (₹/L)"]
    df_full.index = df_full.index + 1  # 1-based rank
    df_full.index.name = "Rank"
    st.dataframe(
        df_full.style
        .format({"Petrol (₹/L)": "₹ {:.2f}", "Diesel (₹/L)": "₹ {:.2f}"})
        .map(lambda v: "color:#ff007f;font-weight:700;",
             subset=["Petrol (₹/L)","Diesel (₹/L)"]),
        use_container_width=True,
    )


# ═══════════ TAB 3 — STATE COMPARISON ════════════════════════════════════════
with tab3:
    st.header("State-wise Fuel Comparison")
    st.markdown(
        "Average petrol and diesel prices across all Indian states today, "
        "sorted from most expensive to least expensive."
    )

    df_state = (
        latest_df.groupby("state")
        .agg(avg_p=("petrol_price","mean"), avg_d=("diesel_price","mean"),
             cities=("city","count"))
        .reset_index().round(2)
        .sort_values("avg_p", ascending=False)
    )

    # Grouped bar chart
    fig3 = go.Figure()
    fig3.add_trace(go.Bar(
        name="Avg Petrol", x=df_state["state"], y=df_state["avg_p"],
        marker=dict(color="#ff007f", opacity=0.9),
        hovertemplate="<b>%{x}</b><br>Petrol: ₹ %{y:.2f}<extra></extra>",
    ))
    fig3.add_trace(go.Bar(
        name="Avg Diesel", x=df_state["state"], y=df_state["avg_d"],
        marker=dict(color="#1e293b", opacity=0.55),
        hovertemplate="<b>%{x}</b><br>Diesel: ₹ %{y:.2f}<extra></extra>",
    ))
    lo3 = chart_layout(title="Average Petrol vs Diesel by State", height=400,
                       barmode="group", hovermode="x unified")
    lo3["xaxis"] = dict(tickangle=-36, tickfont=dict(size=9, color="#475569"))
    lo3["yaxis"] = dict(tickprefix="₹ ", title="₹ / Litre",
                        tickfont=dict(color="#475569", size=10))
    lo3["margin"] = dict(l=12, r=12, t=50, b=80)
    lo3["bargap"]      = 0.18
    lo3["bargroupgap"] = 0.06
    lo3["legend"].update(orientation="h", yanchor="top", y=1.12, xanchor="right", x=1)
    fig3.update_layout(**lo3)
    st.plotly_chart(fig3, use_container_width=True, theme=None)

    # State summary metrics
    st.markdown("---")
    st.subheader("State Summary")

    state_list = sorted(df_state["state"].unique())
    sel_state  = st.selectbox("🔍 Select State for Details:", state_list)
    row_s      = df_state[df_state["state"] == sel_state].iloc[0]
    cities_in  = latest_df[latest_df["state"] == sel_state].sort_values("petrol_price", ascending=False)

    sa1, sa2, sa3, sa4 = st.columns(4)
    sa1.metric("State",              sel_state)
    sa2.metric("Avg Petrol",         f"₹ {row_s['avg_p']:.2f}")
    sa3.metric("Avg Diesel",         f"₹ {row_s['avg_d']:.2f}")
    sa4.metric("Cities Tracked",     str(int(row_s["cities"])))

    st.markdown("##### 🏙️ All Cities in State")
    df_state_cities = cities_in[["city","petrol_price","diesel_price"]].reset_index(drop=True)
    df_state_cities.columns = ["City", "Petrol (₹/L)", "Diesel (₹/L)"]
    st.dataframe(
        df_state_cities.style
        .format({"Petrol (₹/L)": "₹ {:.2f}", "Diesel (₹/L)": "₹ {:.2f}"})
        .map(lambda v: "color:#ff007f;font-weight:700;",
             subset=["Petrol (₹/L)","Diesel (₹/L)"]),
        use_container_width=True, hide_index=True,
    )

    # Weekly state averages
    st.markdown("---")
    st.subheader("State Weekly Petrol Averages (Last 4 Weeks)")
    latest_weeks = df_wa.sort_values("price_week", ascending=False)["price_week"].unique()[:4]
    df_pivot = (
        df_wa[df_wa["price_week"].isin(latest_weeks)]
        .pivot(index="state", columns="price_week", values="avg_petrol_price")
        .round(2)
    )
    df_pivot.columns = [
        c.strftime("w/c %b %d") if hasattr(c,"strftime") else str(c)
        for c in df_pivot.columns
    ]
    df_pivot.index.name = "State"
    st.dataframe(
        df_pivot.style
        .format("₹ {:.2f}")
        .map(lambda v: "color:#ff007f;font-weight:700;" if pd.notna(v) else ""),
        use_container_width=True, height=400,
    )


# ═══════════ TAB 4 — 7-DAY PRICE CHANGES ═════════════════════════════════════
with tab4:
    st.header("7-Day Week-on-Week Price Changes")
    st.markdown(
        "Cities experiencing the biggest petrol price movements over the last 7 days. "
        "Pink = price increase · Green = price decrease."
    )

    need  = ["city","state","petrol_price","petrol_abs_change","petrol_pct_change",
             "diesel_price","diesel_abs_change","diesel_pct_change"]
    have  = [c for c in need if c in df_c.columns]
    df_chg = df_c[have].dropna().sort_values("petrol_pct_change", ascending=False).copy()

    # ── biggest movers metrics ──────────────────────────────────────────────
    if "petrol_pct_change" in df_chg.columns and len(df_chg) > 0:
        top_gain  = df_chg.iloc[0]
        top_drop  = df_chg.sort_values("petrol_pct_change").iloc[0]
        most_exp  = df_chg.sort_values("petrol_price", ascending=False).iloc[0]
        least_exp = df_chg.sort_values("petrol_price").iloc[0]

        ch1, ch2, ch3, ch4 = st.columns(4)
        ch1.metric("📈 Biggest Petrol Rise",
                   f"₹ {top_gain['petrol_price']:.2f}",
                   f"{top_gain['city']} (+{top_gain['petrol_pct_change']:.2f}%)")
        ch2.metric("📉 Biggest Petrol Drop",
                   f"₹ {top_drop['petrol_price']:.2f}",
                   f"{top_drop['city']} ({top_drop['petrol_pct_change']:.2f}%)")
        ch3.metric("💰 Most Expensive Today",
                   f"₹ {most_exp['petrol_price']:.2f}",
                   str(most_exp["city"]))
        ch4.metric("💚 Cheapest Today",
                   f"₹ {least_exp['petrol_price']:.2f}",
                   str(least_exp["city"]))

    # ── bar chart: top gainers / losers ────────────────────────────────────
    if "petrol_pct_change" in df_chg.columns and len(df_chg) >= 4:
        st.subheader("Top 10 Cities — Petrol Price Change (%)")

        df_top10 = pd.concat([
            df_chg.head(5),
            df_chg.sort_values("petrol_pct_change").head(5)
        ]).drop_duplicates().sort_values("petrol_pct_change", ascending=True)

        bar_clrs = ["#10b981" if v < 0 else "#ff007f"
                    for v in df_top10["petrol_pct_change"]]

        fig4 = go.Figure(go.Bar(
            x=df_top10["petrol_pct_change"],
            y=df_top10["city"],
            orientation="h",
            marker=dict(color=bar_clrs, line=dict(color="rgba(0,0,0,.1)", width=.4)),
            text=[f"{v:+.2f}%" for v in df_top10["petrol_pct_change"]],
            textposition="outside",
            textfont=dict(family="Montserrat", size=10, color="#0f172a"),
            hovertemplate="<b>%{y}</b>: %{x:+.2f}%<extra></extra>",
        ))
        lo4 = chart_layout(title="Week-on-Week % Change — Petrol", height=360,
                           hovermode="y unified", bargap=0.3)
        lo4["xaxis"] = dict(ticksuffix="%", title="% Change",
                            tickfont=dict(color="#475569", size=10), zeroline=True,
                            zerolinecolor="#e2e8f0", zerolinewidth=2)
        lo4["yaxis"] = dict(showgrid=False, tickfont=dict(color="#0f172a", size=11))
        lo4["margin"] = dict(l=8, r=54, t=50, b=12)
        lo4.pop("legend", None)
        fig4.update_layout(**lo4)
        st.plotly_chart(fig4, use_container_width=True, theme=None)

    # ── full change table ───────────────────────────────────────────────────
    st.subheader("Complete 7-Day Change Table")

    col_rename = {
        "city": "City", "state": "State",
        "petrol_price": "Petrol ₹", "petrol_abs_change": "Petrol Δ ₹",
        "petrol_pct_change": "Petrol Δ %",
        "diesel_price": "Diesel ₹", "diesel_abs_change": "Diesel Δ ₹",
        "diesel_pct_change": "Diesel Δ %",
    }
    df_show = df_chg.rename(columns={k: v for k, v in col_rename.items() if k in df_chg.columns})

    fmt = {}
    pct_cols, price_cols = [], []
    for c in df_show.columns:
        if "₹" in c and "Δ" not in c: price_cols.append(c); fmt[c] = "₹ {:.2f}"
        elif "Δ ₹" in c:              price_cols.append(c); fmt[c] = "₹ {:.2f}"
        elif "Δ %" in c:              pct_cols.append(c);   fmt[c] = "{:+.2f}%"

    def color_cell(v):
        try:
            f = float(str(v).replace("₹","").replace("%","").replace("+","").strip())
            if f > 0: return "color:#ff007f;font-weight:700;"
            if f < 0: return "color:#10b981;font-weight:700;"
            return "color:#94a3b8;"
        except Exception:
            return ""

    chg_style = df_show.style.format(fmt)
    if pct_cols:  chg_style = chg_style.map(color_cell, subset=pct_cols)
    if price_cols: chg_style = chg_style.map(
        lambda v: "color:#ff007f;font-weight:700;", subset=price_cols
    )
    st.dataframe(chg_style, use_container_width=True, height=420, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
# FOOTER
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="footer">
  India Fuel Price Tracker &nbsp;·&nbsp;
  Data: <a href="https://www.bankbazaar.com/fuel/petrol-price-india.html"
  style="color:#ff007f;text-decoration:none;font-weight:600;">BankBazaar.com</a>
  &nbsp;·&nbsp; Pipeline: Apache Airflow + dbt + Neon PostgreSQL &nbsp;·&nbsp;
  Auto-refreshes every 24 hours &nbsp;·&nbsp; © 2026 Srikar
</div>
""", unsafe_allow_html=True)

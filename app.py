"""
LivePulse — Real-Time Multi-Source Analytics Dashboard.

Run with:
    streamlit run app.py

For continuous background collection even while the dashboard
is closed, also run in a separate terminal:
    python -m livepulse_core.scheduler
"""

import sys
import os
from datetime import datetime, timezone

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Make sure Python can find the livepulse_core/ package that sits next to
# this file, regardless of the working directory app.py was launched from.
_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

try:
    from livepulse_core.config import settings
    from livepulse_core.collector import collect_all
    from livepulse_core.db import init_db, get_recent_history
except ModuleNotFoundError as exc:
    st.error(
        "**Can't find the `livepulse_core` folder.**\n\n"
        f"This app expects a folder named `livepulse_core` in the same "
        f"directory as `app.py` (currently: `{_APP_DIR}`).\n\n"
        "Checklist:\n"
        "1. Open that folder and confirm `livepulse_core/` is there, "
        "sitting *next to* `app.py` (not one level up or down).\n"
        "2. Confirm `livepulse_core/__init__.py` exists inside it.\n"
        "3. Run Streamlit from inside the `LivePulse` project folder: "
        "`cd LivePulse` then `streamlit run app.py`.\n"
        "4. If you're using a venv, make sure it's activated in the same "
        "terminal before running Streamlit."
    )
    st.exception(exc)
    st.stop()

try:
    from streamlit_autorefresh import st_autorefresh
    AUTO_REFRESH_AVAILABLE = True
except ImportError:
    AUTO_REFRESH_AVAILABLE = False


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="LivePulse | Real-Time Analytics",
    page_icon="📡",
    layout="wide",
    initial_sidebar_state="expanded",
)

COIN_META = {
    "bitcoin": {"name": "Bitcoin", "symbol": "BTC", "icon": "₿", "color": "#ff9f1c"},
    "ethereum": {"name": "Ethereum", "symbol": "ETH", "icon": "◆", "color": "#9b5cff"},
    "solana": {"name": "Solana", "symbol": "SOL", "icon": "◎", "color": "#18e3a2"},
    "binancecoin": {"name": "Binance Coin", "symbol": "BNB", "icon": "◆", "color": "#f3c62c"},
}
CRYPTO_IDS = [c.strip() for c in settings.crypto_ids.split(",") if c.strip()]
SOURCE_NAMES = ["crypto", "weather", "aqi"]
SOURCE_LABELS = {"crypto": "Crypto API", "weather": "Weather API", "aqi": "AQI API"}

PAGES = [
    ("Overview", "⌂"),
    ("Crypto Market", "₿"),
    ("Market Trends", "▥"),
    ("Weather", "☀️"),
    ("Air Quality", "≋"),
    ("Alerts", "🔔"),
    ("System Status", "⚙"),
    ("About", "ⓘ"),
]


def page_key(name):
    return name.replace(" ", "_")


# ============================================================
# DATA COLLECTION (throttled to refresh_seconds)
# ============================================================

init_db()

if "last_collection" not in st.session_state:
    st.session_state.last_collection = None
if "api_status" not in st.session_state:
    st.session_state.api_status = {}
if "active_page" not in st.session_state:
    st.session_state.active_page = "Overview"

force_refresh = st.session_state.pop("force_refresh", False)
now_utc = datetime.now(timezone.utc)

should_collect = force_refresh or st.session_state.last_collection is None
if not should_collect:
    elapsed = (now_utc - st.session_state.last_collection).total_seconds()
    should_collect = elapsed >= settings.refresh_seconds

if should_collect:
    results = collect_all()
    st.session_state.api_status = results
    st.session_state.last_collection = now_utc

if AUTO_REFRESH_AVAILABLE:
    st_autorefresh(interval=settings.refresh_seconds * 1000, key="livepulse_autorefresh")

try:
    raw_df = get_recent_history(limit=3000)
    DB_ERROR = None
except Exception as exc:
    raw_df = pd.DataFrame()
    DB_ERROR = str(exc)


# ============================================================
# DATA HELPERS
# ============================================================

def clean_dataframe(df):
    if df.empty:
        return df
    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="mixed", utc=True, errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["timestamp"]).sort_values("timestamp")


def latest_row(df, source, entity=None, metric=None):
    if df.empty:
        return None
    temp = df[df["source"].astype(str).str.lower() == source.lower()]
    if entity is not None:
        temp = temp[temp["entity"].astype(str).str.lower() == entity.lower()]
    if metric is not None:
        temp = temp[temp["metric"].astype(str).str.lower() == metric.lower()]
    if temp.empty:
        return None
    return temp.sort_values("timestamp").iloc[-1]


def latest_value(df, source, entity=None, metric=None):
    row = latest_row(df, source, entity, metric)
    if row is None:
        return None
    try:
        return float(row.get("value"))
    except (TypeError, ValueError):
        return None


def latest_extra(df, source, entity=None, metric=None):
    row = latest_row(df, source, entity, metric)
    return "" if row is None else str(row.get("extra", "") or "")


def crypto_change(df, coin):
    extra = latest_extra(df, "crypto", coin, "Price")
    try:
        return float(extra.replace("% 24h", "").replace("+", "").strip())
    except (ValueError, TypeError):
        return None


def sentiment_from_changes(changes):
    valid = [c for c in changes if c is not None]
    if not valid:
        return "Neutral", 50
    avg = sum(valid) / len(valid)
    score = int(max(0, min(100, 50 + avg * 12)))
    label = "Positive" if score >= 65 else "Negative" if score <= 35 else "Neutral"
    return label, score


def aqi_label_us(value):
    if value is None:
        return "No Data", "#9aa7bd", "rgba(154,167,189,.12)"
    if value <= 50:
        return "Good", "#43f09a", "rgba(42,227,140,.10)"
    if value <= 100:
        return "Moderate", "#f6c945", "rgba(246,201,69,.10)"
    if value <= 150:
        return "Unhealthy (Sensitive)", "#ff9f4d", "rgba(255,159,77,.10)"
    if value <= 200:
        return "Unhealthy", "#ff5b67", "rgba(255,91,103,.10)"
    return "Very Unhealthy", "#c968ff", "rgba(201,104,255,.10)"


def weather_icon(code):
    if code is None:
        return "🌤️"
    code = int(code)
    if code == 0:
        return "☀️"
    if code in (1, 2):
        return "⛅"
    if code == 3:
        return "☁️"
    if code in (45, 48):
        return "🌫️"
    if 51 <= code <= 67:
        return "🌧️"
    if 71 <= code <= 77:
        return "🌨️"
    if 80 <= code <= 82:
        return "🌦️"
    if 95 <= code <= 99:
        return "⛈️"
    return "🌤️"


def fmt_time_local(iso_value):
    if not iso_value:
        return "--"
    try:
        ts = pd.Timestamp(iso_value)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        return ts.tz_convert("Asia/Kolkata").strftime("%d %b %Y %I:%M:%S %p")
    except Exception:
        return "--"


def fmt_clock(iso_value):
    if not iso_value:
        return "--"
    try:
        ts = pd.Timestamp(iso_value)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        return ts.tz_convert("Asia/Kolkata").strftime("%I:%M %p")
    except Exception:
        return "--"


def hex_to_rgba(hex_color, alpha=0.15):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def fmt_large(value):
    if value is None:
        return "--"
    abs_v = abs(value)
    if abs_v >= 1e12:
        return f"${value / 1e12:.2f}T"
    if abs_v >= 1e9:
        return f"${value / 1e9:.2f}B"
    if abs_v >= 1e6:
        return f"${value / 1e6:.2f}M"
    if abs_v >= 1e3:
        return f"${value / 1e3:.2f}K"
    return f"${value:,.2f}"


def price_series(df, coin, limit=40):
    temp = df[(df["source"].str.lower() == "crypto") & (df["entity"].str.lower() == coin.lower())
              & (df["metric"].str.lower() == "price")].sort_values("timestamp")
    return temp["value"].tolist()[-limit:]


def svg_sparkline(values, width=100, height=32, color="#28e58c", stroke=2.2):
    if not values or len(values) < 2:
        return f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}"></svg>'
    lo, hi = min(values), max(values)
    rng = (hi - lo) or 1
    step = width / (len(values) - 1)
    pts = []
    for i, v in enumerate(values):
        x = i * step
        y = height - 3 - ((v - lo) / rng) * (height - 6)
        pts.append(f"{x:.1f},{y:.1f}")
    points = " ".join(pts)
    last_x, last_y = pts[-1].split(",")
    return f"""
    <svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">
        <polyline points="{points}" fill="none" stroke="{color}" stroke-width="{stroke}"
            stroke-linecap="round" stroke-linejoin="round" />
        <circle cx="{last_x}" cy="{last_y}" r="2.6" fill="{color}" />
    </svg>
    """


def weather_condition_text(code):
    if code is None:
        return "Conditions unavailable"
    code = int(code)
    mapping = {
        0: "Clear Sky", 1: "Mostly Clear", 2: "Partly Cloudy", 3: "Overcast",
        45: "Fog", 48: "Depositing Fog",
    }
    if code in mapping:
        return mapping[code]
    if 51 <= code <= 67:
        return "Rainy"
    if 71 <= code <= 77:
        return "Snowy"
    if 80 <= code <= 82:
        return "Rain Showers"
    if 95 <= code <= 99:
        return "Thunderstorm"
    return "Mild Conditions"


def radial_gauge_html(value, max_value, color, label, sublabel, size=150):
    pct = 0 if value is None else max(0, min(1, value / max_value))
    deg = pct * 360
    inner = size - 26
    display = f"{value:.0f}" if value is not None else "--"
    return f"""
    <div style="width:{size}px; height:{size}px; margin:6px auto; position:relative;
        border-radius:50%; background: conic-gradient({color} {deg}deg, rgba(255,255,255,.07) {deg}deg);
        display:flex; align-items:center; justify-content:center;">
        <div style="width:{inner}px; height:{inner}px; border-radius:50%;
            background: radial-gradient(circle, #0c1526 60%, #0a1220 100%);
            display:flex; flex-direction:column; align-items:center; justify-content:center;
            border: 1px solid rgba(255,255,255,.06);">
            <div style="font-size:{size * 0.24:.0f}px; font-weight:900; color:{color}; line-height:1;">{display}</div>
            <div style="font-size:11px; color:#8fa; color:{color}; font-weight:700; margin-top:4px;">{label}</div>
            <div style="font-size:9.5px; color:#8795ac; margin-top:2px;">{sublabel}</div>
        </div>
    </div>
    """


def pollutant_bar_html(label, value, max_value, unit, color):
    pct = 0 if value is None else max(3, min(100, (value / max_value) * 100))
    value_text = f"{value:.1f}" if value is not None else "--"
    return f"""
    <div style="margin-bottom:14px;">
        <div style="display:flex; justify-content:space-between; font-size:12px; margin-bottom:5px;">
            <span style="color:#c3cde0; font-weight:600;">{label}</span>
            <span style="color:{color}; font-weight:800;">{value_text} <span style="color:#8795ac; font-weight:500; font-size:10px;">{unit}</span></span>
        </div>
        <div style="height:8px; border-radius:6px; background:rgba(255,255,255,.06); overflow:hidden;">
            <div style="height:100%; width:{pct}%; border-radius:6px;
                background: linear-gradient(90deg, {color}99, {color});
                box-shadow: 0 0 10px {color}66;"></div>
        </div>
    </div>
    """


df = clean_dataframe(raw_df)


# ============================================================
# REUSABLE HTML COMPONENTS
# ============================================================

def crypto_card_html(coin, price, change, big=False):
    meta = COIN_META.get(coin, {"name": coin, "symbol": coin[:4].upper(), "icon": "●", "color": "#888"})
    price_text = f"${price:,.2f}" if price is not None else "No Data"
    if change is None:
        change_text, change_class = "Waiting for data", "neutral"
    else:
        arrow = "▲" if change >= 0 else "▼"
        change_class = "positive" if change >= 0 else "negative"
        change_text = f"{arrow} {abs(change):.2f}% (24h)"
    size_class = "crypto-card-big" if big else ""
    return f"""
    <div class="crypto-card {size_class} fade-in" style="border-top-color:{meta['color']};">
        <div style="display:flex; align-items:center;">
            <div class="coin-icon" style="background:{hex_to_rgba(meta['color'], .18)}; color:{meta['color']};">{meta['icon']}</div>
            <div>
                <div class="coin-name">{meta['name']}</div>
                <div class="coin-symbol">{meta['symbol']}</div>
            </div>
        </div>
        <div class="coin-price">{price_text}</div>
        <div class="coin-change {change_class}">{change_text}</div>
    </div>
    """


def sentiment_card_html(label, score):
    angle = (score / 100) * 180 - 90
    color = "#28e58c" if score >= 65 else "#ff5b67" if score <= 35 else "#f6c945"
    return f"""
    <div class="section-card sentiment fade-in">
        <div style="width:100%; text-align:left; font-size:13px; font-weight:800;">📊 Market Sentiment</div>
        <div class="gauge-wrap">
            <div class="gauge-arc"></div>
            <div class="gauge-needle" style="transform:translateX(-50%) rotate({angle}deg);"></div>
            <div class="gauge-center-dot"></div>
        </div>
        <div class="sentiment-label" style="color:{color};">{label}</div>
        <div class="sentiment-small">Derived from 24h crypto movement</div>
        <div style="margin-top:5px; color:{color}; font-weight:800; font-size:12px;">{score}/100</div>
    </div>
    """


def weather_card_html(temperature, humidity, wind, feels_like, icon, sunrise, sunset, big=False):
    pad = "22px" if big else "15px"
    temp_size = "56px" if big else "40px"
    return f"""
    <div class="section-card fade-in" style="padding:{pad};">
        <div class="location">📍 {settings.aqi_city}</div>
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <div>
                <div class="big-value" style="font-size:{temp_size};">{f"{temperature:.1f}" if temperature is not None else "--"}<span class="big-unit">°C</span></div>
                <div style="color:#a9b5c8; font-size:13px;">Current Conditions</div>
            </div>
            <div class="weather-icon">{icon}</div>
        </div>
        <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:7px; margin-top:14px;">
            <div class="metric-box">
                <div class="metric-label">Humidity</div>
                <div class="metric-value">{f"{humidity:.0f}%" if humidity is not None else "--"}</div>
            </div>
            <div class="metric-box">
                <div class="metric-label">Wind</div>
                <div class="metric-value">{f"{wind:.1f}" if wind is not None else "--"}<span style="font-size:9px;">km/h</span></div>
            </div>
            <div class="metric-box">
                <div class="metric-label">Feels Like</div>
                <div class="metric-value">{f"{feels_like:.1f}°" if feels_like is not None else "--"}</div>
            </div>
        </div>
        <div style="display:flex; justify-content:space-between; margin-top:12px; padding:10px; border-radius:9px; background:rgba(255,255,255,.03); font-size:11px; color:#a9b5c8;">
            <span>🌅 Sunrise: <b>{fmt_clock(sunrise)}</b></span>
            <span>🌇 Sunset: <b>{fmt_clock(sunset)}</b></span>
        </div>
    </div>
    """


def aqi_card_html(us_aqi, pm25, pm10, o3, no2, big=False):
    aqi_text, aqi_color, aqi_bg = aqi_label_us(us_aqi)
    pad = "22px" if big else "15px"
    num_size = "64px" if big else "48px"
    return f"""
    <div class="section-card fade-in" style="padding:{pad};">
        <div style="text-align:center; padding:16px 8px; border-radius:12px; background:{aqi_bg}; border:1px solid {aqi_color}44; margin-bottom:12px;">
            <div style="font-size:10px; color:#a0b0c5; text-transform:uppercase; letter-spacing:1px;">AQI (US)</div>
            <div class="aqi-number" style="color:{aqi_color}; font-size:{num_size};">{f"{us_aqi:.0f}" if us_aqi is not None else "--"}</div>
            <div class="aqi-tag" style="color:{aqi_color};">{aqi_text}</div>
        </div>
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px;">
            <div class="metric-box"><div class="metric-label">PM2.5</div><div class="metric-value">{f"{pm25:.1f}" if pm25 is not None else "--"}</div></div>
            <div class="metric-box"><div class="metric-label">PM10</div><div class="metric-value">{f"{pm10:.1f}" if pm10 is not None else "--"}</div></div>
            <div class="metric-box"><div class="metric-label">O3</div><div class="metric-value">{f"{o3:.1f}" if o3 is not None else "--"}</div></div>
            <div class="metric-box"><div class="metric-label">NO2</div><div class="metric-value">{f"{no2:.1f}" if no2 is not None else "--"}</div></div>
        </div>
        <div class="aqi-note" style="background:{aqi_bg}; color:{aqi_color};">
            🍃 Air quality is currently {aqi_text.lower()}.
        </div>
    </div>
    """


def line_chart(temp_df, color, unit, height=250, fill=True):
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=temp_df["timestamp"], y=temp_df["value"], mode="lines+markers",
        line=dict(color=color, width=2.5), marker=dict(size=5, color=color),
        fill="tozeroy" if fill else None, fillcolor=hex_to_rgba(color, 0.15) if fill else None,
        hovertemplate=f"%{{x|%d %b %H:%M}}<br>%{{y:.1f}} {unit}<extra></extra>",
    ))
    fig.update_layout(
        height=height, margin=dict(l=5, r=5, t=10, b=5),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#aebbd0"),
        xaxis=dict(showgrid=True, gridcolor="rgba(120,150,190,.09)", tickformat="%H:%M"),
        yaxis=dict(showgrid=True, gridcolor="rgba(120,150,190,.09)", ticksuffix=f" {unit}"),
    )
    return fig


def crypto_comparison_chart(df, height=320):
    chart_df = df[(df["source"].str.lower() == "crypto") & (df["metric"].str.lower() == "price")].copy()
    parts = []
    for coin in CRYPTO_IDS:
        temp = chart_df[chart_df["entity"].str.lower() == coin.lower()].sort_values("timestamp")
        if temp.empty:
            continue
        base = temp["value"].iloc[0]
        if base:
            temp = temp.copy()
            temp["pct"] = (temp["value"] - base) / base * 100
            temp["symbol"] = COIN_META.get(coin, {}).get("symbol", coin)
            parts.append(temp)
    if not parts:
        return None
    plot_df = pd.concat(parts)
    fig = go.Figure()
    for coin in CRYPTO_IDS:
        meta = COIN_META.get(coin, {})
        temp = plot_df[plot_df["symbol"] == meta.get("symbol")]
        if temp.empty:
            continue
        fig.add_trace(go.Scatter(
            x=temp["timestamp"], y=temp["pct"], mode="lines", name=meta.get("symbol"),
            line=dict(width=2.5, color=meta.get("color")),
            hovertemplate=f"{meta.get('symbol')}<br>%{{x|%d %b %H:%M}}<br>%{{y:.2f}}%<extra></extra>",
        ))
    fig.update_layout(
        height=height, margin=dict(l=5, r=5, t=5, b=5),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#b8c4d8"),
        legend=dict(orientation="h", y=1.08, x=0, font=dict(size=11)),
        xaxis=dict(showgrid=True, gridcolor="rgba(130,160,200,.10)", tickformat="%H:%M"),
        yaxis=dict(showgrid=True, gridcolor="rgba(130,160,200,.10)", zeroline=True,
                   zerolinecolor="rgba(255,255,255,.12)", ticksuffix="%"),
        hovermode="x unified",
    )
    return fig


# ============================================================
# GLOBAL CSS
# ============================================================

st.html("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

:root {
    --border: rgba(111, 180, 255, 0.18);
    --text: #f5f7ff;
    --muted: #8d9ab3;
    --cyan: #16d8ff;
    --green: #28e58c;
    --yellow: #f6c945;
    --red: #ff5b67;
}
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

@keyframes fadeInUp {
    from { opacity:0; transform: translateY(10px); }
    to { opacity:1; transform: translateY(0); }
}
.fade-in { animation: fadeInUp .45s ease both; }

.stApp {
    background:
        radial-gradient(circle at 8% 5%, rgba(0,217,255,.13), transparent 24%),
        radial-gradient(circle at 92% 8%, rgba(137,74,255,.15), transparent 28%),
        radial-gradient(circle at 70% 70%, rgba(0,105,255,.07), transparent 26%),
        linear-gradient(135deg, #050914 0%, #07111f 45%, #070714 100%);
    color: var(--text);
}
.main .block-container { max-width: 1400px; padding-top: 1rem; padding-bottom: 3rem; }
[data-testid="stSidebar"] {
    min-width: 300px !important; max-width: 300px !important;
    background: radial-gradient(circle at 50% 80%, rgba(0,102,255,.14), transparent 34%),
        linear-gradient(180deg, #050914 0%, #07111f 60%, #040711 100%);
    border-right: 1px solid rgba(104,164,255,.16);
}
#MainMenu, footer { visibility: hidden; }
header { background: transparent !important; }

.brand { padding: 8px 10px 18px 10px; }
.brand-title {
    font-size: 30px; font-weight: 900; letter-spacing: -1.4px;
    background: linear-gradient(90deg,#fff,#16d8ff,#9b5cff,#16d8ff);
    background-size: 200% auto;
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    animation: shine 6s linear infinite;
}
@keyframes shine { to { background-position: 200% center; } }
.brand-subtitle { color: #a1aec5; font-size: 13px; line-height: 1.45; margin-top: 4px; }

/* Sidebar nav buttons (real, clickable) */
[class*="st-key-navbtn_"] button {
    background: transparent !important;
    border: 1px solid transparent !important;
    color: #aab6ca !important;
    justify-content: flex-start !important;
    font-weight: 600 !important;
    font-size: 14px !important;
    padding: 10px 14px !important;
    border-radius: 10px !important;
    box-shadow: none !important;
    transition: all .15s ease !important;
    width: 100% !important;
}
[class*="st-key-navbtn_"] button p { text-align: left !important; width: 100%; }
[class*="st-key-navbtn_"] button:hover {
    background: rgba(255,255,255,.06) !important;
    color: #fff !important;
    border-color: rgba(120,170,255,.25) !important;
    transform: translateX(2px);
}
[class*="st-key-btn_refresh_now"] button {
    background: linear-gradient(90deg, rgba(30,92,255,.6), rgba(0,214,255,.4)) !important;
    border: 1px solid rgba(0,203,255,.45) !important; color:#fff !important; font-weight:700 !important;
    box-shadow: 0 6px 20px rgba(0,150,255,.18) !important;
}
[class*="st-key-btn_refresh_now"] button:hover { filter: brightness(1.12); }

.src-row { display:flex; justify-content:space-between; padding:6px 2px; font-size:12px; }

.sidebar-globe {
    position: relative; width: 236px; height: 190px; margin: 14px auto;
    border-radius: 50%;
    background: radial-gradient(circle at 37% 30%, rgba(45,195,255,.55), transparent 8%),
        radial-gradient(circle at 55% 45%, rgba(33,126,255,.28), transparent 32%),
        radial-gradient(circle at 45% 52%, #061d42 0%, #031128 52%, #020817 72%);
    box-shadow: 0 0 35px rgba(0,149,255,.22), inset -24px -18px 55px rgba(0,0,0,.55);
    border: 1px solid rgba(45,175,255,.22);
    animation: pulse-glow 4s ease-in-out infinite;
}
@keyframes pulse-glow {
    0%, 100% { box-shadow: 0 0 35px rgba(0,149,255,.22), inset -24px -18px 55px rgba(0,0,0,.55); }
    50% { box-shadow: 0 0 50px rgba(0,190,255,.34), inset -24px -18px 55px rgba(0,0,0,.55); }
}
.globe-lights {
    position:absolute; inset:0;
    background:
        radial-gradient(circle at 29% 41%, #42d8ff 0 1px, transparent 2px),
        radial-gradient(circle at 39% 58%, #6df0c4 0 1px, transparent 2px),
        radial-gradient(circle at 51% 36%, #5bd8ff 0 1px, transparent 2px),
        radial-gradient(circle at 66% 55%, #8af5d1 0 1px, transparent 2px),
        radial-gradient(circle at 47% 66%, #48d9ff 0 1px, transparent 2px),
        radial-gradient(circle at 72% 39%, #54d7ff 0 1px, transparent 2px);
    filter: drop-shadow(0 0 4px rgba(50,205,255,.65));
}
.sidebar-version {
    padding: 12px 14px; border: 1px solid rgba(100,150,255,.18); border-radius: 12px;
    background: linear-gradient(145deg, rgba(14,25,46,.86), rgba(6,12,25,.9));
    color: #7888a2; font-size: 10px; line-height: 1.5;
}
.sidebar-version b { color: #eaf2ff; font-size: 13px; }

.topbar { display:flex; align-items:center; gap:10px; padding: 4px 0 16px 0;
    border-bottom: 1px solid rgba(90,145,220,.12); margin-bottom: 10px; }
.top-status {
    flex:1; min-height:58px; padding:10px 14px; border-radius:12px;
    border:1px solid rgba(103,159,255,.18);
    background: linear-gradient(145deg, rgba(15,27,48,.96), rgba(8,15,29,.92));
    transition: all .2s ease;
}
.top-status:hover { border-color: rgba(103,159,255,.4); transform: translateY(-2px); }
.top-status-live { border-color: rgba(40,229,140,.3); box-shadow: 0 0 20px rgba(40,229,140,.08); }
.top-status-label { font-size: 10px; color:#8290a8; margin-top:2px; }
.top-status-value { font-size: 15px; font-weight: 800; color:#f4f7ff; }
.live-text { color: var(--green); }
.live-dot {
    display:inline-block; width:8px; height:8px; border-radius:50%; background:var(--green);
    box-shadow:0 0 8px var(--green); margin-right:4px; animation: blink 1.6s ease-in-out infinite;
}
@keyframes blink { 0%,100%{opacity:1;} 50%{opacity:.4;} }

.welcome-title { font-size: 22px; font-weight: 800; }
.welcome-subtitle { color: var(--muted); font-size: 13px; margin-top: 3px; }
.update-pill {
    padding: 11px 15px; border:1px solid rgba(103,159,255,.16); border-radius:12px;
    background: rgba(255,255,255,.025); color:#b6c1d4; font-size:12px; text-align:right;
}

.page-header { display:flex; align-items:center; gap:10px; margin: 4px 0 18px 0; }
.page-header-icon {
    width:38px; height:38px; border-radius:11px; display:flex; align-items:center; justify-content:center;
    font-size:18px; background: linear-gradient(135deg, rgba(30,92,255,.4), rgba(0,214,255,.18));
    border: 1px solid rgba(0,203,255,.3);
}
.page-header-title { font-size:22px; font-weight:800; }
.page-header-sub { color:var(--muted); font-size:12.5px; margin-top:1px; }

.section-title { font-size: 15px; font-weight: 800; margin: 6px 0 11px 2px; display:flex; align-items:center; gap:6px; }

.section-card {
    border:1px solid var(--border); border-radius:14px;
    background: linear-gradient(145deg, rgba(12,21,38,.90), rgba(7,13,26,.82));
    box-shadow: 0 14px 40px rgba(0,0,0,.18); padding:15px; height:100%;
    transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease;
}
.section-card:hover { transform: translateY(-3px); box-shadow: 0 20px 50px rgba(0,120,255,.14); border-color: rgba(120,170,255,.32); }

.crypto-card {
    min-height:150px; padding:15px; border-radius:14px; border-top:3px solid #888;
    background: linear-gradient(145deg, rgba(19,28,47,.92), rgba(9,15,28,.92));
    border-left:1px solid rgba(255,255,255,.08); border-right:1px solid rgba(255,255,255,.08);
    border-bottom:1px solid rgba(255,255,255,.08);
    position:relative; overflow:hidden; transition: transform .2s ease, box-shadow .2s ease;
}
.crypto-card:hover { transform: translateY(-4px); box-shadow: 0 18px 40px rgba(0,0,0,.35); }
.crypto-card-big { min-height:190px; padding:22px; }
.crypto-card-big .coin-price { font-size:32px; }
.coin-icon {
    width:34px; height:34px; display:inline-flex; align-items:center; justify-content:center;
    border-radius:50%; font-size:19px; margin-right:8px;
}
.coin-name { font-weight:700; font-size:14px; }
.coin-symbol { color:#7f8ca3; font-size:11px; margin-top:2px; }
.coin-price { font-size:25px; font-weight:800; margin-top:13px; letter-spacing:-.7px; }
.coin-change { font-size:12px; font-weight:700; margin-top:5px; }
.positive { color: var(--green); }
.negative { color: var(--red); }
.neutral { color:#b0bacb; }

.sentiment { min-height:150px; display:flex; flex-direction:column; justify-content:center; align-items:center; }
.gauge-wrap { width:120px; height:64px; position:relative; margin:10px auto 4px; }
.gauge-arc {
    width:120px; height:60px; border-radius:120px 120px 0 0; overflow:hidden;
    background: conic-gradient(from 270deg at 50% 100%, #ff5b67 0deg, #f6c945 90deg, #28e58c 180deg);
    -webkit-mask: radial-gradient(circle at 50% 100%, transparent 56%, black 57%);
            mask: radial-gradient(circle at 50% 100%, transparent 56%, black 57%);
}
.gauge-needle {
    position:absolute; left:50%; bottom:0; width:2px; height:50px; background:#fff;
    transform-origin:bottom center; box-shadow:0 0 8px #fff; transition: transform .6s ease;
}
.gauge-center-dot {
    position:absolute; left:50%; bottom:-4px; width:10px; height:10px; border-radius:50%;
    background:#fff; transform:translateX(-50%); box-shadow:0 0 8px #fff;
}
.sentiment-label { font-size:18px; font-weight:800; margin-top:8px; }
.sentiment-small { color:#8e9bb0; font-size:11px; text-align:center; }

.location { color:#8f9cb1; font-size:12px; margin-bottom:5px; }
.big-value { font-size:40px; font-weight:900; letter-spacing:-1.4px; }
.big-unit { color:#9eabc1; font-size:14px; }
.weather-icon { font-size:50px; text-align:center; }
.metric-box {
    border-radius:10px; padding:10px; background:rgba(255,255,255,.035);
    border:1px solid rgba(102,159,255,.13); text-align:center; transition: background .2s ease;
}
.metric-box:hover { background: rgba(255,255,255,.06); }
.metric-label { color:#8795ac; font-size:10px; text-transform:uppercase; letter-spacing:.6px; }
.metric-value { font-size:16px; font-weight:800; margin-top:4px; }

.aqi-number { font-size:48px; font-weight:900; line-height:1; }
.aqi-tag { font-weight:800; font-size:14px; margin-top:4px; }
.aqi-note { margin-top:12px; padding:10px; border-radius:10px; font-size:11px; }

.system-row {
    display:flex; justify-content:space-between; align-items:center;
    padding:9px 0; border-bottom:1px solid rgba(255,255,255,.055); font-size:12.5px;
}
.system-row:last-child { border-bottom:0; }
.system-ok { color: var(--green); font-weight:700; }
.system-warn { color: var(--yellow); font-weight:700; }

.alert-row { display:flex; gap:10px; padding:10px 0; border-bottom:1px solid rgba(255,255,255,.055); font-size:12px; }
.alert-row:last-child { border-bottom:0; }
.alert-dot { width:9px; height:9px; border-radius:50%; margin-top:4px; flex-shrink:0; }
.alert-green { background:var(--green); box-shadow:0 0 9px var(--green); }
.alert-blue { background:var(--cyan); box-shadow:0 0 9px var(--cyan); }
.alert-yellow { background:var(--yellow); box-shadow:0 0 9px var(--yellow); }
.alert-red { background:var(--red); box-shadow:0 0 9px var(--red); }
.alert-title { font-weight:700; color:#dbe5f6; }
.alert-time { color:#68758b; margin-top:2px; }

.about-card { line-height:1.7; font-size:13.5px; color:#c3cde0; }
.about-card h4 { color:#fff; margin: 14px 0 6px 0; font-size:14px; }
.tech-pill {
    display:inline-block; padding:5px 12px; margin:3px 4px 3px 0; border-radius:20px;
    background: rgba(0,180,255,.1); border:1px solid rgba(0,180,255,.28); font-size:11.5px; color:#8fdcff;
}

.footer {
    margin-top:20px; padding:16px; border-top:1px solid rgba(255,255,255,.06);
    text-align:center; color:#67758c; font-size:11px;
}
.stTabs [data-baseweb="tab-list"] { gap: 6px; }
.stTabs [data-baseweb="tab"] {
    background: rgba(255,255,255,.04); border-radius: 10px !important; padding: 6px 16px !important;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(90deg, rgba(30,92,255,.5), rgba(0,214,255,.2)) !important;
}
[data-testid="stDataFrame"] { border-radius: 12px; overflow: hidden; }

/* ---------- CRYPTO MARKET (gold trading-terminal theme) ---------- */
.ticker-strip { display:flex; gap:10px; overflow-x:auto; padding:4px 2px 14px 2px; }
.ticker-pill {
    flex-shrink:0; display:flex; align-items:center; gap:8px; padding:8px 14px; border-radius:30px;
    background: linear-gradient(145deg, rgba(30,24,10,.6), rgba(15,12,5,.6));
    border: 1px solid rgba(240,185,61,.25); white-space:nowrap;
}
.spotlight-card {
    border-radius:18px; padding:26px; position:relative; overflow:hidden;
    background: linear-gradient(135deg, rgba(45,32,8,.9), rgba(15,12,8,.92));
    border: 1px solid rgba(240,185,61,.35); box-shadow: 0 20px 60px rgba(180,120,0,.12);
}
.spotlight-label {
    display:inline-block; padding:4px 12px; border-radius:20px; font-size:10.5px; font-weight:800;
    letter-spacing:.6px; text-transform:uppercase; background:rgba(240,185,61,.14); color:#f0b93d;
    border:1px solid rgba(240,185,61,.3);
}
.rank-row {
    display:flex; align-items:center; gap:14px; padding:13px 6px; border-bottom:1px solid rgba(255,255,255,.05);
}
.rank-row:last-child { border-bottom:0; }
.rank-num {
    width:26px; height:26px; border-radius:8px; background:rgba(240,185,61,.1); color:#f0b93d;
    font-weight:800; font-size:12px; display:flex; align-items:center; justify-content:center; flex-shrink:0;
}
.rank-bar-track { height:5px; border-radius:4px; background:rgba(255,255,255,.06); margin-top:6px; overflow:hidden; }
.rank-bar-fill { height:100%; border-radius:4px; background:linear-gradient(90deg,#f0b93d99,#f0b93d); }

/* ---------- MARKET TRENDS (violet analytics theme) ---------- */
.kpi-card {
    border-radius:14px; padding:16px; background: linear-gradient(145deg, rgba(30,20,50,.75), rgba(14,10,26,.8));
    border:1px solid rgba(140,100,255,.22); text-align:center;
}
.kpi-value { font-size:22px; font-weight:900; color:#c7a8ff; margin-top:4px; }
.kpi-label { font-size:10.5px; color:#9d8fc4; text-transform:uppercase; letter-spacing:.6px; }
.kpi-sub { font-size:11px; color:#8795ac; margin-top:3px; }

/* ---------- WEATHER (sky hero theme) ---------- */
.weather-hero {
    border-radius:20px; padding:28px 30px; position:relative; overflow:hidden;
    background: linear-gradient(135deg, #234e8f 0%, #4c6fb0 45%, #e0955f 100%);
    box-shadow: 0 24px 60px rgba(30,60,120,.35);
}
.weather-hero::before {
    content:""; position:absolute; inset:0; opacity:.15;
    background-image: radial-gradient(circle at 15% 20%, white 0 2px, transparent 3px),
        radial-gradient(circle at 35% 10%, white 0 1.5px, transparent 3px),
        radial-gradient(circle at 60% 25%, white 0 1.5px, transparent 3px),
        radial-gradient(circle at 80% 15%, white 0 2px, transparent 3px);
}
.weather-row { display:flex; align-items:center; gap:12px; padding:9px 0; border-bottom:1px solid rgba(255,255,255,.14); }
.weather-row:last-child { border-bottom:0; }
.weather-row-icon { font-size:18px; width:26px; text-align:center; }
.weather-row-label { color:rgba(255,255,255,.75); font-size:11.5px; flex:1; }
.weather-row-value { color:#fff; font-weight:800; font-size:14px; }

/* ---------- AIR QUALITY (eco theme) ---------- */
.aqi-hero {
    border-radius:18px; padding:24px; text-align:center;
    background: linear-gradient(160deg, rgba(10,35,25,.85), rgba(6,18,14,.9));
    border:1px solid rgba(40,229,140,.22);
}
.aqi-leaf-note {
    margin-top:14px; padding:10px 14px; border-radius:10px; font-size:12px; text-align:left;
    background:rgba(40,229,140,.08); border:1px solid rgba(40,229,140,.2); color:#a6f3cf;
}
</style>
""")


# ============================================================
# SIDEBAR (with real clickable navigation)
# ============================================================

with st.sidebar:
    st.html("""
    <div class="brand">
        <div class="brand-title">📡 LivePulse</div>
        <div class="brand-subtitle">Real-Time Multi-Source<br>Analytics Dashboard</div>
    </div>
    """)

    for name, icon in PAGES:
        if st.button(f"{icon}   {name}", key=f"navbtn_{page_key(name)}", use_container_width=True):
            st.session_state.active_page = name
            st.rerun()

    # Highlight whichever nav button is currently active
    st.html(f"""
    <style>
    [class*="st-key-navbtn_{page_key(st.session_state.active_page)}"] button {{
        color: #fff !important;
        background: linear-gradient(90deg, rgba(30,92,255,.4), rgba(0,214,255,.1)) !important;
        border-color: rgba(0,203,255,.4) !important;
        box-shadow: 0 0 18px rgba(0,150,255,.12) !important;
    }}
    </style>
    """)

    st.html("<hr style='border-color:rgba(255,255,255,.08); margin:14px 0;'>")

    status_html = ""
    for source in SOURCE_NAMES:
        result = st.session_state.api_status.get(source, {})
        ok = bool(result.get("ok"))
        dot = "🟢" if ok else "🔴"
        label = "ONLINE" if ok else "OFFLINE"
        color = "#28e58c" if ok else "#ff6872"
        status_html += (
            f'<div class="src-row"><span>{dot} {SOURCE_LABELS[source].replace(" API", "")}</span>'
            f'<span style="color:{color};">{label}</span></div>'
        )
    st.html(status_html)

    st.html("""
    <div class="sidebar-globe"><div class="globe-lights"></div></div>
    <div class="sidebar-version">
        <b>LivePulse v1.0</b><br>Automated Real-Time<br>Intelligence Platform
    </div>
    """)

    if st.button("↻  Refresh Now", key="btn_refresh_now", use_container_width=True):
        st.session_state.force_refresh = True
        st.rerun()


# ============================================================
# TOP STATUS BAR (shown on every page)
# ============================================================

online_count = sum(1 for s in SOURCE_NAMES if st.session_state.api_status.get(s, {}).get("ok"))
latest_ts = df["timestamp"].max() if not df.empty else None
now_local = datetime.now().astimezone()

st.html(f"""
<div class="topbar">
    <div class="top-status top-status-live">
        <div class="top-status-value live-text"><span class="live-dot"></span>LIVE</div>
        <div class="top-status-label">System Online</div>
    </div>
    <div class="top-status">
        <div class="top-status-value">📡 {online_count}/3</div>
        <div class="top-status-label">Data Sources</div>
    </div>
    <div class="top-status">
        <div class="top-status-value">🗄 SQLite</div>
        <div class="top-status-label">Database</div>
    </div>
    <div class="top-status">
        <div class="top-status-value">↻ {settings.refresh_seconds}s</div>
        <div class="top-status-label">Auto Refresh</div>
    </div>
    <div style="min-width:160px; text-align:right; padding-right:4px;">
        <div style="font-size:17px; font-weight:800;">🕒 {now_local.strftime("%I:%M:%S %p")}</div>
        <div style="color:#7f8ca3; font-size:11px;">{now_local.strftime("%d %b %Y")}</div>
    </div>
</div>
""")

if DB_ERROR:
    st.error(f"Database error: {DB_ERROR}")
    st.stop()

active = st.session_state.active_page
active_icon = dict(PAGES)[active]

PAGE_SUBTITLES = {
    "Overview": "Here's what's happening across your data sources.",
    "Crypto Market": "Live prices, 24h change, market cap and volume.",
    "Market Trends": "Cross-source trends over the current session.",
    "Weather": f"Current conditions for {settings.aqi_city}.",
    "Air Quality": f"Pollutant levels for {settings.aqi_city}.",
    "Alerts": "Notable changes detected in the latest data.",
    "System Status": "Pipeline health, data sources and raw records.",
    "About": "What LivePulse is and how it works.",
}

left, right = st.columns([1.7, 1], gap="medium")
with left:
    if active == "Overview":
        st.html("""
        <div class="welcome-title">Welcome back! 👋</div>
        <div class="welcome-subtitle">Here's what's happening across your data sources.</div>
        """)
    else:
        st.html(f"""
        <div class="page-header">
            <div class="page-header-icon">{active_icon}</div>
            <div>
                <div class="page-header-title">{active}</div>
                <div class="page-header-sub">{PAGE_SUBTITLES.get(active, "")}</div>
            </div>
        </div>
        """)
with right:
    st.html(f"""
    <div class="update-pill">📋 Last Update: <b>{fmt_time_local(latest_ts)}</b></div>
    """)

# Shared latest values used across multiple pages
crypto_rows = []
for coin in CRYPTO_IDS:
    crypto_rows.append({
        "coin": coin,
        "price": latest_value(df, "crypto", coin, "Price"),
        "change": crypto_change(df, coin),
        "market_cap": latest_value(df, "crypto", coin, "Market Cap"),
        "volume": latest_value(df, "crypto", coin, "24h Volume"),
    })
sentiment_label, sentiment_score = sentiment_from_changes([r["change"] for r in crypto_rows])

temperature = latest_value(df, "weather", settings.aqi_city, "Temperature")
humidity = latest_value(df, "weather", settings.aqi_city, "Humidity")
wind = latest_value(df, "weather", settings.aqi_city, "Wind Speed")
feels_like = latest_value(df, "weather", settings.aqi_city, "Feels Like")
w_code = latest_value(df, "weather", settings.aqi_city, "Weather Code")
sunrise = latest_extra(df, "weather", settings.aqi_city, "Sunrise")
sunset = latest_extra(df, "weather", settings.aqi_city, "Sunset")
w_icon = weather_icon(w_code)

us_aqi = latest_value(df, "aqi", settings.aqi_city, "US AQI")
pm25 = latest_value(df, "aqi", settings.aqi_city, "PM2.5")
pm10 = latest_value(df, "aqi", settings.aqi_city, "PM10")
o3 = latest_value(df, "aqi", settings.aqi_city, "O3")
no2 = latest_value(df, "aqi", settings.aqi_city, "NO2")
aqi_text, aqi_color, aqi_bg = aqi_label_us(us_aqi)


# ============================================================
# PAGE: OVERVIEW
# ============================================================

if active == "Overview":

    st.html('<div class="section-title">🪙 Cryptocurrency Market</div>')
    crypto_cols = st.columns([1, 1, 1, 1, 1.15], gap="small")
    for idx, item in enumerate(crypto_rows):
        with crypto_cols[idx]:
            st.html(crypto_card_html(item["coin"], item["price"], item["change"]))
    with crypto_cols[4]:
        st.html(sentiment_card_html(sentiment_label, sentiment_score))

    st.html("<div style='height:14px'></div>")

    col_market, col_weather, col_aqi = st.columns([1.3, 1.0, 1.15], gap="small")

    with col_market:
        st.html('<div class="section-title">📈 Market Performance (24H)</div>')
        fig = crypto_comparison_chart(df, height=280)
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("Collecting market history for the chart...")

    with col_weather:
        st.html('<div class="section-title">🌤 Weather Overview</div>')
        st.html(weather_card_html(temperature, humidity, wind, feels_like, w_icon, sunrise, sunset))

    with col_aqi:
        st.html('<div class="section-title">≋ Air Quality Overview</div>')
        st.html(aqi_card_html(us_aqi, pm25, pm10, o3, no2))

    st.html("<div style='height:16px'></div>")

    left_b, mid_b, right_b = st.columns([1.5, .75, .85], gap="small")

    with left_b:
        st.html('<div class="section-title">▥ Environmental Trends (24H)</div>')
        weather_hist = df[df["source"].str.lower() == "weather"]
        tabs = st.tabs(["Temperature", "Humidity", "Wind Speed"])
        tab_specs = [("Temperature", "#ff8a19", "°C"), ("Humidity", "#16d8ff", "%"), ("Wind Speed", "#b45cff", "km/h")]
        for tab, (metric, color, unit) in zip(tabs, tab_specs):
            with tab:
                temp = weather_hist[weather_hist["metric"] == metric].sort_values("timestamp")
                if temp.empty:
                    st.info("Waiting for history...")
                    continue
                st.plotly_chart(line_chart(temp, color, unit), use_container_width=True, config={"displayModeBar": False})

    with mid_b:
        st.html('<div class="section-title">⚡ System Status</div>')
        rows = [
            ("Data Collector", "Running" if online_count > 0 else "Check", online_count > 0),
            ("Database", "Connected" if DB_ERROR is None else "Error", DB_ERROR is None),
            ("APIs", "Operational" if online_count == 3 else f"{online_count}/3 Online", online_count == 3),
            ("Scheduler", "Active" if AUTO_REFRESH_AVAILABLE else "Manual", AUTO_REFRESH_AVAILABLE),
        ]
        rows_html = "".join(
            f'<div class="system-row"><span>{"🟢" if ok else "🟡"} {label}</span>'
            f'<span class="{"system-ok" if ok else "system-warn"}">{value}</span></div>'
            for label, value, ok in rows
        )
        st.html(f'<div class="section-card">{rows_html}</div>')

    with right_b:
        st.html('<div class="section-title">🔔 Recent Alerts</div>')
        alerts = []
        if us_aqi is not None:
            alerts.append(("alert-green", "Air Quality " + aqi_text, f"AQI: {us_aqi:.0f}"))
        alerts.append(("alert-blue", "Market Update", "Crypto assets refreshed"))
        if temperature is not None:
            alerts.append(("alert-yellow", "Weather Update", f"Temperature: {temperature:.1f}°C"))
        alerts_html = "".join(
            f'<div class="alert-row"><div class="alert-dot {dot_class}"></div>'
            f'<div><div class="alert-title">{title}</div><div class="alert-time">{detail}</div></div></div>'
            for dot_class, title, detail in alerts
        )
        st.html(f'<div class="section-card">{alerts_html}</div>')

    st.html("<div style='height:16px'></div>")
    st.html("""
    <div class="section-card">
        <div style="font-size:14px; font-weight:800; margin-bottom:13px;">🔗 Live Data Pipeline</div>
        <div style="display:grid; grid-template-columns:repeat(5,1fr); gap:8px; text-align:center;">
            <div class="metric-box">🌐<br><b>API Sources</b></div>
            <div class="metric-box">⚙️<br><b>Collector</b></div>
            <div class="metric-box">🗄️<br><b>SQLite</b></div>
            <div class="metric-box">📊<br><b>Analytics</b></div>
            <div class="metric-box">🎨<br><b>Streamlit UI</b></div>
        </div>
        <div style="text-align:center; margin-top:11px; color:#71809a; font-size:10px;">
            API Integration • Automation • Historical Storage • Analytics • Visualization
        </div>
    </div>
    """)


# ============================================================
# PAGE: CRYPTO MARKET
# ============================================================

elif active == "Crypto Market":

    # Ticker strip
    ticker_html = '<div class="ticker-strip">'
    for item in crypto_rows:
        meta = COIN_META.get(item["coin"], {})
        change = item["change"]
        arrow = "▲" if (change or 0) >= 0 else "▼"
        c_class = "positive" if (change or 0) >= 0 else "negative"
        price_text = f"${item['price']:,.2f}" if item["price"] is not None else "--"
        change_text = f"{arrow} {abs(change):.2f}%" if change is not None else "--"
        ticker_html += f"""
        <div class="ticker-pill">
            <span style="color:{meta.get('color')}; font-size:16px;">{meta.get('icon')}</span>
            <span style="font-weight:700; font-size:12.5px;">{meta.get('symbol')}</span>
            <span style="font-size:12.5px;">{price_text}</span>
            <span class="{c_class}" style="font-size:11.5px; font-weight:700;">{change_text}</span>
        </div>
        """
    ticker_html += "</div>"
    st.html(ticker_html)

    # Spotlight: biggest mover of the session
    ranked = sorted([r for r in crypto_rows if r["change"] is not None], key=lambda r: abs(r["change"]), reverse=True)
    spotlight = ranked[0] if ranked else crypto_rows[0]
    sp_meta = COIN_META.get(spotlight["coin"], {})
    sp_series = price_series(df, spotlight["coin"])
    sp_change = spotlight["change"]
    sp_up = (sp_change or 0) >= 0

    col_spot, col_sent = st.columns([2, 1], gap="small")
    with col_spot:
        st.html(f"""
        <div class="spotlight-card fade-in">
            <span class="spotlight-label">🔥 Top Mover This Session</span>
            <div style="display:flex; align-items:center; justify-content:space-between; margin-top:16px;">
                <div>
                    <div style="display:flex; align-items:center; gap:10px;">
                        <span style="font-size:30px; color:{sp_meta.get('color')};">{sp_meta.get('icon')}</span>
                        <div>
                            <div style="font-size:18px; font-weight:800;">{sp_meta.get('name')}</div>
                            <div style="color:#9aa4b8; font-size:12px;">{sp_meta.get('symbol')}</div>
                        </div>
                    </div>
                    <div style="font-size:38px; font-weight:900; margin-top:14px; letter-spacing:-1px;">
                        {f"${spotlight['price']:,.2f}" if spotlight['price'] is not None else "--"}
                    </div>
                    <div class="{'positive' if sp_up else 'negative'}" style="font-size:14px; font-weight:800; margin-top:4px;">
                        {'▲' if sp_up else '▼'} {abs(sp_change):.2f}% (24h)
                    </div>
                </div>
                <div>{svg_sparkline(sp_series, width=140, height=54, color=('#28e58c' if sp_up else '#ff5b67'))}</div>
            </div>
        </div>
        """)
    with col_sent:
        st.html(sentiment_card_html(sentiment_label, sentiment_score))

    st.html("<div style='height:16px'></div>")
    st.html('<div class="section-title">🏆 Leaderboard</div>')

    max_cap = max([r["market_cap"] or 0 for r in crypto_rows] + [1])
    leaderboard = sorted(crypto_rows, key=lambda r: (r["market_cap"] or 0), reverse=True)
    rows_html = ""
    for i, item in enumerate(leaderboard, start=1):
        meta = COIN_META.get(item["coin"], {})
        series = price_series(df, item["coin"])
        change = item["change"]
        c_class = "positive" if (change or 0) >= 0 else "negative"
        change_text = f"{'▲' if (change or 0) >= 0 else '▼'} {abs(change):.2f}%" if change is not None else "--"
        cap_pct = ((item["market_cap"] or 0) / max_cap) * 100
        rows_html += f"""
        <div class="rank-row">
            <div class="rank-num">{i}</div>
            <span style="font-size:20px; color:{meta.get('color')};">{meta.get('icon')}</span>
            <div style="flex:1;">
                <div style="font-weight:700; font-size:13.5px;">{meta.get('name')} <span style="color:#7f8ca3; font-weight:500; font-size:11px;">{meta.get('symbol')}</span></div>
                <div class="rank-bar-track"><div class="rank-bar-fill" style="width:{cap_pct:.1f}%;"></div></div>
                <div style="font-size:10px; color:#8795ac; margin-top:3px;">Market Cap: {fmt_large(item['market_cap'])}</div>
            </div>
            <div>{svg_sparkline(series, width=90, height=30, color=meta.get('color', '#888'))}</div>
            <div style="text-align:right; min-width:100px;">
                <div style="font-weight:800; font-size:14px;">{f"${item['price']:,.2f}" if item['price'] is not None else "--"}</div>
                <div class="{c_class}" style="font-size:11.5px; font-weight:700;">{change_text}</div>
            </div>
        </div>
        """
    st.html(f'<div class="section-card fade-in">{rows_html}</div>')

    st.html("<div style='height:16px'></div>")
    st.html('<div class="section-title">📋 Market Details</div>')

    table_rows = []
    for item in crypto_rows:
        meta = COIN_META.get(item["coin"], {})
        table_rows.append({
            "Coin": f"{meta.get('name', item['coin'])} ({meta.get('symbol', '')})",
            "Price": f"${item['price']:,.2f}" if item["price"] is not None else "--",
            "24h Change": f"{item['change']:+.2f}%" if item["change"] is not None else "--",
            "Market Cap": fmt_large(item["market_cap"]),
            "24h Volume": fmt_large(item["volume"]),
        })
    st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)


# ============================================================
# PAGE: MARKET TRENDS
# ============================================================

elif active == "Market Trends":

    # KPI strip derived from the current session's data
    valid_changes = [r for r in crypto_rows if r["change"] is not None]
    best = max(valid_changes, key=lambda r: r["change"]) if valid_changes else None
    worst = min(valid_changes, key=lambda r: r["change"]) if valid_changes else None

    def session_range_pct(coin):
        series = price_series(df, coin, limit=200)
        if len(series) < 2 or not series[0]:
            return 0
        return (max(series) - min(series)) / series[0] * 100

    most_volatile = max(crypto_rows, key=lambda r: session_range_pct(r["coin"])) if crypto_rows else None
    avg_change = sum(r["change"] for r in valid_changes) / len(valid_changes) if valid_changes else None
    span_minutes = 0
    if not df.empty:
        span_minutes = (df["timestamp"].max() - df["timestamp"].min()).total_seconds() / 60

    kpi_cols = st.columns(4, gap="small")
    kpis = [
        ("🏆 Best Performer", f"{COIN_META.get(best['coin'], {}).get('symbol', '--')}" if best else "--",
         f"{best['change']:+.2f}%" if best else "No data"),
        ("📉 Weakest Performer", f"{COIN_META.get(worst['coin'], {}).get('symbol', '--')}" if worst else "--",
         f"{worst['change']:+.2f}%" if worst else "No data"),
        ("⚡ Most Volatile", f"{COIN_META.get(most_volatile['coin'], {}).get('symbol', '--')}" if most_volatile else "--",
         f"{session_range_pct(most_volatile['coin']):.2f}% range" if most_volatile else "No data"),
        ("📊 Avg Market Move", f"{avg_change:+.2f}%" if avg_change is not None else "--", "Across tracked coins"),
    ]
    for col, (label, value, sub) in zip(kpi_cols, kpis):
        with col:
            st.html(f"""
            <div class="kpi-card fade-in">
                <div class="kpi-label">{label}</div>
                <div class="kpi-value">{value}</div>
                <div class="kpi-sub">{sub}</div>
            </div>
            """)

    st.html("<div style='height:16px'></div>")
    st.html(f'<div class="section-title">📈 Crypto — 24H Comparison <span style="color:#8795ac; font-weight:500; font-size:11px; margin-left:8px;">Session span: {span_minutes:.0f} min</span></div>')
    fig = crypto_comparison_chart(df, height=320)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Collecting market history for the chart...")

    st.html("<div style='height:10px'></div>")

    col_a, col_b = st.columns(2, gap="small")
    with col_a:
        st.html('<div class="section-title">🌤 Weather Trends</div>')
        weather_hist = df[df["source"].str.lower() == "weather"]
        tabs = st.tabs(["Temperature", "Humidity", "Wind Speed"])
        tab_specs = [("Temperature", "#ff8a19", "°C"), ("Humidity", "#16d8ff", "%"), ("Wind Speed", "#b45cff", "km/h")]
        for tab, (metric, color, unit) in zip(tabs, tab_specs):
            with tab:
                temp = weather_hist[weather_hist["metric"] == metric].sort_values("timestamp")
                if temp.empty:
                    st.info("Waiting for history...")
                    continue
                st.plotly_chart(line_chart(temp, color, unit, height=230), use_container_width=True, config={"displayModeBar": False})

    with col_b:
        st.html('<div class="section-title">≋ Air Quality Trends</div>')
        aqi_hist = df[df["source"].str.lower() == "aqi"]
        tabs2 = st.tabs(["US AQI", "PM2.5", "PM10"])
        tab_specs2 = [("US AQI", "#c968ff", "idx"), ("PM2.5", "#16d8ff", "µg/m³"), ("PM10", "#28e58c", "µg/m³")]
        for tab, (metric, color, unit) in zip(tabs2, tab_specs2):
            with tab:
                temp = aqi_hist[aqi_hist["metric"] == metric].sort_values("timestamp")
                if temp.empty:
                    st.info("Waiting for history...")
                    continue
                st.plotly_chart(line_chart(temp, color, unit, height=230), use_container_width=True, config={"displayModeBar": False})


# ============================================================
# PAGE: WEATHER
# ============================================================

elif active == "Weather":

    condition = weather_condition_text(w_code)

    col_hero, col_rows = st.columns([1.3, 1], gap="medium")
    with col_hero:
        st.html(f"""
        <div class="weather-hero fade-in">
            <div style="position:relative; display:flex; justify-content:space-between; align-items:flex-start;">
                <div>
                    <div style="color:rgba(255,255,255,.85); font-size:13px;">📍 {settings.aqi_city}</div>
                    <div style="font-size:64px; font-weight:900; color:#fff; margin-top:6px; letter-spacing:-2px;">
                        {f"{temperature:.1f}°" if temperature is not None else "--"}
                    </div>
                    <div style="color:#fff; font-size:16px; font-weight:700; margin-top:2px;">{condition}</div>
                    <div style="color:rgba(255,255,255,.75); font-size:12px; margin-top:6px;">
                        Feels like {f"{feels_like:.1f}°" if feels_like is not None else "--"}
                    </div>
                </div>
                <div style="font-size:80px; margin-top:-6px;">{w_icon}</div>
            </div>
        </div>
        """)
    with col_rows:
        st.html('<div class="section-title">📋 Details</div>')
        rows = [
            ("💧", "Humidity", f"{humidity:.0f}%" if humidity is not None else "--"),
            ("💨", "Wind Speed", f"{wind:.1f} km/h" if wind is not None else "--"),
            ("🌡️", "Feels Like", f"{feels_like:.1f}°C" if feels_like is not None else "--"),
            ("🌅", "Sunrise", fmt_clock(sunrise)),
            ("🌇", "Sunset", fmt_clock(sunset)),
        ]
        rows_html = "".join(
            f'<div class="weather-row"><span class="weather-row-icon">{icon}</span>'
            f'<span class="weather-row-label">{label}</span><span class="weather-row-value">{value}</span></div>'
            for icon, label, value in rows
        )
        st.html(f'<div class="section-card fade-in" style="padding:18px;">{rows_html}</div>')

    st.html("<div style='height:16px'></div>")
    st.html('<div class="section-title">📉 24H History</div>')
    weather_hist = df[df["source"].str.lower() == "weather"]
    tabs = st.tabs(["Temperature", "Humidity", "Wind Speed"])
    tab_specs = [("Temperature", "#ff8a19", "°C"), ("Humidity", "#16d8ff", "%"), ("Wind Speed", "#b45cff", "km/h")]
    for tab, (metric, color, unit) in zip(tabs, tab_specs):
        with tab:
            temp = weather_hist[weather_hist["metric"] == metric].sort_values("timestamp")
            if temp.empty:
                st.info("Waiting for history...")
                continue
            st.plotly_chart(line_chart(temp, color, unit, height=300), use_container_width=True, config={"displayModeBar": False})


# ============================================================
# PAGE: AIR QUALITY
# ============================================================

elif active == "Air Quality":

    col_gauge, col_bars = st.columns([1, 1.3], gap="medium")
    with col_gauge:
        st.html('<div class="section-title">🌍 Overall Index</div>')
        st.html(f"""
        <div class="aqi-hero fade-in">
            {radial_gauge_html(us_aqi, 300, aqi_color, aqi_text, "US AQI", size=170)}
            <div class="aqi-leaf-note">🍃 Air quality is currently {aqi_text.lower()} for {settings.aqi_city}.</div>
        </div>
        """)
    with col_bars:
        st.html('<div class="section-title">🧪 Pollutant Breakdown</div>')
        bars_html = (
            pollutant_bar_html("PM2.5", pm25, 75, "µg/m³", "#16d8ff")
            + pollutant_bar_html("PM10", pm10, 150, "µg/m³", "#28e58c")
            + pollutant_bar_html("Ozone (O3)", o3, 100, "ppb", "#f6c945")
            + pollutant_bar_html("Nitrogen Dioxide (NO2)", no2, 100, "ppb", "#ff8a19")
        )
        st.html(f'<div class="section-card fade-in">{bars_html}</div>')

    st.html("<div style='height:16px'></div>")
    st.html('<div class="section-title">📉 24H History</div>')
    aqi_hist = df[df["source"].str.lower() == "aqi"]
    tabs = st.tabs(["US AQI", "PM2.5", "PM10", "O3", "NO2"])
    tab_specs = [
        ("US AQI", "#c968ff", "idx"), ("PM2.5", "#16d8ff", "µg/m³"), ("PM10", "#28e58c", "µg/m³"),
        ("O3", "#f6c945", "ppb"), ("NO2", "#ff8a19", "ppb"),
    ]
    for tab, (metric, color, unit) in zip(tabs, tab_specs):
        with tab:
            temp = aqi_hist[aqi_hist["metric"] == metric].sort_values("timestamp")
            if temp.empty:
                st.info("Waiting for history...")
                continue
            st.plotly_chart(line_chart(temp, color, unit, height=300), use_container_width=True, config={"displayModeBar": False})


# ============================================================
# PAGE: ALERTS
# ============================================================

elif active == "Alerts":

    alerts = []
    if us_aqi is not None:
        sev = "alert-red" if us_aqi > 150 else "alert-yellow" if us_aqi > 100 else "alert-green"
        alerts.append((sev, f"Air Quality: {aqi_text}", f"US AQI reading is {us_aqi:.0f}", "AQI API"))
    for item in crypto_rows:
        if item["change"] is None:
            continue
        meta = COIN_META.get(item["coin"], {})
        if abs(item["change"]) >= 3:
            sev = "alert-red" if item["change"] < 0 else "alert-green"
            alerts.append((sev, f"{meta.get('symbol')} moved {item['change']:+.2f}%",
                           "Significant 24h price movement", "Crypto API"))
    if temperature is not None and (temperature >= 38 or temperature <= 5):
        alerts.append(("alert-yellow", "Temperature extreme", f"{temperature:.1f}°C recorded", "Weather API"))
    alerts.append(("alert-blue", "Market Update", "Crypto assets refreshed", "Crypto API"))
    if temperature is not None:
        alerts.append(("alert-yellow", "Weather Update", f"Temperature: {temperature:.1f}°C", "Weather API"))
    if not alerts:
        alerts.append(("alert-blue", "No alerts yet", "Data is still being collected", "System"))

    alerts_html = "".join(
        f'<div class="alert-row"><div class="alert-dot {dot_class}"></div>'
        f'<div style="flex:1;"><div class="alert-title">{title}</div><div class="alert-time">{detail}</div></div>'
        f'<div class="alert-time">{source}</div></div>'
        for dot_class, title, detail, source in alerts
    )
    st.html(f'<div class="section-card fade-in">{alerts_html}</div>')


# ============================================================
# PAGE: SYSTEM STATUS
# ============================================================

elif active == "System Status":

    col_a, col_b = st.columns([1, 1], gap="small")
    with col_a:
        st.html('<div class="section-title">⚡ Pipeline Health</div>')
        rows = [
            ("Data Collector", "Running" if online_count > 0 else "Check", online_count > 0),
            ("Database", "Connected" if DB_ERROR is None else "Error", DB_ERROR is None),
            ("Crypto API", "Online" if st.session_state.api_status.get("crypto", {}).get("ok") else "Offline",
             st.session_state.api_status.get("crypto", {}).get("ok", False)),
            ("Weather API", "Online" if st.session_state.api_status.get("weather", {}).get("ok") else "Offline",
             st.session_state.api_status.get("weather", {}).get("ok", False)),
            ("AQI API", "Online" if st.session_state.api_status.get("aqi", {}).get("ok") else "Offline",
             st.session_state.api_status.get("aqi", {}).get("ok", False)),
            ("Scheduler", "Active" if AUTO_REFRESH_AVAILABLE else "Manual", AUTO_REFRESH_AVAILABLE),
        ]
        rows_html = "".join(
            f'<div class="system-row"><span>{"🟢" if ok else "🟡"} {label}</span>'
            f'<span class="{"system-ok" if ok else "system-warn"}">{value}</span></div>'
            for label, value, ok in rows
        )
        st.html(f'<div class="section-card">{rows_html}</div>')

        for source in SOURCE_NAMES:
            err = st.session_state.api_status.get(source, {}).get("error")
            if err:
                st.warning(f"{SOURCE_LABELS[source]}: {err}")

    with col_b:
        st.html('<div class="section-title">🔗 Live Data Pipeline</div>')
        st.html("""
        <div class="section-card">
            <div style="display:grid; grid-template-columns:repeat(5,1fr); gap:8px; text-align:center;">
                <div class="metric-box">🌐<br><b>API Sources</b></div>
                <div class="metric-box">⚙️<br><b>Collector</b></div>
                <div class="metric-box">🗄️<br><b>SQLite</b></div>
                <div class="metric-box">📊<br><b>Analytics</b></div>
                <div class="metric-box">🎨<br><b>Streamlit UI</b></div>
            </div>
            <div style="text-align:center; margin-top:11px; color:#71809a; font-size:10px;">
                API Integration • Automation • Historical Storage • Analytics • Visualization
            </div>
        </div>
        """)

    st.html("<div style='height:16px'></div>")
    st.html('<div class="section-title">🗄️ Recent Raw Records</div>')
    if not df.empty:
        preview = df.sort_values("timestamp", ascending=False).head(25)[
            ["timestamp", "source", "entity", "metric", "value", "unit"]
        ]
        st.dataframe(preview, use_container_width=True, hide_index=True)
    else:
        st.info("No records collected yet.")


# ============================================================
# PAGE: ABOUT
# ============================================================

elif active == "About":

    st.html(f"""
    <div class="section-card about-card">
        <h4>📡 What is LivePulse?</h4>
        <p>LivePulse is an automated, real-time analytics dashboard that pulls fresh data
        from three independent public APIs on a schedule, stores every reading in a local
        SQLite database, and visualizes both the current snapshot and the historical trend.</p>

        <h4>🔌 Data Sources</h4>
        <p>
            <b>Crypto</b> — CoinGecko (price, 24h change, market cap, volume for
            {", ".join(m["symbol"] for m in COIN_META.values())})<br>
            <b>Weather</b> — Open-Meteo (temperature, humidity, wind, sunrise/sunset) for {settings.aqi_city}<br>
            <b>Air Quality</b> — Open-Meteo Air Quality (US AQI, PM2.5, PM10, O3, NO2) for {settings.aqi_city}
        </p>

        <h4>⚙️ How it stays live</h4>
        <p>Every {settings.refresh_seconds} seconds the app re-collects data from all three
        sources and appends it to SQLite. An optional standalone <code>scheduler.py</code>
        process can keep collecting in the background even when this dashboard is closed.</p>

        <h4>🧰 Built with</h4>
        <div>
            <span class="tech-pill">Python</span>
            <span class="tech-pill">Streamlit</span>
            <span class="tech-pill">SQLite</span>
            <span class="tech-pill">Plotly</span>
            <span class="tech-pill">Pandas</span>
            <span class="tech-pill">CoinGecko API</span>
            <span class="tech-pill">Open-Meteo API</span>
        </div>
    </div>
    """)


# ============================================================
# FOOTER (shown on every page)
# ============================================================

st.html(f"""
<div class="footer">
    📡 <b style="color:#aebbd0;">LivePulse</b> • Automated Real-Time Multi-Source Analytics Platform
    • Crypto + Weather + Air Quality<br>
    Data refresh interval: {settings.refresh_seconds} seconds
</div>
""")
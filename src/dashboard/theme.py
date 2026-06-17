"""Apple 风格浅色主题 — 摄影优先、极简界面、单一蓝色强调。"""

import streamlit as st


def inject_theme() -> None:
    """Inject the global Apple-design light theme CSS."""
    st.html("""<style>
/* ── Global Reset & Typography ──────────────────────────────────── */
* {
    font-family: "SF Pro Text", "SF Pro Display", -apple-system, BlinkMacSystemFont,
                 "Segoe UI", Roboto, Helvetica, "Inter", sans-serif !important;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
}

html, body {
    background: #f5f5f7;
    color: #1d1d1f;
}

/* ── Main App — Parchment Canvas ────────────────────────────────── */
.stApp {
    background: #f5f5f7;
}

[data-testid="stMainBlockContainer"] {
    padding: 32px 48px !important;
    max-width: 1400px !important;
}

/* ── Sidebar — Parchment, Clean ─────────────────────────────────── */
[data-testid="stSidebar"] {
    background: #f5f5f7 !important;
    border-right: 1px solid #e0e0e0 !important;
    min-width: 220px !important;
    max-width: 220px !important;
}

[data-testid="stSidebar"] .stMarkdown h1 {
    font-size: 18px !important;
    font-weight: 600 !important;
    letter-spacing: -0.02em !important;
    color: #1d1d1f !important;
}

[data-testid="stSidebar"] .stMarkdown p {
    color: #7a7a7a !important;
    font-size: 12px !important;
}

/* Sidebar nav items */
[data-testid="stSidebarNav"] {
    padding-top: 8px !important;
}

[data-testid="stSidebarNavLink"] {
    border-radius: 11px !important;
    margin: 1px 10px !important;
    padding: 8px 14px !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    color: #7a7a7a !important;
    transition: all 0.2s ease !important;
    letter-spacing: -0.01em !important;
}

[data-testid="stSidebarNavLink"]:hover {
    background: rgba(0, 0, 0, 0.04) !important;
    color: #1d1d1f !important;
}

[data-testid="stSidebarNavLink"][aria-current="page"],
[data-testid="stSidebarNavLink"].active {
    color: #0066cc !important;
    background: rgba(0, 102, 204, 0.06) !important;
    font-weight: 600 !important;
}

/* ── Headers & Typography ───────────────────────────────────────── */
h1, h2, h3, h4, h5, h6 {
    color: #1d1d1f !important;
    font-family: "SF Pro Display", -apple-system, BlinkMacSystemFont,
                 "Segoe UI", Roboto, "Inter", sans-serif !important;
    letter-spacing: -0.02em !important;
}

h1 { font-size: 28px !important; font-weight: 600 !important; margin-bottom: 4px !important; letter-spacing: -0.022em !important; }
h2 { font-size: 18px !important; font-weight: 600 !important; margin-top: 32px !important; margin-bottom: 16px !important; }
h3 { font-size: 15px !important; font-weight: 600 !important; color: #333333 !important; letter-spacing: -0.01em !important; }

.stCaption {
    color: #7a7a7a !important;
    font-size: 14px !important;
    letter-spacing: -0.016em !important;
}

p, span, div {
    color: #1d1d1f;
}

/* ── Metric Cards — Clean White Tile ────────────────────────────── */
.metric-card {
    padding: 24px;
    border-radius: 18px;
    background: #ffffff;
    border: 1px solid #e0e0e0;
    margin-bottom: 12px;
    transition: border-color 0.2s ease;
}

.metric-card:hover {
    border-color: rgba(0, 102, 204, 0.25);
}

.metric-label {
    margin: 0;
    font-size: 12px;
    color: #7a7a7a;
    font-weight: 500;
    letter-spacing: 0.02em;
    text-transform: uppercase;
}

.metric-value {
    margin: 8px 0 0 0;
    font-size: 32px;
    color: #1d1d1f;
    font-weight: 600;
    font-family: "SF Pro Display", -apple-system, BlinkMacSystemFont,
                 "Segoe UI", Roboto, "Inter", sans-serif;
    letter-spacing: -0.02em;
    word-break: break-word;
    line-height: 1.15;
}

/* ── Budget Bars — Clean Progress ───────────────────────────────── */
.budget-bar-wrap {
    margin: 10px 0 16px 0;
}
.budget-bar-label {
    display: flex;
    justify-content: space-between;
    font-size: 13px;
    color: #7a7a7a;
    margin-bottom: 6px;
}
.budget-bar-label .name {
    font-weight: 600;
    color: #1d1d1f;
}
.budget-bar {
    height: 6px;
    background: #f0f0f0;
    border-radius: 100px;
    overflow: hidden;
}
.budget-bar-fill {
    height: 100%;
    border-radius: 100px;
    transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1);
}
.budget-bar-normal .budget-bar-fill {
    background: #0066cc;
}
.budget-bar-warning .budget-bar-fill {
    background: #f59e0b;
}
.budget-bar-critical .budget-bar-fill {
    background: #ff3b30;
    animation: breathe-red 2s ease-in-out infinite;
}

@keyframes breathe-red {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.6; }
}

/* ── Tabs — Underline Style ─────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    gap: 2px !important;
    background: transparent !important;
    border-bottom: 1px solid #e0e0e0 !important;
    padding-bottom: 0 !important;
}

.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    border-radius: 0 !important;
    padding: 10px 22px !important;
    font-size: 14px !important;
    font-weight: 400 !important;
    color: #7a7a7a !important;
    border: none !important;
    transition: all 0.2s ease !important;
    letter-spacing: -0.01em !important;
}

.stTabs [data-baseweb="tab"]:hover {
    color: #1d1d1f !important;
}

.stTabs [aria-selected="true"] {
    color: #0066cc !important;
    background: transparent !important;
    border-bottom: 2px solid #0066cc !important;
    font-weight: 600 !important;
}

/* ── DataFrames / Tables — Clean & Minimal ──────────────────────── */
[data-testid="stDataFrame"] {
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    overflow: hidden !important;
    background: #ffffff !important;
}

[data-testid="stDataFrame"] th {
    background: #f5f5f7 !important;
    color: #7a7a7a !important;
    font-size: 12px !important;
    font-weight: 600 !important;
    letter-spacing: 0.02em !important;
    text-transform: uppercase !important;
    border-bottom: 1px solid #e0e0e0 !important;
    padding: 14px 18px !important;
}

[data-testid="stDataFrame"] td {
    background: #ffffff !important;
    color: #1d1d1f !important;
    font-size: 14px !important;
    border-bottom: 1px solid #f0f0f0 !important;
    padding: 14px 18px !important;
    transition: background 0.15s ease !important;
}

[data-testid="stDataFrame"] tr:hover td {
    background: #f5f5f7 !important;
}

/* ── Buttons — Apple Pill Style ─────────────────────────────────── */
.stButton > button {
    background: #ffffff !important;
    border: 1px solid #0066cc !important;
    border-radius: 9999px !important;
    color: #0066cc !important;
    font-size: 14px !important;
    font-weight: 400 !important;
    padding: 8px 22px !important;
    transition: all 0.2s ease !important;
    letter-spacing: -0.01em !important;
}

.stButton > button:hover {
    background: #0066cc !important;
    color: #ffffff !important;
}

.stButton > button:active {
    background: #0066cc !important;
    color: #ffffff !important;
    transform: scale(0.97);
}

/* Primary button — filled Action Blue pill */
.stButton > button[kind="primary"] {
    background: #0066cc !important;
    border-color: #0066cc !important;
    color: #ffffff !important;
}

.stButton > button[kind="primary"]:hover {
    background: #0071e3 !important;
    border-color: #0071e3 !important;
}

.stButton > button[kind="primary"]:active {
    transform: scale(0.97);
}

/* ── Input Fields ───────────────────────────────────────────────── */
.stSelectbox [data-baseweb="select"] > div,
.stTextInput input,
.stTextArea textarea,
.stNumberInput input {
    background: #ffffff !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    color: #1d1d1f !important;
    font-size: 14px !important;
    transition: border-color 0.2s ease !important;
}

.stSelectbox [data-baseweb="select"] > div:focus-within,
.stTextInput input:focus,
.stTextArea textarea:focus,
.stNumberInput input:focus {
    border-color: #0066cc !important;
    box-shadow: 0 0 0 3px rgba(0, 102, 204, 0.1) !important;
}

/* Select dropdown */
[data-baseweb="popover"] {
    background: #ffffff !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08) !important;
}

[data-baseweb="menu"] [role="option"] {
    color: #1d1d1f !important;
    font-size: 14px !important;
}

[data-baseweb="menu"] [role="option"]:hover {
    background: #f5f5f7 !important;
}

/* ── Expander — Clean Tile ──────────────────────────────────────── */
[data-testid="stExpander"] {
    background: #ffffff !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 18px !important;
    margin-bottom: 12px !important;
}

[data-testid="stExpander"] details summary {
    color: #1d1d1f !important;
    font-size: 14px !important;
    font-weight: 500 !important;
    padding: 12px 20px !important;
}

/* ── Progress Bar ───────────────────────────────────────────────── */
.stProgress > div > div {
    background: #f0f0f0 !important;
    border-radius: 100px !important;
    height: 6px !important;
}

.stProgress > div > div > div {
    background: #0066cc !important;
    border-radius: 100px !important;
}

/* ── Dividers — Subtle Hairline ─────────────────────────────────── */
hr, .stDivider {
    border-color: #e0e0e0 !important;
    margin: 32px 0 !important;
}

/* ── Plotly Chart Containers — White Tile ───────────────────────── */
[data-testid="stPlotlyChart"] {
    background: #ffffff !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 18px !important;
    padding: 16px !important;
    margin-bottom: 20px !important;
}

.js-plotly-plot .plotly .main-svg {
    background: transparent !important;
}

.modebar-container, .modebar {
    display: none !important;
}

/* ── Alerts / Notifications — Per Type ──────────────────────────── */
.stAlert {
    border-radius: 11px !important;
    border: 1px solid #e0e0e0 !important;
    font-size: 14px !important;
    letter-spacing: -0.01em !important;
    background: #ffffff !important;
}

div[data-testid="stAlert"][kind="info"] {
    background: rgba(0, 102, 204, 0.04) !important;
    border-color: rgba(0, 102, 204, 0.12) !important;
}

div[data-testid="stAlert"][kind="success"] {
    background: rgba(52, 199, 89, 0.04) !important;
    border-color: rgba(52, 199, 89, 0.12) !important;
}

div[data-testid="stAlert"][kind="warning"] {
    background: rgba(255, 149, 0, 0.04) !important;
    border-color: rgba(255, 149, 0, 0.12) !important;
}

div[data-testid="stAlert"][kind="error"] {
    background: rgba(255, 59, 48, 0.04) !important;
    border-color: rgba(255, 59, 48, 0.12) !important;
}

/* ── Checkbox / Toggle ──────────────────────────────────────────── */
[data-testid="stCheckbox"] label {
    color: #1d1d1f !important;
    font-size: 14px !important;
}

.stToggle [role="switch"] {
    background: #e0e0e0 !important;
}

.stToggle [aria-checked="true"] [role="switch"] {
    background: #0066cc !important;
}

/* ── Slider ─────────────────────────────────────────────────────── */
[data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"] {
    background: #0066cc !important;
    border-color: #0066cc !important;
}

[data-testid="stSlider"] [data-baseweb="slider"] > div > div {
    background: #e0e0e0 !important;
}

/* ── Scrollbar — Thin & Discreet ────────────────────────────────── */
::-webkit-scrollbar {
    width: 5px;
    height: 5px;
}

::-webkit-scrollbar-track {
    background: transparent;
}

::-webkit-scrollbar-thumb {
    background: rgba(0, 0, 0, 0.12);
    border-radius: 100px;
}

::-webkit-scrollbar-thumb:hover {
    background: rgba(0, 0, 0, 0.22);
}

/* ── Radio Buttons ──────────────────────────────────────────────── */
.stRadio [data-baseweb="radio"] label {
    color: #1d1d1f !important;
    font-size: 14px !important;
}

/* ── Forms ──────────────────────────────────────────────────────── */
[data-testid="stForm"] {
    background: #ffffff !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 18px !important;
    padding: 28px !important;
}

/* ── Date Input ─────────────────────────────────────────────────── */
.stDateInput [data-baseweb="input"] input {
    background: #ffffff !important;
    border: 1px solid #e0e0e0 !important;
    border-radius: 11px !important;
    color: #1d1d1f !important;
}

/* ── Tooltips ───────────────────────────────────────────────────── */
[data-baseweb="tooltip"] {
    background: #1d1d1f !important;
    border-radius: 8px !important;
    padding: 8px 14px !important;
    font-size: 12px !important;
    color: #ffffff !important;
}

/* ── Empty State ────────────────────────────────────────────────── */
[data-testid="stEmptyState"] {
    color: #7a7a7a !important;
}

/* ── Spinner ────────────────────────────────────────────────────── */
[data-testid="stSpinner"] {
    border-color: rgba(0, 102, 204, 0.12) !important;
    border-top-color: #0066cc !important;
}

/* ── Native st.metric overrides ─────────────────────────────────── */
[data-testid="stMetricValue"] {
    font-size: 28px !important;
    font-weight: 600 !important;
    color: #1d1d1f !important;
    letter-spacing: -0.02em !important;
    font-family: "SF Pro Display", -apple-system, BlinkMacSystemFont,
                 "Segoe UI", Roboto, "Inter", sans-serif !important;
}

[data-testid="stMetricLabel"] {
    font-size: 12px !important;
    font-weight: 500 !important;
    color: #7a7a7a !important;
    letter-spacing: 0.02em !important;
    text-transform: uppercase !important;
}

[data-testid="stMetricDelta"] {
    font-size: 14px !important;
}

/* ── Toast Notifications ────────────────────────────────────────── */
[data-testid="stToast"] {
    background: #1d1d1f !important;
    color: #ffffff !important;
    border-radius: 11px !important;
    font-size: 14px !important;
}

/* ── Multiselect Tags ───────────────────────────────────────────── */
[data-baseweb="tag"] {
    background: #f5f5f7 !important;
    border-radius: 8px !important;
    color: #1d1d1f !important;
    font-size: 12px !important;
}

/* ── Code Blocks ────────────────────────────────────────────────── */
.stCodeBlock {
    border-radius: 11px !important;
    border: 1px solid #e0e0e0 !important;
}

.stCodeBlock code {
    font-size: 13px !important;
}
</style>""")

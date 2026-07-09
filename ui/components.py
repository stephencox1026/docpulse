"""Shared Streamlit UI pieces for the exec briefing experience."""

from __future__ import annotations

import html

import streamlit as st

from app.copy import severity_label


def title_words(text: str) -> str:
    """Capitalize the first letter of each whitespace-separated word."""
    if not text:
        return text
    return " ".join(
        (part[0].upper() + part[1:]) if part else part for part in text.split(" ")
    )

_LIGHT_VARS = """
  --dp-bg0: #dfe8ec;
  --dp-bg1: #eef3f5;
  --dp-bg2: #d4dee4;
  --dp-ink: #0c1b22;
  --dp-ink-soft: #243842;
  --dp-muted: #4a616c;
  --dp-line: #b4c4cd;
  --dp-line-soft: #c8d4db;
  --dp-accent: #0a5f66;
  --dp-accent-soft: #c5e4e7;
  --dp-accent-ink: #07484d;
  --dp-good-bg: #c8e6d4;
  --dp-good-ink: #14532d;
  --dp-caution-bg: #f0d9a8;
  --dp-caution-ink: #6b4400;
  --dp-bad-bg: #f0c4c0;
  --dp-bad-ink: #7a1818;
  --dp-info-bg: #c5e4e7;
  --dp-info-ink: #0a5f66;
  --dp-sidebar: #0c1b22;
  --dp-sidebar-ink: #e8f0f3;
  --dp-sidebar-muted: #9bb0ba;
  --dp-actions-bg: #e4eef0;
  --dp-actions-ink: #0c1b22;
  --dp-actions-title: #0a5f66;
  --dp-actions-border: #8fb8bd;
  --dp-shadow: 0 1px 2px rgba(12, 27, 34, 0.06),
    0 10px 28px rgba(12, 27, 34, 0.07);
  --dp-radius: 12px;
  --dp-radius-sm: 7px;
  --dp-font: "IBM Plex Sans", "Segoe UI", sans-serif;
  --dp-serif: "Source Serif 4", Georgia, serif;
  --dp-zebra-a: #ffffff;
  --dp-zebra-b: #e8eef2;
"""

_DARK_VARS = """
  --dp-bg0: #0a1014;
  --dp-bg1: #121a20;
  --dp-bg2: #1a242c;
  --dp-ink: #e8eef2;
  --dp-ink-soft: #c2ced6;
  --dp-muted: #8fa3ae;
  --dp-line: #2a3842;
  --dp-line-soft: #1f2b33;
  --dp-accent: #3db8b0;
  --dp-accent-soft: #16353a;
  --dp-accent-ink: #7ad4ce;
  --dp-good-bg: #143528;
  --dp-good-ink: #8fd4a8;
  --dp-caution-bg: #3a2e12;
  --dp-caution-ink: #e6c36a;
  --dp-bad-bg: #3a1818;
  --dp-bad-ink: #f0a0a0;
  --dp-info-bg: #16353a;
  --dp-info-ink: #7ad4ce;
  --dp-sidebar: #070c10;
  --dp-sidebar-ink: #e8eef2;
  --dp-sidebar-muted: #8fa3ae;
  --dp-actions-bg: #243a42;
  --dp-actions-ink: #f2f7f9;
  --dp-actions-title: #9ae0da;
  --dp-actions-border: #3d5c66;
  --dp-shadow: 0 1px 2px rgba(0, 0, 0, 0.35),
    0 12px 32px rgba(0, 0, 0, 0.28);
  --dp-radius: 10px;
  --dp-radius-sm: 6px;
  --dp-font: "IBM Plex Sans", "Segoe UI", sans-serif;
  --dp-serif: "Source Serif 4", Georgia, serif;
  --dp-zebra-a: #121a20;
  --dp-zebra-b: #1a242c;
"""

_BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

html, body, [class*="css"], .stApp, .stMarkdown, p, label, div {
  font-family: var(--dp-font) !important;
}

.stApp {
  background:
    radial-gradient(
      1200px 500px at 10% -10%,
      color-mix(in srgb, var(--dp-accent) 12%, transparent),
      transparent 55%
    ),
    radial-gradient(
      900px 420px at 100% 0%,
      color-mix(in srgb, var(--dp-accent) 8%, transparent),
      transparent 50%
    ),
    linear-gradient(180deg, var(--dp-bg0) 0%, var(--dp-bg0) 100%) !important;
  color: var(--dp-ink) !important;
}

/* ---- Main panel text (exclude chips / KPI / action strip) ---- */
.stApp .main,
.stApp .block-container {
  color: var(--dp-ink) !important;
}
.stApp .block-container p,
.stApp .block-container li,
.stApp .block-container label,
.stApp .block-container .stMarkdown,
.stApp .block-container .stMarkdown p,
.stApp .block-container [data-testid="stWidgetLabel"],
.stApp .block-container [data-testid="stWidgetLabel"] p,
.stApp .block-container .stCheckbox label,
.stApp .block-container .stRadio label,
.stApp .block-container .stSelectbox label,
.stApp .block-container .stTextInput label,
.stApp .block-container .stFileUploader label,
.stApp .block-container [data-testid="stExpander"] summary,
.stApp .block-container [data-testid="stExpander"] p,
.stApp .block-container strong,
.stApp .block-container b {
  color: var(--dp-ink) !important;
}
.stApp .block-container [data-testid="stCaption"],
.stApp .block-container .stCaption,
.stApp .block-container small {
  color: var(--dp-muted) !important;
}

/* Keep header chrome out of the way without breaking the scroll shell */
.stApp [data-testid="stHeader"],
.stApp header[data-testid="stHeader"],
.stApp .stAppHeader {
  background: transparent !important;
  background-color: transparent !important;
}
.stApp [data-testid="stToolbar"] {
  color: var(--dp-ink) !important;
}

/* Restore Streamlit’s scroll shell (parent is overflow:hidden + absolute fill) */
[data-testid="stAppScrollToBottomContainer"],
section.main,
div[data-testid="stMain"],
.stMain {
  overflow-x: hidden !important;
  overflow-y: auto !important;
  height: 100dvh !important;
  max-height: 100dvh !important;
}

/*
  Extra top padding so tab labels clear the sticky toolbar.
  Never set overflow on these — they live inside the scroll shell.
*/
.stMainBlockContainer.block-container,
div[data-testid="stMainBlockContainer"],
.block-container {
  padding-top: 4.75rem !important;
  padding-bottom: 3.5rem !important;
  max-width: 1120px;
}

/* Give Streamlit vertical stacks room to breathe */
.stApp .block-container [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] {
  margin-bottom: 0.15rem;
}
.stApp .block-container [data-testid="stHorizontalBlock"] {
  gap: 1.35rem !important;
  margin: 0.35rem 0 1.1rem 0 !important;
}
.stApp .block-container h2,
.stApp .block-container h3 {
  margin-top: 1.35rem !important;
  margin-bottom: 0.65rem !important;
}

/* ---- Sidebar (always dark navy; light text; white KPI cards) ---- */
section[data-testid="stSidebar"] {
  background: var(--dp-sidebar) !important;
  border-right: 1px solid color-mix(in srgb, var(--dp-sidebar-ink) 8%, transparent);
}
section[data-testid="stSidebar"] > div {
  background: transparent !important;
}
section[data-testid="stSidebar"] .brand {
  font-family: var(--dp-serif) !important;
  font-size: 1.65rem;
  font-weight: 700;
  letter-spacing: -0.03em;
  color: var(--dp-sidebar-ink) !important;
  margin: 0.15rem 0 0.1rem 0;
  line-height: 1.15;
}
section[data-testid="stSidebar"] .sub {
  font-size: 0.82rem;
  color: var(--dp-sidebar-muted) !important;
  margin: 0 0 0.85rem 0;
  line-height: 1.35;
}
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stMarkdown p,
section[data-testid="stSidebar"] small {
  color: var(--dp-sidebar-ink) !important;
}
section[data-testid="stSidebar"] [data-testid="stCaption"] {
  color: var(--dp-sidebar-muted) !important;
  opacity: 1 !important;
  line-height: 1.45 !important;
}
section[data-testid="stSidebar"] hr {
  border-color: color-mix(in srgb, var(--dp-sidebar-ink) 14%, transparent);
  margin: 0.85rem 0 !important;
}
section[data-testid="stSidebar"] .stRadio label,
section[data-testid="stSidebar"] [role="radiogroup"] label {
  color: var(--dp-sidebar-ink) !important;
  font-size: 0.9rem !important;
}
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
  color: var(--dp-sidebar-muted) !important;
  font-size: 0.75rem !important;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  font-weight: 600 !important;
}
section[data-testid="stSidebar"] .dp-chip {
  display: inline-block;
  width: 100%;
  text-align: center;
  padding: 0.45rem 0.75rem;
  font-size: 0.82rem;
  font-weight: 700;
  border-radius: var(--dp-radius-sm);
  box-sizing: border-box;
}
section[data-testid="stSidebar"] .dp-chip-good {
  background: #e8f7ee !important;
  color: #0f5132 !important;
  border: 1px solid #a3d9b5 !important;
}
section[data-testid="stSidebar"] .dp-chip-caution {
  background: #fff3cd !important;
  color: #664d03 !important;
  border: 1px solid #e6c86a !important;
}
section[data-testid="stSidebar"] .dp-chip-bad {
  background: #f8d7da !important;
  color: #842029 !important;
  border: 1px solid #f1aeb5 !important;
}
section[data-testid="stSidebar"] .dp-side-about {
  color: var(--dp-sidebar-muted) !important;
  font-size: 0.84rem;
  line-height: 1.45;
  margin: 0.35rem 0 0.85rem 0;
}
section[data-testid="stSidebar"] .dp-side-about strong {
  color: var(--dp-sidebar-ink) !important;
  font-weight: 650;
}
section[data-testid="stSidebar"] .dp-side-steps {
  color: var(--dp-sidebar-muted) !important;
  font-size: 0.84rem;
  line-height: 1.45;
  margin: 0.25rem 0 0.85rem 1.1rem;
  padding: 0;
}
section[data-testid="stSidebar"] .dp-side-steps li {
  color: var(--dp-sidebar-muted) !important;
  margin: 0.3rem 0;
}
section[data-testid="stSidebar"] .dp-side-steps strong {
  color: var(--dp-sidebar-ink) !important;
  font-weight: 650;
}
section[data-testid="stSidebar"] .dp-side-data {
  color: var(--dp-sidebar-muted) !important;
  font-size: 0.78rem;
  line-height: 1.4;
  margin: 0.35rem 0 0.25rem 0;
}
section[data-testid="stSidebar"] .dp-side-section {
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--dp-sidebar-muted) !important;
  margin: 0 0 0.45rem 0;
}
section[data-testid="stSidebar"] .dp-side-kpi {
  background: #ffffff !important;
  border: 1px solid #d5e0e4;
  border-radius: var(--dp-radius);
  padding: 0.85rem 0.75rem 0.75rem;
  margin: 0 0 0.55rem 0;
  text-align: center;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.18);
}
section[data-testid="stSidebar"] .dp-side-kpi .label {
  display: block;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #5a717c !important;
  margin: 0 0 0.25rem 0;
}
section[data-testid="stSidebar"] .dp-side-kpi .value {
  display: block;
  font-family: var(--dp-serif) !important;
  font-size: 1.75rem;
  font-weight: 700;
  color: #0c1b22 !important;
  line-height: 1.1;
  margin: 0;
}

/* ---- Type ---- */
h1, h2, h3, h4 {
  font-family: var(--dp-serif) !important;
  color: var(--dp-ink) !important;
  letter-spacing: -0.025em;
  font-weight: 700 !important;
}
h1 { font-size: 2.05rem !important; margin-bottom: 0.35rem !important; }
h2 { font-size: 1.32rem !important; }
h3 { font-size: 1.1rem !important; }

.dp-page-kicker {
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--dp-accent) !important;
  margin: 0 0 0.45rem 0;
}
.dp-page-sub,
.dp-section-lead {
  color: var(--dp-muted) !important;
  font-size: 1.02rem;
  max-width: 40rem;
  line-height: 1.55;
  margin: 0 0 1.5rem 0;
}
.dp-takeaway {
  color: var(--dp-ink-soft) !important;
  font-size: 0.94rem;
  border-left: 3px solid var(--dp-accent);
  padding: 0.35rem 0 0.35rem 0.85rem;
  margin: 0.55rem 0 1.15rem;
  line-height: 1.5;
}
.dp-section-gap {
  height: 0.85rem;
}
.dp-section-rule {
  border: none;
  border-top: 1px solid var(--dp-line);
  margin: 1.6rem 0 1.35rem 0;
}

/* ---- Metrics ---- */
div[data-testid="stMetric"] {
  background: var(--dp-bg1) !important;
  border: 1px solid var(--dp-line) !important;
  border-radius: var(--dp-radius);
  padding: 1.15rem 1.15rem 1rem;
  box-shadow: var(--dp-shadow);
  min-height: 5.5rem;
}
div[data-testid="stMetric"] label,
div[data-testid="stMetric"] [data-testid="stMetricLabel"] {
  color: var(--dp-muted) !important;
  font-size: 0.78rem !important;
  letter-spacing: 0.02em;
  text-transform: uppercase;
  font-weight: 600 !important;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
  color: var(--dp-ink) !important;
  font-weight: 650 !important;
  font-size: 1.55rem !important;
}

/* ---- Tabs ---- */
.stTabs [data-baseweb="tab-list"] {
  gap: 0.15rem;
  background: transparent !important;
  padding: 0 0 0.35rem 0;
  border-radius: 0;
  border: none;
  border-bottom: 1px solid var(--dp-line);
  margin-bottom: 1rem !important;
}
.stTabs [data-baseweb="tab"] {
  border-radius: 0 !important;
  color: var(--dp-muted) !important;
  font-weight: 550 !important;
  padding: 0.55rem 0.85rem 0.65rem !important;
  background: transparent !important;
  box-shadow: none !important;
}
.stTabs [aria-selected="true"] {
  background: transparent !important;
  color: var(--dp-ink) !important;
  box-shadow: none !important;
  border-bottom: 2px solid var(--dp-accent) !important;
  margin-bottom: -1px;
}
.stTabs [data-baseweb="tab-highlight"] { display: none; }
.stTabs [data-baseweb="tab-border"] { display: none; }

/* ---- Buttons / inputs ---- */
.stButton > button {
  border-radius: var(--dp-radius-sm) !important;
  font-weight: 600 !important;
  border: 1px solid var(--dp-line) !important;
  background: var(--dp-bg1) !important;
  color: var(--dp-ink) !important;
  min-height: 2.5rem;
}
.stButton > button:hover {
  border-color: var(--dp-accent) !important;
  color: var(--dp-accent-ink) !important;
}
.stButton > button[kind="primary"],
.stButton > button[data-testid="baseButton-primary"] {
  background: var(--dp-accent) !important;
  border-color: var(--dp-accent) !important;
  color: #ffffff !important;
}
.stButton > button[kind="primary"] *,
.stButton > button[data-testid="baseButton-primary"] * {
  color: #ffffff !important;
}
div[data-baseweb="select"] > div,
.stTextInput input,
.stFileUploader section,
.stTextArea textarea {
  background: var(--dp-bg1) !important;
  color: var(--dp-ink) !important;
  border-color: var(--dp-line) !important;
  border-radius: var(--dp-radius-sm) !important;
}
.stCheckbox label, .stRadio label, .stSelectbox label, .stTextInput label {
  color: var(--dp-ink-soft) !important;
  font-weight: 500 !important;
}

/* ---- Tables / alerts / expanders ---- */
div[data-testid="stDataFrame"] {
  border: 1px solid var(--dp-line) !important;
  border-radius: var(--dp-radius) !important;
  overflow: hidden !important;
  background: var(--dp-bg1) !important;
  color: var(--dp-ink) !important;
  box-shadow: var(--dp-shadow);
}
div[data-testid="stDataFrame"] * {
  color: var(--dp-ink) !important;
  font-family: var(--dp-font) !important;
  font-size: 0.9rem !important;
}
div[data-testid="stDataFrame"] [role="columnheader"] {
  background-color: #d4dee4 !important;
  font-weight: 700 !important;
  letter-spacing: 0.02em;
  border-bottom: 1px solid var(--dp-line) !important;
}
div[data-testid="stDataFrame"] [role="gridcell"] {
  padding-top: 0.6rem !important;
  padding-bottom: 0.6rem !important;
}
div[data-testid="stDataFrame"] [role="row"]:hover {
  filter: brightness(0.97);
}
/* Hide Streamlit’s selection checkbox column — row click still selects */
div[data-testid="stDataFrame"] [role="columnheader"]:has(input[type="checkbox"]),
div[data-testid="stDataFrame"] [role="gridcell"]:has(input[type="checkbox"]),
div[data-testid="stDataFrame"] [data-testid="stCheckbox"],
div[data-testid="stDataFrame"] label[data-baseweb="checkbox"] {
  display: none !important;
  width: 0 !important;
  min-width: 0 !important;
  padding: 0 !important;
  margin: 0 !important;
  overflow: hidden !important;
}

/* Custom exec table (no Streamlit checkboxes) */
.dp-exec-table-wrap {
  border: 1px solid var(--dp-line);
  border-radius: var(--dp-radius);
  overflow: hidden;
  box-shadow: var(--dp-shadow);
  background: var(--dp-bg1);
  margin: 0.35rem 0 0.85rem 0;
}
.dp-exec-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: auto;
}
.dp-exec-table th {
  background: var(--dp-bg2) !important;
  color: var(--dp-ink) !important;
  font-size: 0.72rem !important;
  font-weight: 700 !important;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  text-align: left;
  padding: 0.8rem 1rem;
  border-bottom: 1px solid var(--dp-line);
  white-space: nowrap;
}
.dp-exec-table td {
  color: var(--dp-ink) !important;
  font-size: 0.9rem !important;
  padding: 0.72rem 1rem;
  border-bottom: 1px solid var(--dp-line-soft);
  vertical-align: middle;
}
.dp-exec-table tbody tr:last-child td {
  border-bottom: none;
}
.dp-exec-table tr.dp-row-even td { background: var(--dp-zebra-a) !important; }
.dp-exec-table tr.dp-row-odd td { background: var(--dp-zebra-b) !important; }
.dp-exec-table tr.dp-row-selected td {
  background: color-mix(in srgb, var(--dp-accent) 14%, var(--dp-bg1)) !important;
  box-shadow: inset 3px 0 0 var(--dp-accent);
}
.dp-exec-table .num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  font-feature-settings: "tnum";
  white-space: nowrap;
}
.dp-exec-table .status {
  font-weight: 650;
  white-space: nowrap;
}
.dp-exec-pick {
  margin: 0.15rem 0 1rem 0 !important;
}
.dp-exec-pick label {
  font-size: 0.78rem !important;
  font-weight: 650 !important;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  color: var(--dp-muted) !important;
}

div[data-testid="stAlert"] {
  border-radius: var(--dp-radius) !important;
  border: 1px solid var(--dp-line) !important;
  background: var(--dp-bg1) !important;
  color: var(--dp-ink) !important;
}
div[data-testid="stAlert"] p,
div[data-testid="stAlert"] span,
div[data-testid="stAlert"] div {
  color: var(--dp-ink) !important;
}

[data-testid="stExpander"] {
  background: var(--dp-bg1) !important;
  border: 1px solid var(--dp-line) !important;
  border-radius: var(--dp-radius) !important;
  color: var(--dp-ink) !important;
}
[data-testid="stExpander"] summary,
[data-testid="stExpander"] p,
[data-testid="stExpander"] span {
  color: var(--dp-ink) !important;
}

hr {
  border: none;
  border-top: 1px solid var(--dp-line);
  margin: 1.6rem 0;
}

/* ---- Custom cards (bg + ink always paired) ---- */
.dp-callout {
  background: var(--dp-bg1) !important;
  border: 1px solid var(--dp-line);
  border-left: 4px solid var(--dp-accent);
  border-radius: var(--dp-radius);
  padding: 1.15rem 1.35rem;
  margin: 0.25rem 0 1.5rem 0;
  box-shadow: var(--dp-shadow);
}
.dp-callout .label {
  font-size: 0.7rem;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  color: var(--dp-accent) !important;
  font-weight: 700;
  margin-bottom: 0.5rem;
}
.dp-callout p {
  margin: 0;
  line-height: 1.55;
  color: var(--dp-ink-soft) !important;
  font-size: 1.04rem;
}

.dp-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
  width: 7.25rem;
  min-width: 7.25rem;
  height: 1.7rem;
  padding: 0 0.45rem;
  border-radius: var(--dp-radius-sm);
  font-size: 0.72rem;
  font-weight: 650;
  letter-spacing: 0.02em;
  margin: 0;
  border: 1px solid transparent;
  vertical-align: middle;
  text-align: center;
  white-space: nowrap;
  line-height: 1;
}
/* Higher specificity so blanket rules never wash out chip ink */
.stApp .dp-chip-good,
.stApp .block-container .dp-chip-good {
  background: var(--dp-good-bg) !important;
  color: var(--dp-good-ink) !important;
  border-color: color-mix(in srgb, var(--dp-good-ink) 22%, transparent) !important;
}
.stApp .dp-chip-caution,
.stApp .block-container .dp-chip-caution {
  background: var(--dp-caution-bg) !important;
  color: var(--dp-caution-ink) !important;
  border-color: color-mix(in srgb, var(--dp-caution-ink) 22%, transparent) !important;
}
.stApp .dp-chip-bad,
.stApp .block-container .dp-chip-bad {
  background: var(--dp-bad-bg) !important;
  color: var(--dp-bad-ink) !important;
  border-color: color-mix(in srgb, var(--dp-bad-ink) 22%, transparent) !important;
}
.stApp .dp-chip-info,
.stApp .block-container .dp-chip-info {
  background: var(--dp-info-bg) !important;
  color: var(--dp-info-ink) !important;
  border-color: color-mix(in srgb, var(--dp-info-ink) 22%, transparent) !important;
}

.dp-card,
.dp-action-item,
.dp-field,
.dp-detail,
.dp-status-row {
  background: var(--dp-bg1) !important;
  border: 1px solid var(--dp-line);
  border-radius: var(--dp-radius);
  box-shadow: var(--dp-shadow);
  color: var(--dp-ink) !important;
  box-sizing: border-box;
  width: 100%;
}
.dp-card,
.dp-action-item,
.dp-field,
.dp-detail,
.dp-status-row {
  padding: 1.15rem 1.25rem;
  margin: 0 0 1rem 0;
}
.stApp .block-container .dp-card .dp-card-head,
.dp-card .dp-card-head {
  display: flex !important;
  align-items: center !important;
  gap: 0.75rem !important;
  margin: 0 0 0.55rem 0 !important;
}
.stApp .block-container .dp-card .dp-card-head h4,
.dp-card .dp-card-head h4 {
  font-family: var(--dp-serif) !important;
  margin: 0 !important;
  color: var(--dp-ink) !important;
  font-size: 1.08rem !important;
  line-height: 1.3 !important;
  flex: 1 1 auto !important;
  min-width: 0 !important;
}
.stApp .block-container .dp-card .dp-card-head .dp-chip,
.dp-card .dp-card-head .dp-chip {
  display: inline-flex !important;
  align-items: center !important;
  justify-content: center !important;
  box-sizing: border-box !important;
  width: 7.25rem !important;
  min-width: 7.25rem !important;
  max-width: 7.25rem !important;
  height: 1.7rem !important;
  min-height: 1.7rem !important;
  flex: 0 0 7.25rem !important;
  margin: 0 !important;
}
.dp-card p {
  margin: 0.35rem 0;
  color: var(--dp-ink-soft) !important;
  line-height: 1.55;
  font-size: 0.95rem;
}
.dp-card .meta {
  font-size: 0.78rem;
  color: var(--dp-muted) !important;
  margin-top: 0.7rem;
  padding-top: 0.55rem;
  border-top: 1px solid var(--dp-line-soft);
}

.dp-action-item .num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.35rem;
  height: 1.35rem;
  border-radius: 4px;
  background: var(--dp-accent-soft) !important;
  color: var(--dp-accent-ink) !important;
  font-size: 0.75rem;
  font-weight: 700;
  margin-right: 0.45rem;
}
.dp-action-item .title {
  color: var(--dp-ink) !important;
  font-weight: 600;
  font-size: 0.95rem;
  line-height: 1.35;
}
.dp-action-item .why {
  color: var(--dp-ink-soft) !important;
  font-size: 0.86rem;
  margin-top: 0.45rem;
  line-height: 1.4;
}
.dp-action-item .meta {
  color: var(--dp-muted) !important;
  font-size: 0.8rem;
  margin-top: 0.55rem;
}

.dp-field .name {
  color: var(--dp-ink) !important;
  font-weight: 600;
  font-size: 0.92rem;
  margin: 0.25rem 0 0.15rem;
}
.dp-field .value {
  color: var(--dp-ink-soft) !important;
  font-size: 1.02rem;
  margin: 0;
}
.dp-field .hint {
  color: var(--dp-muted) !important;
  font-size: 0.8rem;
  margin-top: 0.3rem;
}

.dp-detail .block-label {
  font-size: 0.68rem;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--dp-muted) !important;
  font-weight: 700;
  margin-bottom: 0.35rem;
}
.dp-detail .block-body {
  color: var(--dp-ink-soft) !important;
  font-size: 0.95rem;
  line-height: 1.55;
  margin-bottom: 1.05rem;
}
.dp-detail .block-body-emphasis {
  color: var(--dp-ink) !important;
  font-size: 1rem;
  font-weight: 700;
  line-height: 1.55;
  margin-bottom: 1.05rem;
}

.dp-status-row .name {
  color: var(--dp-ink) !important;
  font-weight: 650;
  margin: 0.35rem 0 0.2rem;
  font-size: 0.95rem;
}
.dp-status-row .sum {
  color: var(--dp-muted) !important;
  font-size: 0.8rem;
  line-height: 1.35;
  margin: 0;
}

/* Action strip — beat .block-container li/p ink overrides (same !important) */
.stApp .block-container .dp-actions {
  background: var(--dp-actions-bg) !important;
  color: var(--dp-actions-ink) !important;
  border-radius: var(--dp-radius);
  padding: 1.25rem 1.4rem;
  margin-top: 1.85rem;
  border: 1px solid var(--dp-actions-border);
}
.stApp .block-container .dp-actions h4,
.stApp .block-container .dp-actions li,
.stApp .block-container .dp-actions p,
.stApp .block-container .dp-actions span,
.stApp .block-container .dp-actions ol {
  color: var(--dp-actions-ink) !important;
}
.stApp .block-container .dp-actions h4 {
  margin: 0 0 0.6rem 0;
  font-family: var(--dp-serif) !important;
  font-size: 1.05rem;
  color: var(--dp-actions-title) !important;
}
.stApp .block-container .dp-actions ol { margin: 0; padding-left: 1.15rem; }
.stApp .block-container .dp-actions li {
  margin: 0.4rem 0;
  line-height: 1.45;
  font-size: 0.92rem;
}

/* Plotly / JSON / code blocks */
.stApp .block-container pre,
.stApp .block-container code,
.stApp .block-container .stJson {
  background: var(--dp-bg2) !important;
  color: var(--dp-ink) !important;
}

#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
"""


def get_theme() -> str:
    return st.session_state.get("dp_theme", "light")


def inject_theme(theme: str | None = None) -> None:
    theme = theme or get_theme()
    st.session_state["dp_theme"] = theme
    vars_block = _DARK_VARS if theme == "dark" else _LIGHT_VARS
    css = (
        "<style>\n"
        f':root, .stApp, .stApp[data-theme="{theme}"] {{{vars_block}}}\n'
        f"{_BASE_CSS}\n"
        "</style>"
    )
    st.markdown(css, unsafe_allow_html=True)


def theme_toggle() -> str:
    """Sidebar control. Returns 'light' or 'dark'."""
    current = get_theme()
    choice = st.sidebar.radio(
        "Appearance",
        options=["Light", "Dark"],
        index=0 if current == "light" else 1,
        horizontal=True,
        key="dp_theme_radio",
    )
    theme = "light" if choice == "Light" else "dark"
    st.session_state["dp_theme"] = theme
    return theme


def styled_table(
    df,
    *,
    key: str,
    height: int = 280,
    selectable: bool = False,
):
    """Theme-aware dataframe; optional single-row selection."""
    kwargs: dict = {
        "width": "stretch",
        "hide_index": True,
        "height": height,
        "key": key,
    }
    if selectable:
        return st.dataframe(
            df,
            on_select="rerun",
            selection_mode="single-row",
            **kwargs,
        )
    return st.dataframe(df, **kwargs)


def exec_select_table(
    rows: list[dict[str, str]],
    *,
    columns: list[tuple[str, str]],
    selected_key: str,
    key: str,
    numeric_cols: set[str] | None = None,
) -> str:
    """Exec-style zebra table with a Select Row control below it.

    rows: list of dicts with display values + a 'key' field used for selection.
    columns: list of (field, header label).
    Returns the selected row key.
    """
    numeric_cols = numeric_cols or set()
    if not rows:
        st.info("No rows to show.")
        return ""

    keys = [str(r["key"]) for r in rows]
    if key in st.session_state and st.session_state[key] in keys:
        current = str(st.session_state[key])
    else:
        current = st.session_state.get(selected_key, keys[0])
    if current not in keys:
        current = keys[0]

    # 1) Table first
    head = "".join(f"<th>{html.escape(label)}</th>" for _, label in columns)
    body_parts: list[str] = []
    for i, row in enumerate(rows):
        zebra = "dp-row-even" if i % 2 == 0 else "dp-row-odd"
        selected = " dp-row-selected" if str(row["key"]) == current else ""
        cells = []
        for field, _ in columns:
            val = html.escape(str(row.get(field, "—")))
            cls = (
                "num"
                if field in numeric_cols
                else ("status" if field == "status" else "")
            )
            cells.append(f'<td class="{cls}">{val}</td>')
        body_parts.append(
            f'<tr class="{zebra}{selected}">{"".join(cells)}</tr>'
        )
    st.markdown(
        f"""
        <div class="dp-exec-table-wrap">
          <table class="dp-exec-table">
            <thead><tr>{head}</tr></thead>
            <tbody>{"".join(body_parts)}</tbody>
          </table>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2) Filter directly under the table (above Detail)
    labels = {
        str(r["key"]): f"{r.get('title', r['key'])}  ·  {r.get('date', '')}"
        for r in rows
    }
    st.markdown('<div class="dp-exec-pick">', unsafe_allow_html=True)
    pick = st.selectbox(
        "Select Row",
        options=keys,
        index=keys.index(current),
        format_func=lambda k: labels.get(k, k),
        key=key,
    )
    st.markdown("</div>", unsafe_allow_html=True)
    st.session_state[selected_key] = pick
    return str(pick)


def sidebar_status(text: str, tone: str = "good") -> None:
    st.sidebar.markdown(chip(text, tone), unsafe_allow_html=True)


def sidebar_kpi(label: str, value: str | int) -> None:
    st.sidebar.markdown(
        f"""
        <div class="dp-side-kpi">
          <span class="label">{html.escape(label)}</span>
          <span class="value">{html.escape(str(value))}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def sidebar_about(text: str) -> None:
    st.sidebar.markdown(
        f'<p class="dp-side-section">What this is</p>'
        f'<p class="dp-side-about">{html.escape(text)}</p>',
        unsafe_allow_html=True,
    )


def sidebar_guide(
    *,
    what: str,
    used_for: str,
    steps: list[str],
    data_line: str | None = None,
) -> None:
    """TourMind-style sidebar context: what / used for / how / data loaded."""
    step_items = "".join(f"<li>{s}</li>" for s in steps)
    data_html = (
        f'<p class="dp-side-data">{html.escape(data_line)}</p>' if data_line else ""
    )
    st.sidebar.markdown(
        f"""
        <p class="dp-side-about"><strong>What this is:</strong> {html.escape(what)}</p>
        <p class="dp-side-about"><strong>What it's used for:</strong> {html.escape(used_for)}</p>
        <p class="dp-side-section">How to use it</p>
        <ol class="dp-side-steps">{step_items}</ol>
        {data_html}
        """,
        unsafe_allow_html=True,
    )


def chart_layout(fig, height: int = 320) -> None:
    """Apply theme-aware Plotly layout in place."""
    dark = get_theme() == "dark"
    paper = "#121a20" if dark else "#eef3f5"
    font = "#c2ced6" if dark else "#243842"
    grid = "#2a3842" if dark else "#c0ced6"
    line = "#3db8b0" if dark else "#0a5f66"
    fig.update_layout(
        height=height,
        margin=dict(l=24, r=16, t=48, b=24),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor=paper,
        font=dict(family="IBM Plex Sans, sans-serif", color=font, size=12),
        title=dict(font=dict(size=15, color=font)),
        xaxis=dict(gridcolor=grid, zeroline=False, showline=False),
        yaxis=dict(gridcolor=grid, zeroline=False, showline=False),
        hovermode="x unified",
    )
    fig.update_traces(line_color=line, marker=dict(size=7, color=line))


def page_header(title: str, subtitle: str = "", kicker: str = "DocPulse Briefing") -> None:
    sub = (
        f'<p class="dp-page-sub">{html.escape(subtitle)}</p>'
        if subtitle.strip()
        else ""
    )
    st.markdown(
        f'<p class="dp-page-kicker">{html.escape(title_words(kicker))}</p>'
        f"<h1>{html.escape(title_words(title))}</h1>"
        f"{sub}",
        unsafe_allow_html=True,
    )


def section_break(title: str | None = None) -> None:
    """Visual breathing room between major blocks on a tab."""
    if title:
        st.markdown(
            f'<hr class="dp-section-rule" />'
            f"<h2>{html.escape(title_words(title))}</h2>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown('<hr class="dp-section-rule" />', unsafe_allow_html=True)


def callout(title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="dp-callout">
          <div class="label">{html.escape(title_words(title))}</div>
          <p>{html.escape(body)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def chip(text: str, tone: str = "info") -> str:
    cls = {
        "good": "dp-chip-good",
        "caution": "dp-chip-caution",
        "bad": "dp-chip-bad",
        "info": "dp-chip-info",
    }.get(tone, "dp-chip-info")
    return f'<span class="dp-chip {cls}">{html.escape(text)}</span>'


def status_chip_html(severity: str) -> str:
    tone = {
        "critical": "bad",
        "warning": "caution",
        "info": "info",
    }.get(severity, "info")
    return chip(severity_label(severity), tone)


def insight_card(
    title: str,
    body: str,
    severity: str = "info",
    source: str | None = None,
) -> None:
    meta = f'<div class="meta">{html.escape(source)}</div>' if source else ""
    st.markdown(
        f"""
        <div class="dp-card">
          <div class="dp-card-head">
            {status_chip_html(severity)}
            <h4>{html.escape(title_words(title))}</h4>
          </div>
          <p>{html.escape(body).replace(chr(10), "<br/>")}</p>
          {meta}
        </div>
        """,
        unsafe_allow_html=True,
    )


def action_item(
    priority: int | str,
    action: str,
    owner: str = "",
    when: str = "",
    rationale: str = "",
) -> None:
    meta_bits = []
    if owner:
        meta_bits.append(f"Owner: {owner}")
    if when:
        meta_bits.append(f"When: {when}")
    meta = " · ".join(meta_bits)
    why = (
        f'<div class="why">{html.escape(rationale[:240])}</div>'
        if rationale
        else ""
    )
    st.markdown(
        f"""
        <div class="dp-action-item">
          <div class="title">
            <span class="num">{html.escape(str(priority))}</span>
            {html.escape(action)}
          </div>
          {why}
          {f'<div class="meta">{html.escape(meta)}</div>' if meta else ""}
        </div>
        """,
        unsafe_allow_html=True,
    )


def field_card(label: str, value: str, chip_html: str, hint: str) -> None:
    st.markdown(
        f"""
        <div class="dp-field">
          {chip_html}
          <div class="name">{html.escape(title_words(label))}</div>
          <p class="value">{html.escape(value or "—")}</p>
          <div class="hint">{html.escape(hint)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def detail_panel(
    what: str,
    why: str,
    meaning: str,
    next_step: str,
    chips_html: str = "",
) -> None:
    st.markdown(
        f"""
        <div class="dp-detail">
          {chips_html}
          <div style="height:0.55rem"></div>
          <div class="block-label">What We Saw</div>
          <div class="block-body-emphasis">{html.escape(what)}</div>
          <div class="block-label">Why It Was Flagged</div>
          <div class="block-body">{html.escape(why)}</div>
          <div class="block-label">What It Might Mean</div>
          <div class="block-body">{html.escape(meaning)}</div>
          <div class="block-label">Recommended Next Step</div>
          <div class="block-body" style="margin-bottom:0">{html.escape(next_step)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_tile(name: str, summary: str, ok: bool) -> None:
    st.markdown(
        f"""
        <div class="dp-status-row">
          {chip("Done" if ok else "Had trouble", "good" if ok else "bad")}
          <div class="name">{html.escape(title_words(name))}</div>
          <p class="sum">{html.escape(summary or "")}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def action_strip(title: str, actions: list[str]) -> None:
    if not actions:
        return
    items = "".join(f"<li>{html.escape(a)}</li>" for a in actions)
    st.markdown(
        f"""
        <div class="dp-actions">
          <h4>{html.escape(title_words(title))}</h4>
          <ol>{items}</ol>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_lead(text: str) -> None:
    st.markdown(
        f'<p class="dp-section-lead">{html.escape(text)}</p>',
        unsafe_allow_html=True,
    )


def takeaway(text: str) -> None:
    st.markdown(
        f'<p class="dp-takeaway">{html.escape(text)}</p>',
        unsafe_allow_html=True,
    )

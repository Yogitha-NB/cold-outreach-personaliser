"""Navy corporate styling (CSS + hero banner) for the Streamlit UI."""
from __future__ import annotations

NAVY = "#14284B"
NAVY_MID = "#1F3A68"
ACCENT = "#3B6FB6"

CSS = f"""
<style>
#MainMenu, footer {{visibility: hidden;}}
.block-container {{padding-top: 1.6rem; max-width: 1150px;}}

/* Hero banner */
.hero {{
  background: linear-gradient(120deg, {NAVY} 0%, {NAVY_MID} 60%, {ACCENT} 130%);
  color: #fff; padding: 1.6rem 2rem; border-radius: 16px; margin-bottom: 1.2rem;
  box-shadow: 0 8px 24px rgba(20,40,75,.25); animation: fadeIn .5s ease;
}}
.hero h1 {{color:#fff; margin:0; font-size:2rem; letter-spacing:.2px;}}
.hero p {{color:#D6E0F2; margin:.35rem 0 0 0; font-size:1.05rem;}}

/* Sidebar */
section[data-testid="stSidebar"] {{border-right: 1px solid #D5DDEB;}}
section[data-testid="stSidebar"] h2, section[data-testid="stSidebar"] h3 {{color:{NAVY};}}

/* Buttons */
.stButton > button, .stDownloadButton > button {{
  border-radius: 10px; font-weight: 600; transition: all .15s ease;
  border: 1.5px solid {NAVY_MID};
}}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {{
  background: {NAVY_MID}; color: #fff;
}}
.stButton > button:hover:not(:disabled), .stDownloadButton > button:hover {{
  transform: translateY(-1px); box-shadow: 0 4px 12px rgba(31,58,104,.3);
}}
.stButton > button[kind="primary"]:hover:not(:disabled) {{background: {NAVY};}}

/* Tabs */
button[data-baseweb="tab"] {{font-weight: 600; font-size: 1.02rem;}}
button[data-baseweb="tab"][aria-selected="true"] {{color: {NAVY_MID};}}

/* Cards and code blocks */
div[data-testid="stVerticalBlockBorderWrapper"] {{
  background: #fff; border-radius: 14px; border-color: #D5DDEB;
  box-shadow: 0 2px 8px rgba(20,40,75,.06);
}}
div[data-testid="stCode"] {{
  border: 1px solid #D5DDEB; border-left: 4px solid {NAVY_MID}; border-radius: 8px;
}}
div[data-testid="stMetric"] {{
  background: #fff; border: 1px solid #D5DDEB; border-top: 3px solid {NAVY_MID};
  border-radius: 12px; padding: .7rem 1rem; box-shadow: 0 2px 8px rgba(20,40,75,.06);
}}
div[data-testid="stMetricValue"] {{color: {NAVY};}}

.section-title {{
  color: {NAVY_MID}; font-weight: 700; font-size: .8rem; letter-spacing: .09em;
  text-transform: uppercase; margin: .4rem 0 .2rem 0;
}}
.tip {{color:#4A5875; font-size:.92rem; line-height:1.5;}}
@keyframes fadeIn {{from {{opacity:0; transform:translateY(6px);}} to {{opacity:1; transform:none;}}}}
</style>
"""


def hero(title: str, tagline: str) -> str:
    """Return the navy hero banner HTML."""
    return f'<div class="hero"><h1>{title}</h1><p>{tagline}</p></div>'


def section(label: str) -> str:
    """Return a small uppercase section label."""
    return f'<div class="section-title">{label}</div>'

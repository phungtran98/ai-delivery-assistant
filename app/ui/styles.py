"""Jira Blue theme for Agent Playground."""

JIRA_BLUE = "#0052CC"
JIRA_BLUE_SOFT = "#DEEBFF"
BG = "#F4F5F7"
CARD = "#FFFFFF"
TEXT = "#172B4D"
MUTED = "#6B778C"
BORDER = "#DFE1E6"
OK = "#00875A"
WARN = "#FF8B00"
DANGER = "#DE350B"


def inject_css() -> str:
    return f"""
<style>
  .stApp {{ background: {BG}; color: {TEXT}; }}
  [data-testid="stHeader"] {{ background: transparent; }}
  .ja-header {{
    display: flex; align-items: center; justify-content: space-between;
    padding: 0.75rem 0 1rem 0; border-bottom: 1px solid {BORDER}; margin-bottom: 1rem;
  }}
  .ja-brand {{ display: flex; align-items: center; gap: 0.75rem; }}
  .ja-logo {{
    width: 36px; height: 36px; border-radius: 8px; background: {JIRA_BLUE};
    color: white; font-weight: 700; display: flex; align-items: center; justify-content: center;
  }}
  .ja-title {{ font-size: 1.15rem; font-weight: 700; color: {TEXT}; margin: 0; }}
  .ja-sub {{ font-size: 0.8rem; color: {MUTED}; margin: 0; }}
  .ja-badge {{
    font-size: 0.75rem; font-weight: 600; padding: 0.25rem 0.6rem; border-radius: 999px;
    background: {JIRA_BLUE_SOFT}; color: {JIRA_BLUE};
  }}
  .ja-badge-warn {{ background: #FFFAE6; color: {WARN}; }}
  .ja-badge-err {{ background: #FFEBE6; color: {DANGER}; }}
  .ja-card {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 1rem; margin-bottom: 0.75rem;
  }}
  .ja-panel-title {{
    font-size: 0.85rem; font-weight: 700; color: {MUTED}; text-transform: uppercase;
    letter-spacing: 0.04em; margin-bottom: 0.5rem;
  }}
  .ja-placeholder {{ color: {MUTED}; font-size: 0.9rem; }}
  div[data-testid="stSidebar"] {{ background: {CARD}; border-right: 1px solid {BORDER}; }}
  .ja-metric {{ text-align: center; padding: 0.75rem; }}
  .ja-metric-label {{ font-size: 0.75rem; color: {MUTED}; text-transform: uppercase; }}
  .ja-metric-value {{ font-size: 1.6rem; font-weight: 700; }}
  .ja-thinking {{
    background: {JIRA_BLUE_SOFT}; color: {JIRA_BLUE}; border: 1px solid #B3D4FF;
    border-radius: 8px; padding: 0.55rem 0.75rem; margin-bottom: 0.75rem;
    font-size: 0.9rem; font-weight: 600;
  }}
  .ja-typing {{
    display: flex; align-items: center; gap: 0.65rem;
    padding: 0.65rem 0.25rem 0.25rem 0.25rem;
    margin-top: 0.5rem; border-top: 1px solid {BORDER};
  }}
  .ja-typing-label {{ color: {MUTED}; font-size: 0.85rem; }}
  .ja-typing-dots {{ display: inline-flex; align-items: center; gap: 5px; }}
  .ja-typing-dots span {{
    width: 7px; height: 7px; border-radius: 50%; background: {MUTED};
    display: inline-block;
    animation: ja-bounce 1.2s infinite ease-in-out;
  }}
  .ja-typing-dots span:nth-child(1) {{ animation-delay: 0s; }}
  .ja-typing-dots span:nth-child(2) {{ animation-delay: 0.15s; }}
  .ja-typing-dots span:nth-child(3) {{ animation-delay: 0.3s; }}
  @keyframes ja-bounce {{
    0%, 80%, 100% {{ transform: translateY(0); opacity: 0.45; }}
    40% {{ transform: translateY(-5px); opacity: 1; }}
  }}
  div[data-testid="stVerticalBlockBorderWrapper"] {{
    background: {CARD}; border-color: {BORDER} !important;
  }}
  /* Inspector JSON dài → scroll trong khung cố định */
  div[data-testid="stJson"] {{
    max-height: 420px;
    overflow: auto !important;
  }}
  div[data-testid="stJson"] > div {{
    max-height: 420px;
    overflow: auto !important;
  }}
</style>
"""

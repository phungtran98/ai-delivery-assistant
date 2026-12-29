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
    display: flex; align-items: center; justify-content: space-between; gap: 1rem;
    padding: 0.85rem 0 1.1rem 0; border-bottom: 1px solid {BORDER}; margin-bottom: 1.1rem;
  }}
  .ja-brand {{ display: flex; align-items: center; gap: 0.9rem; min-width: 0; }}
  .ja-logo-img {{
    width: 48px; height: 48px; border-radius: 14px; object-fit: cover;
    background: {CARD}; border: 1px solid {BORDER};
    box-shadow: 0 1px 2px rgba(23, 43, 77, 0.08);
    flex-shrink: 0;
  }}
  .ja-title {{
    font-size: 1.35rem; font-weight: 750; letter-spacing: -0.02em;
    color: {TEXT}; margin: 0; line-height: 1.2;
  }}
  .ja-sub {{
    font-size: 0.84rem; color: {MUTED}; margin: 0.2rem 0 0 0; line-height: 1.35;
  }}
  .ja-header-badges {{
    display: flex; gap: 0.5rem; align-items: center; flex-wrap: wrap; justify-content: flex-end;
  }}
  .ja-badge {{
    font-size: 0.75rem; font-weight: 600; padding: 0.28rem 0.7rem; border-radius: 999px;
    background: {JIRA_BLUE_SOFT}; color: {JIRA_BLUE};
  }}
  .ja-badge-warn {{ background: #FFFAE6; color: {WARN}; }}
  .ja-badge-err {{ background: #FFEBE6; color: {DANGER}; }}
  .ja-card {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 1rem; margin-bottom: 0.75rem;
  }}
  .ja-panel-title {{
    font-size: 0.78rem; font-weight: 650; color: {MUTED};
    letter-spacing: 0.02em; margin: 0.85rem 0 0.4rem 0;
  }}
  .ja-panel-title:first-child {{ margin-top: 0; }}
  .ja-auth-card {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px;
    padding: 1.1rem 1.25rem 1.25rem; margin: 0.25rem auto 0; max-width: 22rem;
    box-shadow: 0 1px 2px rgba(23, 43, 77, 0.06);
  }}
  .ja-auth-card .ja-panel-title {{ margin-top: 0; }}
  .ja-auth-card [data-testid="stForm"] {{ border: none; padding: 0; margin: 0; }}
  .ja-auth-card div[data-testid="stVerticalBlock"] > div {{ max-width: 100%; }}
  .ja-chip-row {{
    display: flex; flex-wrap: wrap; gap: 0.35rem; margin-bottom: 0.25rem;
  }}
  .ja-chip {{
    display: inline-flex; align-items: center;
    background: {JIRA_BLUE_SOFT}; border: 1px solid #B3D4FF;
    border-radius: 999px; padding: 0.15rem 0.55rem;
  }}
  .ja-chip code {{
    font-size: 0.72rem; color: {JIRA_BLUE}; background: transparent; padding: 0;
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
    padding: 0.15rem 0;
    margin: 0;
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
  /* Khung chat: nền trắng nhẹ, bớt “card xám” */
  div[data-testid="stVerticalBlockBorderWrapper"] {{
    background: #FAFBFC !important;
    border-color: {BORDER} !important;
    border-radius: 14px !important;
  }}
  /* Chat avatars: bo tròn, khung gọn */
  [data-testid="stChatMessageAvatarUser"] img,
  [data-testid="stChatMessageAvatarAssistant"] img,
  [data-testid="stChatMessage"] img {{
    border-radius: 50% !important;
    object-fit: cover !important;
    border: 1px solid {BORDER};
    background: {CARD};
  }}
  [data-testid="stChatMessage"] {{
    padding: 0.35rem 0.2rem;
    gap: 0.65rem;
  }}
  /* Bubble user vs bot */
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
    background: linear-gradient(180deg, #EEF4FF 0%, {JIRA_BLUE_SOFT} 100%);
    border: 1px solid #B3D4FF;
    border-radius: 14px 14px 6px 14px;
    padding: 0.65rem 0.75rem;
    margin: 0.35rem 0 0.55rem auto;
    max-width: 92%;
  }}
  [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 14px 14px 14px 6px;
    padding: 0.65rem 0.75rem;
    margin: 0.35rem 0 0.55rem 0;
    max-width: 96%;
    box-shadow: 0 1px 2px rgba(23, 43, 77, 0.04);
  }}
  [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p {{
    margin-bottom: 0.35rem;
  }}
  /* Inspector empty + trace timeline */
  .ja-empty {{
    background: {CARD}; border: 1px dashed {BORDER}; border-radius: 12px;
    padding: 1rem 0.9rem; text-align: left;
  }}
  .ja-empty-title {{
    font-size: 0.92rem; font-weight: 650; color: {TEXT}; margin-bottom: 0.25rem;
  }}
  .ja-empty-hint {{ font-size: 0.82rem; color: {MUTED}; line-height: 1.4; }}
  .ja-trace-item {{
    display: flex; gap: 0.65rem; align-items: flex-start;
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 10px;
    padding: 0.55rem 0.7rem; margin-bottom: 0.45rem;
  }}
  .ja-trace-ok {{ border-left: 3px solid {OK}; }}
  .ja-trace-bad {{ border-left: 3px solid {DANGER}; }}
  .ja-trace-icon {{
    width: 1.25rem; height: 1.25rem; border-radius: 999px;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 0.75rem; font-weight: 700; flex-shrink: 0; margin-top: 0.1rem;
  }}
  .ja-trace-ok .ja-trace-icon {{ background: #E3FCEF; color: {OK}; }}
  .ja-trace-bad .ja-trace-icon {{ background: #FFEBE6; color: {DANGER}; }}
  .ja-trace-step {{ font-size: 0.88rem; font-weight: 650; color: {TEXT}; }}
  .ja-trace-detail {{
    font-size: 0.78rem; color: {MUTED}; margin-top: 0.15rem;
    word-break: break-word; line-height: 1.35;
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



def documents_css() -> str:
    """Keep the document editor and its controls on the same light palette."""
    return f"""
<style>
  [data-testid="stWidgetLabel"] p,
  [data-testid="stRadio"] label p {{
    color: {TEXT};
  }}
  [data-testid="stSelectbox"] :is([role="group"], [data-baseweb="select"] > div) {{
    background: {CARD};
    border-color: {BORDER};
    color: {TEXT};
  }}
  [data-testid="stSelectbox"] :is(input, button) {{
    color: {TEXT};
  }}
  [data-testid="stSelectbox"] svg {{
    fill: {MUTED};
  }}
  [role="listbox"],
  [role="option"] {{
    background: {CARD};
    color: {TEXT};
  }}
  [role="option"]:is(:hover, :focus-visible, [aria-selected="true"]) {{
    background: {JIRA_BLUE_SOFT};
  }}
  [data-testid="stForm"],
  [data-testid="stExpander"] details {{
    background: {CARD};
    border-color: {BORDER};
  }}
  [data-testid="stTextArea"] :is([data-testid="stTextAreaRootElement"], [data-baseweb="textarea"]) {{
    background: {CARD};
    border-color: #A5B3C6;
  }}
  [data-testid="stTextArea"] :is([data-testid="stTextAreaRootElement"], [data-baseweb="textarea"]):focus-within {{
    border-color: {JIRA_BLUE};
  }}
  [data-testid="stTextArea"] textarea {{
    background: {CARD};
    caret-color: {TEXT};
    color: {TEXT};
    -webkit-text-fill-color: {TEXT};
  }}
  [data-testid="stTextArea"] [data-testid="InputInstructions"] {{
    color: {MUTED};
  }}
  [data-testid="stExpander"] summary {{
    background: #EAF1FB;
    color: {TEXT};
  }}
  [data-testid="stExpander"] pre,
  [data-testid="stExpander"] code {{
    background: {BG} !important;
    color: {TEXT} !important;
    overflow-wrap: anywhere;
    white-space: pre-wrap;
  }}
  [data-testid="stFormSubmitButton"] button:is([kind="primary"], [kind="primaryFormSubmit"]) {{
    background: {JIRA_BLUE};
    border-color: {JIRA_BLUE};
    color: {CARD};
  }}
  [data-testid="stFormSubmitButton"] button:is([kind="primary"], [kind="primaryFormSubmit"]):hover {{
    background: #0047B2;
    border-color: #0047B2;
  }}
  :is([data-testid="stButton"], [data-testid="stFormSubmitButton"])
    button:is([kind="secondary"], [kind="secondaryFormSubmit"]) {{
    background: {CARD};
    border-color: #A5B3C6;
    color: {TEXT};
  }}
  :is([data-testid="stButton"], [data-testid="stFormSubmitButton"])
    button:is([kind="secondary"], [kind="secondaryFormSubmit"]):enabled:is(:hover, :active) {{
    background: {JIRA_BLUE_SOFT};
    border-color: {JIRA_BLUE};
    color: {TEXT};
  }}
  :is([data-testid="stButton"], [data-testid="stFormSubmitButton"])
    button:is([kind="secondary"], [kind="secondaryFormSubmit"]):focus-visible {{
    outline: 2px solid {JIRA_BLUE};
    outline-offset: 2px;
    color: {TEXT};
  }}
</style>
"""



def weekly_report_css() -> str:
    return f"""
<style>
  .st-key-weekly-report-panel {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 1rem;
  }}
  [class*="st-key-weekly-report-row-"] {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 0.7rem 0.9rem;
  }}
  .weekly-list-heading {{
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.3rem 0.6rem;
    color: {TEXT};
  }}
  .weekly-status {{
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    background: {JIRA_BLUE_SOFT};
    color: #0747A6;
    font-size: 0.75rem;
    font-weight: 650;
    line-height: 1.3;
    white-space: nowrap;
  }}
  .weekly-status-awaiting_review {{ background: #FFF0C2; color: #704600; }}
  .weekly-status-approved {{ background: #DCFCE7; color: #166534; }}
  .weekly-status-rejected {{ background: #FEE4E2; color: #9F2017; }}
  .weekly-list-period {{ color: {MUTED}; font-size: 0.8rem; margin-top: 0.2rem; }}
  .weekly-report-id {{ font-family: ui-monospace, monospace; font-size: 0.75rem; }}
  [class*="st-key-weekly-report-row-"] [data-testid="stButton"] button[kind="primary"] {{
    background: {JIRA_BLUE};
    border-color: {JIRA_BLUE};
    color: {CARD};
  }}
  [class*="st-key-weekly-report-row-"] [data-testid="stButton"] button[kind="primary"]:hover {{
    background: #0047B2;
    border-color: #0047B2;
  }}
  [class*="st-key-weekly_decide_"] [data-testid="stButton"] button[kind="primary"] {{
    background: {OK};
    border-color: {OK};
    color: {CARD};
  }}
  [class*="st-key-weekly_decide_"] [data-testid="stButton"] button[kind="primary"]:hover {{
    background: #006644;
    border-color: #006644;
  }}
  [class*="st-key-weekly_confirm_submit_"] [data-testid="stButton"] button[kind="primary"] {{
    background: {JIRA_BLUE};
    border-color: {JIRA_BLUE};
    color: {CARD};
  }}
  [class*="st-key-weekly_confirm_submit_"] [data-testid="stButton"] button[kind="primary"]:hover {{
    background: #0047B2;
    border-color: #0047B2;
  }}
  :is(
    [class*="st-key-weekly_decision_approve_"],
    [class*="st-key-weekly_decision_approve_"] [data-testid="stButton"]
  ) button[kind="primary"] {{
    background: {OK} !important;
    border-color: {OK} !important;
    color: {CARD} !important;
  }}
  :is(
    [class*="st-key-weekly_decision_approve_"],
    [class*="st-key-weekly_decision_approve_"] [data-testid="stButton"]
  ) button[kind="primary"]:hover {{
    background: #006644 !important;
    border-color: #006644 !important;
  }}
  :is(
    [class*="st-key-weekly_decision_cancel_"],
    [class*="st-key-weekly_confirm_cancel_"],
    [class*="st-key-weekly_cancel_delete_"]
  ) [data-testid="stButton"] button[kind="secondary"] {{
    background: #FEF3F2;
    border-color: #F04438;
    color: #B42318;
  }}
  :is(
    [class*="st-key-weekly_decision_cancel_"],
    [class*="st-key-weekly_confirm_cancel_"],
    [class*="st-key-weekly_cancel_delete_"]
  ) [data-testid="stButton"] button[kind="secondary"]:enabled:is(:hover, :active) {{
    background: #FEE4E2;
    border-color: #D92D20;
    color: #912018;
  }}
  [class*="st-key-weekly_decision_reject_"] [data-testid="stButton"] button {{
    background: #D92D20;
    border-color: #D92D20;
    color: {CARD};
    font-weight: 650;
  }}
  [class*="st-key-weekly_decision_reject_"] [data-testid="stButton"] button:enabled:is(:hover, :active) {{
    background: #B42318;
    border-color: #B42318;
    color: {CARD};
  }}
  .st-key-weekly-report-detail {{
    border-top: 1px solid {BORDER};
    padding-top: 0.8rem;
  }}
  .st-key-weekly-delete-panel {{
    background: #FFF5F3;
    border: 1px solid #F2C7BF;
    border-radius: 8px;
    padding: 0.75rem;
  }}
  [class*="st-key-weekly-report-row-"] .st-key-weekly-delete-panel button[kind="primary"] {{
    background: #B42318;
    border-color: #B42318;
    color: {CARD};
  }}
  [class*="st-key-weekly-report-row-"] .st-key-weekly-delete-panel button[kind="primary"]:hover {{
    background: #912018;
    border-color: #912018;
  }}
  .st-key-weekly-review-history table {{
    width: 100%;
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
    border-collapse: separate;
    border-spacing: 0;
    overflow: hidden;
  }}
  .st-key-weekly-review-history :is(th, td) {{
    border: 0;
    padding: 0.55rem 0.75rem;
    color: {TEXT};
    text-align: left;
    overflow-wrap: anywhere;
  }}
  .st-key-weekly-review-history thead th {{
    background: #EAF1FB;
    font-weight: 650;
  }}
  .st-key-weekly-review-history tbody :is(th, td) {{
    border-top: 1px solid {BORDER};
  }}
  .st-key-weekly-review-history tbody tr:nth-child(even) {{
    background: {BG};
  }}
  :is([data-testid="stNumberInput"], [data-testid="stDateInput"]) :is(input, button),
  :is([data-testid="stNumberInput"], [data-testid="stDateInput"]) [role="group"] {{
    background: {CARD};
    color: {TEXT};
  }}
  [data-testid="stDateInput"] :is([role="group"], div:has(> [role="group"])) {{
    background: {CARD};
    border-color: #A5B3C6;
  }}
  [data-testid="stDateInput"] :is([role="group"], div:has(> [role="group"])):focus-within {{
    border-color: {JIRA_BLUE};
  }}
  [data-testid="stDateInput"] [role="group"] [data-type] {{
    color: {TEXT};
    -webkit-text-fill-color: currentColor;
  }}
  [data-testid="stDateInput"] [role="group"] [data-type][data-focused] {{
    background: {JIRA_BLUE_SOFT};
    color: {JIRA_BLUE};
  }}
  [data-testid="stDateInput"] button:has(svg):not([data-selected]) {{
    background: #EAF1FB;
    border-color: {BORDER};
    color: {JIRA_BLUE};
  }}
  [data-testid="stMetricLabel"], [data-testid="stMetricValue"] {{ color: {TEXT}; }}
  .st-key-weekly-report-panel h4 {{ color: {TEXT}; font-size: 1.05rem; }}
  .weekly-source-list {{
    display: flex;
    align-items: flex-start;
    flex-wrap: wrap;
    gap: 0.35rem 0.5rem;
  }}
  .weekly-source {{
    min-width: 0;
    margin: 0;
  }}
  .weekly-source[open] {{
    flex-basis: 100%;
  }}
  .weekly-source summary {{
    width: fit-content;
    max-width: 100%;
    padding: 0.25rem 0.6rem;
    cursor: pointer;
    border: 1px solid #C2D1E5;
    border-radius: 6px;
    background: #F4F8FF;
    color: #0747A6;
    font-size: 0.8rem;
    font-weight: 600;
    overflow-wrap: anywhere;
  }}
  .weekly-source summary:hover, .weekly-source[open] summary {{ background: #DEEBFF; }}
  .weekly-source summary:focus-visible {{ outline: 2px solid {JIRA_BLUE}; outline-offset: 2px; }}
  .weekly-source-body {{
    margin-top: 0.35rem;
    padding: 0.7rem 0.85rem;
    border: 1px solid {BORDER};
    border-radius: 8px;
    background: #F8FAFD;
    color: {TEXT};
    max-height: 22rem;
    overflow: auto;
    overflow-wrap: anywhere;
    scroll-margin-top: 4rem;
  }}
  .weekly-source-body small {{ display: block; color: #50617A; }}
  .weekly-source-body p {{ white-space: pre-wrap; margin: 0.4rem 0 0; color: {TEXT}; }}
</style>
"""

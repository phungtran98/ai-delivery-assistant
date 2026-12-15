"""Demo scenario presets (prompts only — no business logic)."""
from __future__ import annotations

SCENARIO_PROMPTS: dict[str, str] = {
    "Project Overview": "Show project info for {project}.",
    "Sprint Health": "Show {project} sprint 12 health.",
    "Issue Details": "Show {project}-103 details.",
    "Unauthorized Access": "Show project info for {other_project}.",
    "Invalid Arguments": "Use get_project_info with project_key DELTA.",
    "Missing Issue": "Show issue details for {project}-999.",
    "API Failure": "Show project info for {project}.",
}

SCENARIO_HELP: dict[str, str] = {
    "Project Overview": "Tool: get_project_info · expect 200",
    "Sprint Health": "Tool: get_sprint_issues · Python evidence cards",
    "Issue Details": "Tool: get_issue_details · {project}-103",
    "Unauthorized Access": "Ask other project while Allowed stays put → 403",
    "Invalid Arguments": "project_key=DELTA → 404 (unknown project)",
    "Missing Issue": "issue_key={project}-999 → 404 (issue not found)",
    "API Failure": "Simulated ConnectError / đường truyền tới Jira (không phải 404)",
}


def prompt_for_scenario(name: str, allowed_project: str) -> str:
    other = next(p for p in ("ALPHA", "BETA", "GAMMA") if p != allowed_project)
    tmpl = SCENARIO_PROMPTS[name]
    return tmpl.format(project=allowed_project, other_project=other)

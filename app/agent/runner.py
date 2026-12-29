"""
W5: tạo Agent + chạy 1 câu hỏi.

Flow ngắn:
  1) set allowed_project (ngữ cảnh user)
  2) LLM chọn tool
  3) tool gọi mock Jira + ghi trace
  4) get_sprint_issues: Python tính overdue/blocked rồi trả kèm evidence
  5) Agents SDK trả final_output (LLM chỉ diễn đạt evidence)
"""
import os
from datetime import date

from agents import Agent, RunConfig, Runner, function_tool

from app.agent import tools as jira
from app.agent.analyze import sprint_health_evidence
from app.agent.context import reset_allowed_project, set_allowed_project
from app.agent.errors import format_tool_error, http_status_from_exc, user_facing_tool_error
from app.agent.instructions import AGENT_INSTRUCTIONS
from app.agent.schemas import IssueKey, ProjectKey, SprintId
from app.agent.trace import (
    clear_traces,
    get_traces,
    log_tool,
    log_usage_from_agent_result,
    set_scenario_id,
)

# Ngày tham chiếu cố định để overdue deterministic (HUONG_DAN / slide W5).
AS_OF = date(2026, 11, 18)


@function_tool(failure_error_function=format_tool_error)
def get_project_info(project_key: ProjectKey) -> dict:
    """
    Get high-level info for one project (project_key, issue_count).

    Use when the user asks about a project itself, not a sprint list or a single issue.
    Argument: project_key — one of ALPHA, BETA, GAMMA.
    """
    args = {"project_key": project_key}
    try:
        data = jira.get_project_info(project_key)
        log_tool("get_project_info", args, result=data, http_status=200)
        return data
    except Exception as e:
        log_tool("get_project_info", args, error=user_facing_tool_error(e), http_status=http_status_from_exc(e))
        raise


@function_tool(failure_error_function=format_tool_error)
def get_sprint_issues(project_key: ProjectKey, sprint_id: SprintId) -> dict:
    """
    List sprint issues and include Python-computed overdue/blocked evidence.

    Use when the user asks for sprint issues, sprint board, or sprint health.
    Arguments: project_key (ALPHA|BETA|GAMMA), sprint_id (positive integer, e.g. 12).
    Do NOT use this for a single issue key — use get_issue_details instead.

    Return shape:
      issues: raw Jira issue list
      evidence: overdue/blocked already computed in Python (as_of fixed)
      overdue_issue_keys / blocked_issue_keys: convenience lists
    When summarizing health, use ONLY these keys — never invent or recompute.
    """
    args = {"project_key": project_key, "sprint_id": sprint_id}
    try:
        issues = jira.get_sprint_issues(project_key, sprint_id)
        evidence = sprint_health_evidence(issues, AS_OF)
        data = {
            "issues": issues,
            "evidence": evidence,
            "overdue_issue_keys": [r["issue_key"] for r in evidence["overdue"]],
            "blocked_issue_keys": [r["issue_key"] for r in evidence["blocked"]],
        }
        log_tool("get_sprint_issues", args, result=data, http_status=200)
        return data
    except Exception as e:
        log_tool("get_sprint_issues", args, error=user_facing_tool_error(e), http_status=http_status_from_exc(e))
        raise


@function_tool(failure_error_function=format_tool_error)
def get_issue_details(issue_key: IssueKey) -> dict:
    """
    Get full details for one issue by key.

    Use when the user names a specific issue_key (e.g. ALPHA-103, BETA-106).
    Argument: issue_key — format PROJECT-number.
    Do NOT use this to list a whole sprint — use get_sprint_issues instead.
    """
    args = {"issue_key": issue_key}
    try:
        data = jira.get_issue_details(issue_key)
        log_tool("get_issue_details", args, result=data, http_status=200)
        return data
    except Exception as e:
        log_tool("get_issue_details", args, error=user_facing_tool_error(e), http_status=http_status_from_exc(e))
        raise


def build_agent() -> Agent:
    """Agent chỉ được dùng 3 tool đọc ở trên. Model lấy từ OPENAI_MODEL."""
    return Agent(
        name="JiraSprintAnalyst",
        model=os.environ["OPENAI_MODEL"],
        instructions=AGENT_INSTRUCTIONS,
        tools=[get_project_info, get_sprint_issues, get_issue_details],
    )


def run_jira_agent(message: str, allowed_project: str, scenario_id: str | None = None):
    """
    Chạy 1 case (sync).
    Cần: mock Jira :8001 + OPENAI_API_KEY + OPENAI_MODEL trong .env

    Trả về: (result từ SDK, danh sách tool traces)
    """
    clear_traces()
    set_scenario_id(scenario_id)
    scope = set_allowed_project(allowed_project)
    try:
        result = Runner.run_sync(build_agent(), message, max_turns=5, run_config=RunConfig(tracing_disabled=True))
    finally:
        reset_allowed_project(scope)
    log_usage_from_agent_result(result, model=os.environ.get("OPENAI_MODEL"))
    return result, get_traces()


async def run_jira_agent_async(
    message: str, allowed_project: str, scenario_id: str | None = None
):
    """Giống run_jira_agent nhưng dùng Runner.run (async). Trace theo ContextVar từng task."""
    clear_traces()
    set_scenario_id(scenario_id)
    scope = set_allowed_project(allowed_project)
    try:
        result = await Runner.run(build_agent(), message, max_turns=5, run_config=RunConfig(tracing_disabled=True))
    finally:
        reset_allowed_project(scope)
    log_usage_from_agent_result(result, model=os.environ.get("OPENAI_MODEL"))
    return result, get_traces()

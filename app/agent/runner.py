"""
W5: tạo Agent + chạy 1 câu hỏi.

Flow ngắn:
  1) set allowed_project (ngữ cảnh user)
  2) LLM chọn tool
  3) tool gọi mock Jira + ghi trace

Sprint health (bước E):
  get_sprint_issues → Python overdue/blocked → LLM tóm tắt từ evidence
"""
import os
from datetime import date

from agents import Agent, Runner, function_tool

from app.agent import tools as jira
from app.agent.analyze import sprint_health_evidence, summarize_sprint_health
from app.agent.context import set_allowed_project
from app.agent.errors import format_tool_error, http_status_from_exc
from app.agent.instructions import AGENT_INSTRUCTIONS
from app.agent.schemas import ProjectKey, SprintId
from app.agent.trace import (
    clear_traces,
    get_traces,
    log_tool,
    log_usage_from_agent_result,
    set_scenario_id,
)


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
        log_tool("get_project_info", args, error=str(e), http_status=http_status_from_exc(e))
        raise


@function_tool(failure_error_function=format_tool_error)
def get_sprint_issues(project_key: ProjectKey, sprint_id: SprintId) -> list:
    """
    List all issues in a project sprint.

    Use when the user asks for sprint issues / sprint board items.
    Arguments: project_key (ALPHA|BETA|GAMMA), sprint_id (positive integer, e.g. 12).
    Do NOT use this for a single issue key — use get_issue_details instead.
    """
    args = {"project_key": project_key, "sprint_id": sprint_id}
    try:
        data = jira.get_sprint_issues(project_key, sprint_id)
        log_tool("get_sprint_issues", args, result=data, http_status=200)
        return data
    except Exception as e:
        log_tool("get_sprint_issues", args, error=str(e), http_status=http_status_from_exc(e))
        raise


@function_tool(failure_error_function=format_tool_error)
def get_issue_details(issue_key: str) -> dict:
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
        log_tool("get_issue_details", args, error=str(e), http_status=http_status_from_exc(e))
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
    Chạy 1 case.
    Cần: mock Jira :8001 + OPENAI_API_KEY + OPENAI_MODEL trong .env

    Trả về: (result từ SDK, danh sách tool traces)
    """
    clear_traces()
    set_scenario_id(scenario_id)
    set_allowed_project(allowed_project)
    result = Runner.run_sync(build_agent(), message, max_turns=5)
    log_usage_from_agent_result(result, model=os.environ.get("OPENAI_MODEL"))
    return result, get_traces()


def run_sprint_health(
    project_key: str,
    sprint_id: int,
    allowed_project: str,
    as_of: date | None = None,
    scenario_id: str | None = None,
):
    """
    Bước E: lấy issues → Python overdue/blocked → LLM summary từ evidence.
    Trả về: (summary, evidence, traces)
    """
    clear_traces()
    set_scenario_id(scenario_id)
    set_allowed_project(allowed_project)
    as_of = as_of or date(2026, 11, 18)
    args = {"project_key": project_key, "sprint_id": sprint_id}
    try:
        issues = jira.get_sprint_issues(project_key, sprint_id)
        log_tool("get_sprint_issues", args, result=issues, http_status=200)
    except Exception as e:
        log_tool("get_sprint_issues", args, error=str(e), http_status=http_status_from_exc(e))
        raise
    # Jira lỗi đã log+raise ở trên. LLM lỗi do summarize_sprint_health tự xử lý — không bọc lại.
    evidence = sprint_health_evidence(issues, as_of)
    summary = summarize_sprint_health(issues, as_of, evidence=evidence)
    return summary, evidence, get_traces()

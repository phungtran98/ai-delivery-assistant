"""W5 runner: đăng ký 3 tool (không gọi LLM)."""
from app.agent.runner import build_agent


def test_build_agent_has_three_tools(monkeypatch):
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    agent = build_agent()
    names = sorted(t.name for t in agent.tools)
    assert names == ["get_issue_details", "get_project_info", "get_sprint_issues"]
    assert agent.model == "test-model"

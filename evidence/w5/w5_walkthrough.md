# W5 — Walkthrough (F02 Jira Agent)

Hướng dẫn chạy mock Jira, agent, eval và UI demo. Chi tiết UI: `UI_README.md`.

## Prerequisites

- Python 3.11+, `pip install -r requirements.txt`, venv activated
- `.env` (copy từ `.env.example`, **không commit**): `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_BASE_URL` (nếu dùng Groq)
- Mock Jira read-only trên **127.0.0.1:8001**

## 1. Smoke & mock Jira

```bash
source .venv/bin/activate
python scripts/smoke_test.py          # kết thúc PASS
pytest -q tests/test_mock_jira.py    # 3 passed

uvicorn app.mock_jira:app --reload --port 8001
```

Docs: http://127.0.0.1:8001/docs

## 2. Một case agent (CLI)

Terminal 2 (mock vẫn chạy):

```bash
source .venv/bin/activate
python scripts/run_agent_one.py AGENT-02
```

Ví dụ AGENT-02: sprint BETA 12 — tool `get_sprint_issues` + sprint health (Python).

## 3. Eval 20 case gold

```bash
# mock :8001 đang chạy
python scripts/evaluate_w5_agent.py
# tuỳ chọn: W5_EVAL_CONCURRENCY=5 python scripts/evaluate_w5_agent.py
```

Output:

- `evidence/w5/w5_agent_eval.json`
- `evidence/w5/w5_tool_traces.jsonl` (một dòng / scenario, tool + usage)

## 4. Tests W5 + UI (không cần LLM cho hầu hết)

```bash
pytest -q tests/test_w5_analyze.py tests/test_w5_tools.py tests/test_w5_trace.py \
  tests/test_w5_runner.py tests/test_w5_errors.py tests/test_w5_context.py \
  tests/test_ui_mock_runner.py tests/test_ui_live_runner.py
# kỳ vọng: 27 passed
```

## 5. Streamlit demo

```bash
# Terminal 1: mock Jira :8001
# Terminal 2:
streamlit run app/ui/streamlit_app.py
```

- **Mock mode:** không gọi LLM; vẫn qua tool + mock Jira (demo $0).
- **Live mode:** cùng lõi `run_jira_agent` như eval (cần `.env`).

## 6. Present / workflow diagram

```bash
cd evidence/w5
python -m http.server 8765
```

Mở `http://127.0.0.1:8765/w5_presentation_slides.html` (iframe Archify cần HTTP, không mở `file://`).

File:

- `w5_presentation_slides.html` — chiếu
- `w5_workflow_archify.html` — luồng user → agent loop → tool → mock
- `w5_presentation.md` — kịch bản nói

## 7. Kiểm tra nhanh trước nộp

| Việc | Lệnh / file |
|------|-------------|
| Tool selection ≥ 85% | `w5_agent_eval.json` → `pass_tool_selection` |
| Unauth blocked 100% | `summary.unauthorized_blocked` = 3/3 |
| Trace | `w5_tool_traces.jsonl` (20 dòng) |
| Không tool ghi | chỉ `get_project_info`, `get_sprint_issues`, `get_issue_details` |
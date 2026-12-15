# Jira AI Assistant — UI Demo (W5)

Streamlit playground: chat với agent, xem tool trace / evidence / usage.

## Prerequisites

1. Python 3.11+ venv + `pip install -r requirements.txt`
2. Mock Jira trên cổng **8001**
3. **Live Mode** cần `.env`: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`  
   (optional cost): `LLM_INPUT_USD_PER_1M`, `LLM_OUTPUT_USD_PER_1M`

## Run

```bash
# Terminal 1 — mock Jira
source .venv/bin/activate
uvicorn app.mock_jira:app --reload --port 8001

# Terminal 2 — UI
source .venv/bin/activate
streamlit run app/ui/streamlit_app.py
```

Mở URL Streamlit (thường `http://localhost:8501`).

## Modes

| Mode | LLM | Jira | Cost |
|------|-----|------|------|
| **Mock** | Không gọi | Tools + auth thật qua `:8001` | `$0` (simulated) |
| **Live** | Agents SDK (`run_jira_agent`) | Cùng mock Jira | Token/cost thật từ trace |

Lỗi Live **không** tự chuyển sang Mock.

## Demo scenarios

| Scenario | Ý nghĩa |
|----------|---------|
| Project Overview | `get_project_info` |
| Sprint Health | Sprint 12 + evidence overdue/blocked (Python) |
| Issue Details | `{project}-103` |
| Unauthorized Access | Hỏi project khác với Allowed Project → 403 |
| Invalid Arguments | `DELTA` → 404 |
| Missing Issue | Issue `-999` → 404 (issue not found) |
| API Failure | Giả lập lỗi call/đường truyền (`ConnectError`) tới mock Jira |

Allowed Project chỉ là teaching mock (header `X-Allowed-Project`), không phải auth production.

## Inspector

- **Trace** — timeline từ tool/llm traces  
- **Args** — tool + HTTP status  
- **Evidence** — JSON sprint health (Python)  
- **Usage** — Mock = simulated $0; Live = actual tokens/cost  

Sprint metric cards (Total / Overdue / Blocked) luôn lấy từ **evidence Python**, không parse câu LLM.

Chat UX: khung scroll; tin user hiện trước; banner **Thinking…** khi agent đang chạy.

## Tests

```bash
pytest -q tests/test_ui_mock_runner.py tests/test_ui_live_runner.py
```

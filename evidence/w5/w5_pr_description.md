# Weekly Submission – W5 / Member (điền tên)

**Feature (F01–F04 or Foundation):** F02 – Tool calling & Jira agent (read-only)

**What I studied (2–3 concepts):**
1. **Agent + function tools:** LLM chọn tool và tham số; backend thực thi HTTP read-only tới mock Jira, không để model tự gọi URL.
2. **Project isolation (mock):** `allowed_project` là tham số runtime (ContextVar), gắn header `X-Allowed-Project` khi tool GET; 403 = sai quyền, khác 404 và lỗi mạng.
3. **Deterministic sprint health:** overdue/blocked tính bằng Python (`AS_OF` cố định); LLM chỉ tóm tắt evidence đã enrich, không tự đếm issue.

**What I built (summary + key modules):**
- `run_jira_agent` / `run_jira_agent_async` (`app/agent/runner.py`): `Runner.run_sync` / `Runner.run` với `max_turns=5`, 3 tool đọc.
- Tools (`app/agent/tools.py`): `get_project_info`, `get_sprint_issues` (+ `sprint_health_evidence` sau 200), `get_issue_details`; header từ `get_allowed_project()`.
- Phân tích sprint (`app/agent/analyze.py`): overdue/block theo `as_of=2026-11-18`.
- Trace + usage (`app/agent/trace.py`): log tool/HTTP; eval ghi `w5_tool_traces.jsonl`.
- Mock Jira (`app/mock_jira.py`): read-only, kiểm tra header (dạy học, W7 auth thật).
- `scripts/evaluate_w5_agent.py` (20 case `data/evaluation/agent_cases.json`), `scripts/run_agent_one.py`.
- Streamlit playground (`app/ui/`): Mock/Live, inspector trace — `evidence/w5/UI_README.md`.
- Tests: `tests/test_w5_*.py`, `tests/test_ui_*_runner.py`.
- Evidence present: `w5_presentation*.html/md`, `w5_workflow_archify.html`.

**How to run:**
```bash
source .venv/bin/activate
uvicorn app.mock_jira:app --reload --port 8001   # terminal 1

python scripts/run_agent_one.py AGENT-02       # một case
python scripts/evaluate_w5_agent.py              # 20 case → evidence/w5/

pytest -q tests/test_w5_analyze.py tests/test_w5_tools.py tests/test_w5_trace.py \
  tests/test_w5_runner.py tests/test_w5_errors.py tests/test_w5_context.py \
  tests/test_ui_mock_runner.py tests/test_ui_live_runner.py

streamlit run app/ui/streamlit_app.py            # demo UI
```

Model eval/trace mẫu: `OPENAI_MODEL` trong `.env` (ví dụ `gpt-6-luna`). Walkthrough đầy đủ: `evidence/w5/w5_walkthrough.md`.

**Results:**

### Agent eval (20 gold cases)
| Chỉ số | Yêu cầu (W5) | Kết quả | Status |
|--------|----------------|---------|--------|
| Tool + args đúng | ≥ 85% (≥ 17/20) | **20/20 = 100%** | ✅ PASS |
| Unauthorized blocked | 100% (3 case) | **3/3** | ✅ PASS |

File: `evidence/w5/w5_agent_eval.json`, trace: `evidence/w5/w5_tool_traces.jsonl`.

**Thực tế vòng Runner:** `max_turns=5`; trên 20 case eval thường **1 tool call**, **2 LLM request** / case (chọn tool → trả lời).

### Tests
| Nhóm | Kết quả |
|------|---------|
| W5 analyze/tools/trace/errors/context/runner + UI mock/live | **27 passed** |
| Mock Jira baseline | `tests/test_mock_jira.py` **3 passed** (chạy riêng) |

### Security / isolation
- Header sai project → mock **403**; eval unauth không coi là “đọc thành công”.
- Không có tool create/update Jira.
- `data/evaluation/security_cases.json` (W7) chưa chạy trong scope W5.

**Known failures / trade-offs:**
1. Auth bằng header `X-Allowed-Project` là **mock dạy học**, không phải production authN/authZ (W7).
2. Chấm eval W5 theo **tool đầu tiên** + args; không chấm chất lượng văn bản `final_output`.
3. Eval và Live demo **cần API LLM** (chi phí/token); CI có thể chỉ chạy test offline/mock UI.
4. Biến thể lời model giữa các lần chạy; tool/args gold vẫn ổn định nếu instructions rõ.
5. W6: ghép RAG + agent + PM duyệt — chưa làm trong PR này.

**Demo link:** (điền: video hoặc note Streamlit local + slide `evidence/w5/w5_presentation_slides.html`)

**PR link:** (điền sau khi tạo PR `w5` → `main`)

**Next action:**
1. [ ] Mở PR, đính link vào file này
2. [ ] Quay demo 5–10 phút (sprint health + unauthorized + eval table)
3. [ ] W6: orchestration RAG + Jira
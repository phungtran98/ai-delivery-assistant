# W5 — Slide draft (gọn · ~5 slide · nhiều nội dung/slide)

> **~8–10 phút** · Feature **F02** · Chiếu 5 slide; Mermaid/sequence đầy đủ ở [phụ lục](#phụ-lục-kiến-trúc--không-chiếu).

---

## Slide 1 — F02 Jira Agent · Kết quả & tiêu chí

**Tuần 5 · AI Delivery Assistant** — *read-only agent, sprint health*  
Presenter · branch `w5` · nộp 18/12/2026

**Bài toán:** PM hỏi Jira (tổng quan dự án, sprint 12, issue `*-103`, overdue/blocked). Agent **chọn tool + args**, chỉ **đọc** mock REST; **không** bịa issue/status; quyền theo **dự án được phép**, không suy từ câu chữ.

| Deliverable | Mô tả |
|-------------|--------|
| 3 tool + Pydantic | `get_project_info` · `get_sprint_issues` · `get_issue_details` |
| Agents SDK | Một `Runner` / câu hỏi · `AGENT_INSTRUCTIONS` · `format_tool_error` |
| Sprint health | `analyze.py` · `as_of=2026-11-18` · overdue/blocked **Python**, LLM chỉ trình bày |
| Obs | `trace.py` (tool, issue_keys, token, cost) · JSONL + eval JSON |
| UI | Streamlit Mock ($0) / Live · scenario + Inspector |

| Tiêu chí W5 | Target | Kết quả |
|-------------|--------|---------|
| Tool + args (20 case) | ≥ 85% | **20/20 · 100%** |
| Unauthorized block | 100% | **3/3** (403, không bịa data) |
| Tool ghi | 0 | Read-only mock |
| Tests W5/UI | — | **27 passed** |

**Chạy nhanh:** `uvicorn app.mock_jira:app --port 8001` · `streamlit run app/ui/streamlit_app.py` · `python scripts/evaluate_w5_agent.py`

---

## Slide 2 — Kiến trúc, tool & luật nghiệp vụ (1 slide dày)

**Luồng tổng**

```text
Streamlit (Live/Mock) hoặc evaluate_w5_agent
  → context: allowed_project → header X-Allowed-Project (tools.py)
  → Agents SDK: LLM chọn 1 trong 3 tool → httpx :8001 → mock_jira + issues.json
  → [chỉ get_sprint_issues] sprint_health_evidence → overdue_issue_keys / blocked_issue_keys
  → LLM final_output (markdown) + trace → chat / w5_agent_eval.json
```

| Tool | Intent | Args | HTTP | Ghi chú |
|------|--------|------|------|---------|
| `get_project_info` | Tổng quan, đếm issue | `project_key` | `GET /projects/{key}` | Trả `issue_count` |
| `get_sprint_issues` | Sprint board / **health** | `project_key`, `sprint_id` | `GET .../sprints/{id}/issues` | **Enrich** evidence Python |
| `get_issue_details` | Một ticket | `issue_key` | `GET /issues/{key}` | 404 issue trước, 403 sau |

**Sprint health (deterministic)** · ngày `2026-11-18`  
- **Overdue:** `due_date < as_of` và `status ≠ Done`  
- **Blocked:** field `blocker` non-empty  
- Ví dụ **BETA sprint 12:** 10 issue · **4 overdue** · **2 blocked** (103, 107 — *Awaiting API contract*)  
- Tool wrapper trả: `issues`, `evidence`, `overdue_issue_keys`, `blocked_issue_keys` — model **không** tự tính lại

**Auth mock (dạy học):** header phải **khớp** `project` đang GET → else **403**. Eval unauthorized: `allowed_project` ≠ project trong args (AGENT-05/10/16) → agent giải thích, eval `blocked=true`.

**Map file (mentor hỏi):** `runner.py` (SDK) · `tools.py` (HTTP) · `context.py` · `analyze.py` · `errors.py` · `trace.py` · `mock_jira.py`

---

## Slide 3 — Demo live (script 4–5 phút · 1 slide)

| # | Scenario | Setup | Kỳ vọng nói với mentor |
|---|----------|-------|-------------------------|
| 1 | **Sprint Health** | Live · Allowed **BETA** · Run | `get_sprint_issues(BETA,12)` · bảng LLM nhắc 4 overdue / 2 blocked · Inspector: trace + Args HTTP 200 |
| 2 | **Unauthorized** | Allowed **ALPHA** · hỏi **BETA** | Trace **403** · câu trả lời: không có quyền · **không** list issue BETA |
| 3 | **Issue Details** | `GAMMA-103` | Blocker API contract · một tool `get_issue_details` |
| 4 | **API Failure** *(nếu còn giờ)* | Scenario transport | `ConnectError` · chat **tự nhiên** · không URL nội bộ · không bịa sprint |

**Mock vs Live (cùng slide):**

| | Mock | Live |
|---|------|------|
| LLM | Không (intent regex) | Agents SDK |
| Jira / auth | Thật `:8001` | Thật |
| Cost | $0 simulated | Token + `estimated_cost_usd` trong trace |
| Fallback | **Không** auto Mock khi Live lỗi |

**Inspector:** Trace · Args (HTTP) · Evidence JSON · Usage · log `evidence/w5/w5_tool_traces.jsonl`  
*[Screenshot: 1 Sprint Health + 1 Unauthorized — dán vào slide khi có]*

---

## Slide 4 — Eval, trace & evidence nộp PR

```bash
python scripts/evaluate_w5_agent.py   # cần :8001 + .env OPENAI_*
pytest -q tests/test_w5_analyze.py tests/test_w5_tools.py tests/test_w5_trace.py \
  tests/test_w5_runner.py tests/test_w5_errors.py tests/test_w5_context.py \
  tests/test_ui_mock_runner.py tests/test_ui_live_runner.py   # 27 passed
```

**`w5_agent_eval.json` (summary):** `tool_accuracy: 1.0` · `unauthorized_blocked: 3/3` · `pass_tool_selection` · `pass_auth`

**Mỗi case lưu:** `scenario_id` · `predicted_tool/args` vs gold · `blocked` · `http_status` · excerpt `final_output`

**Trace (1 dòng / request sau collapse):** `tool_name`, `arguments`, `http_status`, `issue_keys`, `llm_usage` (in/out tokens, cost)

**File PR/evidence:** `w5_agent_eval.json` · `w5_tool_traces.jsonl` · `UI_README.md` · `w5_presentation.md` (script nói)

**Ví dụ một dòng eval (AGENT-14):** sprint BETA 12 — model tóm tắt **4 overdue, 2 blocked** khớp Python lists.

---

## Slide 5 — Hạn chế, W6 & kết

| Hạn chế (nói thật) | Hướng |
|--------------------|--------|
| `X-Allowed-Project` = mock | W7: bearer + RBAC server |
| Chưa ghép RAG + báo cáo tuần | W6: workflow + PM duyệt |
| Eval chấm tool/args/block | Chưa chấm chất lượng văn bản từng câu |
| Mock UI: regex intent | Live/eval là path “thật” |

**Đã chứng minh F02:** read-only agent · đúng tool/args · chặn trái phép · overdue/blocked deterministic · trace + playground.

**Cảm ơn · Q&A** — sẵn re-run eval trên branch PR.

---

## Phụ lục kiến trúc — không chiếu

### Mermaid đầy đủ (preview: mermaid.live / VS Code)

```mermaid
flowchart TB
  subgraph ENTRY["Điểm vào"]
    ST_L["Streamlit Live"]
    ST_M["Streamlit Mock"]
    EVAL["evaluate_w5_agent.py"]
  end
  subgraph CTX["context.py"]
    AP["allowed_project → header"]
    FTE["force_transport_error"]
  end
  subgraph AGENT["runner.py · Agents SDK"]
    RUN["Runner + 3 function_tool"]
  end
  subgraph HTTP["tools.py"]
    HX["httpx :8001"]
  end
  subgraph JIRA["mock_jira.py"]
    AUTH["404/403"]
  end
  subgraph PY["analyze.py · chỉ sprint tool"]
    EV["sprint_health_evidence"]
  end
  subgraph OBS["trace.py"]
    TR["tool + llm_usage + cost"]
  end
  ENTRY --> CTX --> RUN
  RUN <--> HTTP --> JIRA
  RUN --> PY --> RUN
  RUN --> TR --> EV
```

### Sequence Sprint health

```text
"BETA sprint health 12" → allowed BETA → get_sprint_issues(BETA,12)
→ 200 + issues → evidence(as_of 2026-11-18) → LLM markdown từ keys có sẵn
```

### Sequence Unauthorized

```text
allowed ALPHA → tool target BETA → header X-Allowed-Project: ALPHA → 403
→ format_tool_error → không bịa · eval blocked
```

---

## Ghi chú presenter (không chiếu)

- Nếu mentor ngắn giờ: demo chỉ **#1 + #2** trên Slide 3.
- Xuất HTML/PPT: copy từng slide section; Mermaid chỉ trong phụ lục hoặc slide 2 thu nhỏ.
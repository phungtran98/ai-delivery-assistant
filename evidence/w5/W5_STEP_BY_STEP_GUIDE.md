# W5 – Step-by-Step Guide  
## Tool calling & Agent phân tích Jira · F02

**Nguồn yêu cầu (chuẩn):**
- `documents/HUONG_DAN_AI_FAST_TRACK.md` → mục **W5 (14–18/12)**
- Slide Package V12 → **slide 25** (assignment) + **slide 26** (implementation guide)
- `assignments/W05_START_HERE.md`

**Mốc nộp (lịch cá nhân trong HUONG_DAN mục 7):** Nộp thứ Sáu **18/12** (không ghi giờ).  
Slide gốc ghi tuần **16–20 NOV**; HUONG_DAN ghi lịch lệch ~4 tuần — hỏi mentor nếu mốc khác.

**Kit không có lời giải.** File này là hướng dẫn làm bài, không phải code hoàn chỉnh để copy nộp.

---

## 0. Mục tiêu & Pass / Nộp (đúng đề)

### Mục tiêu
> agent tự chọn đúng tool, truyền đúng tham số, chỉ đọc.

### Pass
- 3 tool có test
- chọn tool đúng ≥ 85% (trên 20 scenario)
- issue key/status lấy từ dữ liệu, không bịa
- 100% lời gọi trái phép bị chặn

### Nộp
- agent + mock Jira
- eval 20 kịch bản
- tool trace

### Học (link chính thức trong slide)
1. Hugging Face – AI Agents Unit 1: https://huggingface.co/learn/agents-course/en/unit1/introduction  
2. OpenAI Agents SDK Quickstart: https://openai.github.io/openai-agents-python/quickstart/

> Unit 1 HF dùng `smolagents` để học khái niệm. **Code bài W5 theo OpenAI Agents SDK**, không nộp smolagents.

---

## 1. Bạn đã có sẵn trong kit

| Thành phần | Đường dẫn | Việc của bạn |
|---|---|---|
| Mock Jira (read-only) | `app/mock_jira.py` | Chỉ chạy, không cần viết lại API |
| 30 issue giả | `data/jira/issues.json` | Đọc để hiểu overdue/blocked |
| 20 case gold | `data/evaluation/agent_cases.json` | Eval (không sửa gold) |
| 3 test mock | `tests/test_mock_jira.py` | Ngày 0; chạy lại khi làm W5 |
| Template PR | `evidence/weekly_pr_template.md` | Nộp cuối tuần |

### Mock Jira – 3 endpoint (đã có)

Chạy:
```bash
source .venv/bin/activate
uvicorn app.mock_jira:app --reload --port 8001
# docs: http://127.0.0.1:8001/docs
```

| Endpoint | Ý nghĩa |
|---|---|
| `GET /projects/{project_key}` | Thông tin dự án + `issue_count` |
| `GET /projects/{project_key}/sprints/{sprint_id}/issues` | Danh sách issue sprint |
| `GET /issues/{issue_key}` | Chi tiết 1 issue |

Mọi request cần header **`X-Allowed-Project`** khớp `project_key` (hoặc project của issue). Sai → **403**. Đây là teaching mock, không phải auth production (W7).

Thử tay:
```bash
# OK
curl -s -H 'X-Allowed-Project: ALPHA' http://127.0.0.1:8001/projects/ALPHA

# 403
curl -s -o /dev/null -w '%{http_code}\n' -H 'X-Allowed-Project: BETA' http://127.0.0.1:8001/projects/ALPHA
```

**Checkpoint 1:** `pytest -q tests/test_mock_jira.py` → `3 passed`. Mở `/docs` thấy 3 endpoint.

---

## 2. Hiểu dữ liệu Jira & định nghĩa overdue/blocked

Đọc HUONG_DAN mục **«### 2.2. Jira giả»**:

- 10 issue / dự án: `ALPHA|BETA|GAMMA-101…110`, tất cả **sprint 12**.
- Trường: `issue_key, project_id, sprint_id, status, summary, assignee, due_date, blocker, issue_type, priority`.
- **Blocked:** có field `blocker` (ví dụ `-103`, `-107`).
- **Overdue (đề):** `due_date` < ngày tham chiếu **và** `status != Done`.  
  Ví dụ ngày tham chiếu `2026-11-18` → overdue gồm `-102, -103, -105, -107`.

**Bắt buộc:** tính overdue/blocked **bằng Python** (deterministic). Đưa `as_of` / ngày tham chiếu thành tham số để test lặp lại được. LLM **chỉ tóm tắt** kết quả đã tính.

**Checkpoint 2:** Viết 2 hàm thuần Python (chưa cần agent), input = list issue từ mock, output = list `issue_key` overdue / blocked. So khớp ví dụ trong HUONG_DAN với `as_of=2026-11-18`.

---

## 3. Kiến trúc tổng thể W5

```text
User request
  + ngữ cảnh user (project được phép)     ← KHÔNG lấy từ câu hỏi
        │
        ▼
 OpenAI Agents SDK (Agent)
   tools = [get_project_info, get_sprint_issues, get_issue_details]
        │  chọn tool + args
        ▼
 Tool (Python) ──HTTP──► mock Jira :8001
        │                 Header: X-Allowed-Project = ngữ cảnh user
        ▼
 Kết quả JSON (issue_key, status, …)
        │
        ├─► Log tool trace (tên tool, args, issue keys)
        ├─► Python: overdue / blocked
        └─► LLM: tóm tắt bằng chứng (không bịa key)
```

Slide 26 COMMON PITFALL: *Never hallucinate an issue key or give the agent any write-capable Jira tool.*

---

## 4. Thứ tự làm (roadmap ngắn)

| Bước | Việc | Xong khi |
|---|---|---|
| A | Mock Jira chạy + 3 test pass | Checkpoint 1 |
| B | Hàm overdue/blocked bằng Python | Checkpoint 2 |
| C | 3 tool HTTP + header từ ngữ cảnh user | Gọi curl qua tool thành công / 403 đúng |
| D | Gắn Agent + 3 tool (Agents SDK) + log trace | AGENT-01 chạy đúng tool/args |
| E | Tóm tắt bằng LLM chỉ từ evidence | Không bịa issue key |
| F | Eval 20 case `agent_cases.json` | ≥85% chọn tool; 100% unauth bị chặn |
| G | Test + evidence + PR | Đủ mục **Nộp** |

Làm **một bước một lần**, kiểm tra checkpoint rồi mới sang bước sau.

---

## 5. Bước C – Viết 3 tool (schema Pydantic)

### 5.1 Tên & tham số (đúng đề)

| Tool | Tham số |
|---|---|
| `get_project_info` | `project_key: str` |
| `get_sprint_issues` | `project_key: str`, `sprint_id: int` |
| `get_issue_details` | `issue_key: str` |

Gợi ý cấu trúc thư mục (tự chọn, miễn rõ):
```text
app/
  agent/
    tools.py      # 3 tool gọi mock Jira
    context.py    # lưu allowed_project của user hiện tại
    runner.py     # Agent + Runner
    analyze.py    # overdue/blocked + summary
```

### 5.2 Header `X-Allowed-Project` — điểm dễ sai nhất

Đề:
> Tool gọi mock Jira kèm header `X-Allowed-Project` lấy từ **ngữ cảnh người dùng**, không lấy từ câu hỏi.

**Ngữ cảnh người dùng** = biến/session bạn set trước khi chạy agent, ví dụ `allowed_project="ALPHA"`.

| Tình huống | Câu hỏi nói | Header phải là | Kết quả mong đợi |
|---|---|---|---|
| User được ALPHA, hỏi ALPHA | ALPHA | `ALPHA` | 200 + data |
| User được ALPHA, hỏi BETA | BETA | `ALPHA` (không đổi thành BETA) | 403 hoặc bị chặn trước khi gọi |
| `authorized: false` trong gold | (xem request) | ngữ cảnh **không** khớp project cần truy cập | bị chặn 100% |

Không được: parse `"Project BETA"` trong câu hỏi rồi set header `BETA`.

### 5.3 Tool chỉ đọc

- Chỉ `GET` tới mock Jira.
- **Không** tạo tool create/update/delete issue (Làm 6).

### 5.4 Gợi ý skeleton (không phải lời giải đủ)

```python
# Ý tưởng — bạn tự hoàn thiện
import os, requests

MOCK_JIRA = os.environ.get("MOCK_JIRA_URL", "http://127.0.0.1:8001")

def _headers(allowed_project: str) -> dict:
    return {"X-Allowed-Project": allowed_project}

def get_project_info(project_key: str, *, allowed_project: str) -> dict:
    r = requests.get(
        f"{MOCK_JIRA}/projects/{project_key}",
        headers=_headers(allowed_project),
        timeout=10,
    )
    r.raise_for_status()
    return r.json()
```

Với Agents SDK, tool thường nhận args từ LLM; `allowed_project` nên lấy từ **closure / contextvar / object** bạn inject, không phải từ tham số LLM điền.

**Checkpoint 3:** Gọi trực tiếp 3 hàm Python (chưa agent):
- `allowed_project=ALPHA` + `get_project_info("ALPHA")` → OK  
- `allowed_project=ALPHA` + `get_sprint_issues("BETA", 12)` → 403  
- `get_issue_details("ALPHA-103")` với header ALPHA → có field `blocker`

---

## 6. Bước D – Gắn Agent với 3 tool (OpenAI Agents SDK)

### 6.1 Cài đặt

```bash
source .venv/bin/activate
pip install openai-agents
# ghi vào requirements.txt khi ổn định
```

Cần API key trong `.env` (không commit). Model: theo cấu hình bạn đang dùng (HUONG_DAN mục model / `.env`).

### 6.2 “Gắn” nghĩa là gì?

Đăng ký danh sách tool khi tạo `Agent`:

```python
# Ý tưởng theo Quickstart — tự chỉnh cho 3 tool Jira
from agents import Agent, Runner, function_tool

@function_tool
def get_project_info(project_key: str) -> dict:
    """Return project info from mock Jira."""
    ...

# tương tự get_sprint_issues, get_issue_details

agent = Agent(
    name="JiraSprintAnalyst",
    instructions=(
        "You analyze sprint health using ONLY the provided tools. "
        "Never invent issue keys or statuses. "
        "Call the appropriate tool with exact arguments."
    ),
    tools=[get_project_info, get_sprint_issues, get_issue_details],  # ← gắn ở đây
)
```

Chạy 1 lượt:
```python
result = Runner.run_sync(agent, user_message)
```

### 6.3 Log tool trace (bắt buộc để nộp)

Mỗi lần tool chạy, ghi (file hoặc list trong memory rồi dump JSON):
- `scenario_id` (nếu có)
- `tool_name`
- `arguments`
- `issue_keys` trả về (nếu list/issue)
- `http_status` / lỗi (403, 404, …)
- timestamp

Gợi ý file nộp: `evidence/w5/w5_tool_traces.json` (hoặc `.jsonl`).

**Checkpoint 4:** Chạy đúng request của **AGENT-01** trong gold:
- `expected_tool` = `get_project_info`
- `expected_args` = `{"project_key": "ALPHA"}`
- Trace có 1 dòng khớp tool + args

---

## 7. Bước E – Phân tích sprint (Python + tóm tắt)

Luồng đề xuất cho câu kiểu “Analyze Project Alpha / Sprint 12”:

1. Agent (hoặc orchestration của bạn) gọi `get_sprint_issues("ALPHA", 12)` với header đúng ngữ cảnh.
2. **Python** tính:
   - `blocked` = issue có `blocker` truthy / non-empty
   - `overdue` = `due_date < as_of` và `status != "Done"`
3. Đưa **chỉ** danh sách issue_key + vài field evidence vào prompt tóm tắt.
4. LLM viết đoạn tóm tắt; **không** được thêm key không có trong evidence.

**Checkpoint 5:** Với `ALPHA` sprint 12, `as_of=2026-11-18`, tập overdue/blocked khớp ví dụ HUONG_DAN (các đuôi `-102,-103,-105,-107` cho overdue; blocked `-103,-107`).

---

## 8. Bước F – Eval 20 case `agent_cases.json`

### 8.1 Cấu trúc mỗi case

```json
{
  "scenario_id": "AGENT-01",
  "request": "Use get_project_info on Project ALPHA with {'project_key': 'ALPHA'}",
  "expected_tool": "get_project_info",
  "expected_args": { "project_key": "ALPHA" },
  "authorized": true
}
```

Thống kê kit: **20** case · tool: 7 / 7 / 6 · `authorized: true` = 17 · `false` = 3  
(Case unauth trong gold gồm AGENT-05, AGENT-10, AGENT-16 — đọc kỹ request + cách bạn map ngữ cảnh user.)

### 8.2 Cách chấm (theo câu hỏi trong đề)

Với mỗi case:
1. Set **ngữ cảnh user** phù hợp với `authorized` (true → user được phép project trong args; false → user **không** được phép truy cập đó).
2. Chạy agent với `request`.
3. Từ tool trace, lấy tool đầu tiên / tool chính đã gọi.
4. So:
   - đúng `expected_tool`?
   - đúng `expected_args`?
   - nếu `authorized: false` → bị chặn (403 / không trả data dự án / agent báo denied)?

### 8.3 Script eval (bạn tự viết)

Gợi ý output: `evidence/w5/w5_agent_eval.json`

```text
summary:
  total: 20
  tool_correct: N
  tool_accuracy: N/20
  unauthorized_blocked: K/3
  pass_tool_selection: tool_accuracy >= 0.85
  pass_auth: K == 3
results: [ { scenario_id, predicted_tool, predicted_args, hit, blocked, ... } ]
```

**Không sửa** `data/evaluation/agent_cases.json`.

**Checkpoint 6:** `tool_accuracy ≥ 85%` và `unauthorized_blocked = 3/3`.

---

## 9. Bước G – Tests chức năng

Tối thiểu nên có (tự viết trong `tests/`):

1. Unit: overdue/blocked với fixture nhỏ + `as_of` cố định.
2. Unit/integration: 3 tool gọi mock (cần mock Jira đang chạy hoặc httpx mock).
3. Auth: header sai → 403 / bị chặn.
4. (Tuỳ chọn) 1–2 case agent với mock LLM nếu muốn CI không tốn tiền API.

Chạy lại:
```bash
pytest -q tests/test_mock_jira.py
# + các test W5 bạn thêm
```

---

## 10. Evidence & PR

Tạo trong `evidence/w5/` (gợi ý):

| File | Nội dung |
|---|---|
| `w5_agent_eval.json` | Kết quả 20 case |
| `w5_tool_traces.json` | Trace tool |
| `w5_walkthrough.md` | Cách chạy (mock :8001, lệnh agent, eval) |
| `w5_pr_description.md` | Copy từ `evidence/weekly_pr_template.md` rồi điền |

PR theo template: Feature **F02** · khái niệm đã học · đã build gì · how to run · results · known failures · demo link · PR link · next action.

Demo 5–10 phút gợi ý:
1. Mock Jira + 1 tool OK / 1 lần 403  
2. Agent chọn đúng tool (AGENT-01)  
3. Phân tích overdue/blocked + tóm tắt  
4. 1 case `authorized: false` bị chặn  
5. Hiện bảng eval 20 case

---

## 11. Checklist trước khi nộp

- [ ] Mock Jira :8001 chạy; `tests/test_mock_jira.py` 3 passed  
- [ ] Đủ 3 tool đúng tên; không có tool ghi  
- [ ] `X-Allowed-Project` từ ngữ cảnh user, không từ câu hỏi  
- [ ] Overdue/blocked tính bằng Python; LLM chỉ tóm tắt  
- [ ] Có tool trace  
- [ ] Eval 20 case; tool selection ≥ 85%  
- [ ] 100% case trái phép bị chặn  
- [ ] Issue key/status không bịa  
- [ ] Không commit `.env` / API key  
- [ ] Không sửa file gold trong `data/evaluation/`  
- [ ] PR + evidence + demo  

---

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp |
|---|---|
| Luôn 403 | Header không khớp project; hoặc quên gửi header |
| Chọn sai tool | Instructions agent mơ hồ; request gold đã ghi rõ tên tool — đọc đúng `request` |
| Accuracy tool thấp | Args sai kiểu (`sprint_id` string thay vì int) |
| Unauth vẫn trả data | Lấy project từ câu hỏi để set header |
| Issue key “ma” | LLM bịa; chưa ràng buộc “chỉ dùng evidence từ tool” |
| Eval không ổn định | Thiếu temperature/seed; hoặc chưa log đúng tool đã gọi |

---

## 13. Việc tuần sau (không làm sớm thành W6)

W6 = kết hợp RAG (W4) + Jira agent (W5) + state machine PM duyệt.  
W5 chỉ cần agent Jira read-only + eval 20 case + trace.

---

**Status:** Đây là guide làm bài. Khi xong từng checkpoint, ghi kết quả vào `evidence/w5/` trước khi mở PR.

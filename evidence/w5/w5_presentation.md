# W5 — Kịch bản present (dễ hiểu) · F02 Jira Agent

**Ai nghe:** mentor / sếp · **~8–10 phút**  
**Chiếu:** `w5_presentation_slides.html` (slide 2 có nhúng `w5_workflow_archify.html`)  
**Chạy demo:** mock Jira `:8001` · Streamlit `:8501` · eval `w5_agent_eval.json`

---

## Câu chuyện một câu (nhớ trước khi vào)

> **Tuần 5:** PM hỏi Jira bằng tiếng tự nhiên → AI **chọn đúng công cụ đọc** → lấy data thật từ mock API → **Python tính quá hạn/block** (không để AI đếm) → AI **chỉ tóm tắt** đúng những gì đã lấy được. Sai quyền project thì **403**, không bịa ticket.

---

## Slide 1 — Kết quả (khoảng 30 giây)

**Lời nói:**

> “Em present **F02 tuần 5**. Tuần 4 là hỏi **tài liệu** (RAG). Tuần 5 là hỏi **Jira** qua agent: tự chọn tool, chỉ đọc, không sửa Jira.
>
> Kết quả eval: **20/20** chọn đúng tool và tham số — target chỉ cần 85%. **3/3** trường hợp hỏi project không được phép đều bị chặn **403**, agent không bịa data. **27** test W5/UI pass. **Không có** tool ghi Jira.”

**Nếu hỏi nhanh W4 vs W5:** “W4 cite document; W5 cite response API + rule Python sprint.”

---

## Slide 2 — Workflow (khoảng 2 phút) · chỉ Archify

**Mở slide:** bật **Live trace** trên sơ đồ bên phải.

### Giới thiệu hai đầu vào

> “Mỗi lần hỏi, hệ thống nhận **hai thứ**: (1) **câu hỏi** của PM, (2) **project em được phép xem** — ALPHA, BETA hay GAMMA. Cái thứ hai **không** lấy từ trong câu hỏi; giống user đăng nhập chỉ thấy một dự án.”

### Vòng Runner (quan trọng — chỉ ô Runner + LLM)

> “Ô **Runner + LLM** không chạy một phát xong. Đây là **vòng lặp tối đa 5 lượt**: AI đọc câu hỏi → có thể **gọi tool** → nhận kết quả → **gọi thêm tool** hoặc **dừng** và viết câu trả lời. Eval của em thường **một tool một câu**, nhưng SDK vẫn là loop.”

### Đi theo mũi tên trên sơ đồ

| Chỉ vào | Nói ngắn |
|--------|----------|
| `run_jira_agent` | “Xóa trace cũ, **lưu project được phép** — chưa gọi Jira.” |
| `mỗi turn · tool call` | “AI chọn 1 trong 3 tool + tham số.” |
| `GET + header` | “**Lúc này mới** gửi HTTP kèm header quyền.” |
| `200 JSON` | “Đọc thành công từ mock.” |
| `sau 200 · sprint` → `sprint → loop` | “**Chỉ** câu hỏi sprint: Python tính overdue/block ngày **18/11/2026**, rồi quay lại AI.” |
| `200 → vòng loop` | “Hai tool kia: xong là về AI, có thể hỏi tiếp hoặc trả lời.” |
| `403 unauth` | “**Không đủ quyền** project — không phải lỗi mạng chung.” |
| Card hồng | “403 xong AI giải thích, **không** tính sprint health.” |
| `đủ info · final_output` | “AI viết câu trả lời cuối, chỉ dựa data tool.” |

### Một câu chốt workflow

> “**Quyền lưu trước, header gắn khi gọi tool, mock kiểm tra, sprint tính bằng Python, AI chỉ diễn đạt.**”

---

## Slide 3 — Ba tool & sprint health (khoảng 1 phút)

**Lời nói:**

> “AI chỉ được **ba cách đọc** Jira:
>
> 1. **Tổng quan dự án** — đếm bao nhiêu issue.  
> 2. **Cả sprint** — list issue + **sprint health** (Python gắn sẵn overdue/block).  
> 3. **Một ticket** — ví dụ GAMMA-103, xem blocker.
>
> **Overdue** = quá hạn so với ngày cố định và chưa Done. **Blocked** = có field blocker.  
> Ví dụ **BETA sprint 12**: 10 issue, **4 overdue**, **2 blocked** — AI **không** tự đếm lại.”

---

## Slide 4 — Demo (khoảng 4 phút)

**Trước khi demo:** mock Jira chạy; Streamlit mode **Live** (có `.env`).

| # | Làm gì | Nói gì |
|---|--------|--------|
| 1 **Sprint Health** | Allowed **BETA**, chạy scenario | “AI gọi đúng tool sprint. Số overdue/block khớp Python, không phải AI bịa.” |
| 2 **Unauthorized** | Allowed **ALPHA**, hỏi **BETA** | “Trace **403 unauth**. Agent nói không có quyền, không list ticket BETA.” |
| 3 Issue *(nếu còn giờ)* | GAMMA-103 | “Một issue, một tool — grounded field blocker.” |
| 4 API Failure *(tuỳ chọn)* | Transport error | “Mất mạng ≠ 403; chat báo lỗi tự nhiên, không bịa sprint.” |

**Hết giờ:** chỉ demo **1 + 2**.

---

## Slide 5 — Eval & nộp (khoảng 1 phút)

**Lời nói:**

> “Em chạy `evaluate_w5_agent.py` trên **20 case** gold: **100%** đúng tool/args, **3/3** unauth blocked. File `w5_agent_eval.json` và `w5_tool_traces.jsonl` trong evidence. pytest W5/UI **27 passed**. Đây là bằng chứng pass gate tuần 5.”

---

## Lịch 8–10 phút (tóm tắt)

| Thời gian | Việc |
|-----------|------|
| 0:00–0:30 | Slide 1 — kết quả |
| 0:30–2:30 | Slide 2 — workflow + Archify |
| 2:30–6:30 | Slide 4 — demo |
| 6:30–7:30 | Slide 3 hoặc 5 — tool / eval (linh hoạt) |
| 7:30–8:30 | Hạn chế + W6 |
| 8:30+ | Q&A |

---

## Mentor hỏi — trả lời ngắn

**Sao không để AI tính overdue?**  
→ Bài yêu cầu **cố định, test được**. Python tính; AI chỉ đọc list.

**403 là gì?**  
→ Mock nói **sai quyền project**, không phải “API fail” nói chung. 404 = không thấy ticket. Mạng lỗi = ConnectError.

**Loop 5 turn là gì?**  
→ Code `max_turns=5` (trần). Eval 20 case em thường **1 tool, ~2 lượt LLM** / câu — đủ chọn tool rồi trả lời.

**Streamlit khác gì eval?**  
→ Cùng lõi `run_jira_agent`; UI để demo, eval để chấm điểm.

**Tuần sau?**  
→ W6: ghép RAG + Jira + PM duyệt; W7: auth thật.

---

## Checklist trước khi present

- [ ] Mock `:8001` chạy
- [ ] `.env` nếu demo Live
- [ ] `w5_agent_eval.json` mới nhất trong evidence
- [ ] Thử Sprint Health + Unauthorized một lần
- [ ] Mở slide 2 — iframe Archify load được (hoặc `python -m http.server` trong `evidence/w5`)

---

## File tham khảo

| File | Dùng khi |
|------|----------|
| `w5_presentation_slides.html` | Chiếu |
| `w5_workflow_archify.html` | Workflow chi tiết |
| `w5_slides_draft.md` | Bản markdown phụ |
| `UI_README.md` | Hướng dẫn UI |
| `w5_agent_eval.json` / `w5_tool_traces.jsonl` | Chứng cứ |
| `w5_pr_description.md` / `w5_walkthrough.md` | Nộp PR + how to run |
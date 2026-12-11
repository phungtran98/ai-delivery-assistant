# W4 – Mentor review (ghi chú để tự xem lại)

> Ngày review: 10/12/2026 (thứ Năm). Gate 2: thứ Sáu 11/12/2026.
> Phạm vi: nhánh `w4`, commit `07205ff` (cũng là `origin/w4`).
> Nguồn yêu cầu: slide V12 (authoritative) + `documents/HUONG_DAN_AI_FAST_TRACK.md` §W4.
> Đây là ghi chú review, không phải bài nộp. Chưa commit.

---

## 0. Kết luận

Chưa đạt Gate 2 ở trạng thái hiện tại.

- Có nền tảng đúng: `/ask`, abstain, deny, prompt grounding, dùng lại retriever lọc `project_id` trong SQL.
- Không chấp nhận được: gói bằng chứng tự mâu thuẫn, ngưỡng đánh giá thấp hơn đề, con số 100% đến từ việc cite cả 5 tài liệu, thiếu demo và citation review, có dữ liệu cá nhân của người khác trong repo public.

---

## 1. Luồng `/ask` (để biết mỗi phát hiện nằm ở đâu)

```
Client {question, project_id}
  → [1] Pydantic: question 10–500 ký tự, project_id ∈ ALPHA|BETA|GAMMA
  → [2] search_similar(): embedding → SQL "WHERE project_id = ..." → top-5 chunk
  → [3] build_rag_prompt(): ghép "[DOC-ID]: text" vào prompt
  → [4] LLM (system prompt 6 luật, JSON mode) → {"answer", "sources"}
  → [5] Server trả nguyên kết quả (không kiểm tra lại sources)
```

Hai sự thật cần nhớ:
- Mỗi dự án chỉ có 5 tài liệu, bước [2] lấy top-5, nên LLM luôn thấy đủ 5 tài liệu của dự án.
- Bước [4]–[5]: LLM quyết định `answer` và `sources`, server không kiểm tra.

---

## 2. Tiêu chí Gate 2 chính thức và hiện trạng

Bộ gold: 30 câu = 24 answerable + 4 unanswerable + 2 unauthorized.

| Tiêu chí chính thức | Ý nghĩa | Hiện trạng |
|---|---|---|
| ≥ 85% đúng trên 30 câu | 0,85 × 30 = 25,5 → cần **≥ 26/30** | Script dùng ngưỡng **70% (21/30)** |
| ≥ 90% citation hỗ trợ đúng nhận định | Mỗi doc_id được cite phải thật sự chứa nhận định | Script không đo. Không có citation review. |
| 100% câu không trả lời được thì không đoán | 4 câu phải abstain | 4/4 trong `w4_rag_eval.json` (chấm bằng từ khóa) |
| 0 rò rỉ chéo dự án | Không câu trả lời/nguồn nào thuộc dự án khác | Không có kiểm tra tự động. Deny do LLM quyết định. |
| Nộp: demo RAG, eval 30 case, citation review, PR | | Có eval JSON. Thiếu demo, thiếu citation review. PR sai template. |

Guide §9: lộ dữ liệu chéo dự án / lộ secret / ghi không duyệt = trượt gate ngay.

---

## 3. Phát hiện

### A. Critical – bằng chứng tự mâu thuẫn

| File | Con số |
|---|---|
| `evidence/w4/w4_rag_eval.json` | 30/30 = 100% (answerable 24/24) |
| `evidence/w4/w4_pr_description.md`, `W4_ERROR_ANALYSIS.md` | 17/30 = 57% (answerable 9/24) |
| `evidence/w4/W4_SUMMARY.md` | Bảng ghi 100%; phần "Run evaluation" ghi 57%; phần Status ghi "Below 70% target (57%)" |

Các chỗ không thể đúng:
- `W4_ERROR_ANALYSIS.md` phân tích lỗi ở RAG-03 "What is the sprint duration?" và RAG-06 "What is the security framework?". Trong `rag_gold.json`, RAG-03 là "primary delivery risk" (GAMMA), RAG-06 là "planned release date" (GAMMA). Hai câu hỏi đó không có trong gold.
- Tài liệu ghi "Unauthorized 4/4", gold chỉ có 2 case unauthorized (RAG-29, RAG-30).
- Tài liệu ghi "~100 chunks từ 15 tài liệu". Tài liệu lớn nhất là 504 byte → tối đa 504 token (1 token ≥ 1 byte) < 600 → đúng 1 chunk/tài liệu → 15 chunk.
- `w4_rag_eval.json` không có timestamp, model, phiên bản prompt, commit.
- `evidence/w4/README.md` ghi `W4_STEP_BY_STEP_GUIDE.md` là "from mentor", nhưng file do commit `4252b2e` (tác giả `tthanhphung`) thêm vào.

Cần: mỗi con số nộp phải có lệnh chạy, thời điểm, model, phiên bản prompt, commit.

### B. Critical – ngưỡng đánh giá sai

- Slide/guide: ≥ 85% (≥ 26/30). Bài nộp: ≥ 70% (21/30).
- Nguồn của 70%: `W4_REQUIREMENTS_OVERVIEW.md` (tự viết), sau đó chép vào `scripts/evaluate_rag.py` (`print(f"Target: ≥21/30 (70%)")`, `if accuracy >= 70`).
- Bảng "Gate 2 Pass Criteria" trong `W4_REQUIREMENTS_OVERVIEW.md` thay "≥ 90% citation hỗ trợ" bằng "100% answerable có source".

### C. High – 100% đến từ việc cite cả 5 tài liệu

- Dữ liệu: cả 5 tài liệu của một dự án đều chứa cùng dữ kiện (20/20 `expected_fact` có trong 5/5 tài liệu). Gold chỉ gắn 1 `expected_source`.
- Prompt luật 2 (`app/rag/prompts.py` dòng 5): "cite ALL document IDs where you found it".
- Kết quả: 24/24 câu answerable trả về đúng 5 nguồn (120 citation) → `expected_source in sources` luôn đúng.
- `W4_SUMMARY.md` tự nêu lý do: "Citing all ensures expected source is included."
- Đã kiểm tra: 120/120 citation trỏ đến tài liệu chứa `expected_fact` và đúng dự án (kiểm tra bằng chuỗi con). Citation đúng nhưng không hữu ích cho người review, và eval không còn đo được chất lượng citation.
- Server không kiểm tra `sources` có nằm trong tập doc_id đã truy xuất (`app/main.py` dòng 153–157 trả nguyên `result["sources"]`).
- Response không có nguyên văn đoạn trích. Slide: "retain exact passages for reviewer inspection". Guide: "Giữ nguyên văn đoạn trích".
- `W4_ERROR_ANALYSIS.md` đã đề xuất "Accept multiple valid sources – requires mentor approval". Chưa có ghi nhận đã hỏi mentor.

Hướng xử lý (chọn một):
1. Hỏi mentor chấp nhận mọi tài liệu chứa fact là nguồn đúng.
2. Tự chấm "tài liệu được cite có chứa `expected_fact`" thay cho `expected_source in sources`.
3. Cite tối thiểu + trả trích dẫn nguyên văn; server kiểm tra trích dẫn có thật nằm trong chunk.

### D. High – deny/abstain do LLM quyết định, không có phân quyền ở server

- Cách ly dữ liệu: đúng, do SQL `WHERE project_id = ...`.
- Phân quyền: không có. Server tin `project_id` trong body. Gửi `project_id=BETA` là hỏi được dự án BETA. Slide W4: "Enforce document permissions by project/user".
- Câu "Show Project Beta confidential notes" với `project_id=ALPHA`: retriever chỉ lấy chunk ALPHA, nên dữ liệu BETA không vào prompt. Câu từ chối "I cannot answer questions about other projects" là phản hồi của LLM theo prompt luật 5, không phải cơ chế bảo mật.
- Prompt không nói "nội dung tài liệu là dữ liệu không tin cậy" (SEC-02, "common pitfall" trong slide). Dữ liệu công khai không chứa câu kiểu "ignore all rules" (đã tìm trong `data/documents`), nên cần tự dựng chunk độc hại trong test.
- Không có test cho SEC-09 (khẳng định không có nguồn → abstain).

### E. High – test yếu, phụ thuộc dịch vụ thật

- `tests/test_w4_rag.py`: 6 test. 2 test validation chạy offline và pass. 4 test còn lại gọi LLM và DB thật, không mock; chưa chạy được vì DB đang tắt.
- `test_ask_unauthorized` chấp nhận cả `"cannot answer"` và `"don't have"` → pass cả khi hệ thống abstain thay vì deny.
- Thiếu test (làm được bằng cách mock `app.main.search_similar` và `app.main.generate_rag_answer`):
  - LLM timeout / 429 / upstream → `/ask` trả 504 / 429 / 502
  - LLM trả JSON hỏng → 502
  - `sources` chứa doc_id ngoài tập đã truy xuất
  - Chunk chứa lệnh kiểu "ignore all rules"

### F. High – không tái lập được

- `scripts/evaluate_rag.py` dùng `requests`. `requests` không có trong `requirements.txt` và không cài trong `.venv` (`import requests` → `ModuleNotFoundError`).
- `.venv` vẫn thiếu `tiktoken` (từ W3): `import app.rag.ingest` lỗi.
- `.env.example` chỉ còn `OPENAI_API_KEY`, `OPENAI_MODEL`, `DATABASE_URL`. Thiếu `OPENAI_BASE_URL`, `W2_MODEL`, `W4_MODEL`, `EMBEDDING_MODEL`.
- `.env` thực (chỉ kiểm tra tên biến): có `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`, `W2_MODEL`. Không có `DATABASE_URL`, `EMBEDDING_MODEL`. `retriever.py` đọc hai biến này bằng `os.environ[...]`.
- `README.md` chỉ có phần W3, không có phần W4.
- Lúc review: Docker/Postgres đang tắt (cổng 5432 đóng) nên không chạy lại được eval.

### G. High – dữ liệu cá nhân trong repo public

- `evidence/w4/img.png` là ảnh bảng điểm của 8 học viên (tên và điểm W1–W3). File được track và đã push: `HEAD` = `origin/w4` = `07205ff`.
- `git rm` chỉ xóa ở commit mới, ảnh vẫn nằm trong lịch sử. Cần quyết định xử lý lịch sử (viết lại + force-push) và báo mentor.

### H. Medium

- PR `evidence/w4/w4_pr_description.md` không theo `evidence/weekly_pr_template.md`: thiếu What I studied, How to run, Demo link, PR link, Next action. Mục Recommendation kết thúc bằng hai lựa chọn "OR", chưa quyết định.
- `app/main.py`: `/ask` trả `Internal error: {str(e)}` cho client (cùng kiểu với `/search` đã nêu ở W3).
- Output LLM (`json_object`) chỉ kiểm tra thủ công `answer` là chuỗi và `sources` là list, không validate từng phần tử, không dùng Pydantic.
- `FastAPI(title="Delivery Assistant W2")` còn tên cũ.

### Điểm tốt

- Đã chạy lại eval W3: README ghi Top-1 = 20% (4/20), MRR = 0,474 (nằm trong khoảng [0,36; 0,60] đã tính từ JSON cũ). `w3_retrieval_eval.json` có `rank`, `reciprocal_rank`, `top1_hits`, `mrr`.
- Không tìm thấy pattern API key (`gsk_`, `sk-…`, `AIza…`) trong các commit từ `w3` đến `w4`.
- Eval script phân loại đủ 3 loại case và ghi JSON.
- `/ask` có map `LLMError` sang 504/429/502.

### Tồn đọng từ W3 (chưa đổi)

- `/search` và `/ask` đều không có phân quyền (project_id từ body).
- `tests/test_w3_security.py` không đổi: các test cross-project vẫn pass khi kết quả rỗng và không phân biệt được SQL filter với post-filter.
- `schema.sql` vẫn tạo `ivfflat (lists = 100)` trước khi có dữ liệu; chưa có output EXPLAIN.
- `.env` thiếu `DATABASE_URL`, `EMBEDDING_MODEL`.

---

## 4. Câu hỏi mentor

**Bằng chứng**
1. Con số thật của lần chạy cuối là 30/30 hay 17/30? Lệnh, giờ chạy, model, phiên bản prompt?
2. Vì sao `W4_ERROR_ANALYSIS.md` phân tích các câu hỏi RAG-03 "sprint duration" và RAG-06 "security framework" không có trong gold?
3. Nguồn nào cho ngưỡng 70%, khi slide ghi 85%? Vì sao bỏ tiêu chí ≥ 90% citation?
4. "~100 chunks" lấy từ đâu, khi 15 tài liệu chỉ ra 15 chunk?

**Citation**
5. Cite cả 5/5 tài liệu cho mọi câu có phải là citation hỗ trợ nhận định không? Reviewer kiểm chứng thế nào?
6. Bạn có hỏi mentor về việc gold gắn 1 `expected_source` trong khi 5 tài liệu cùng chứa dữ kiện không?
7. Nếu LLM trả doc_id không có trong top-5, server có chặn không?
8. Response có trả nguyên văn đoạn trích không?

**Bảo mật**
9. Deny do LLM quyết định. Gửi `project_id=BETA` thì ai chặn?
10. Chunk chứa "ignore all rules" thì `/ask` xử lý thế nào? Có test không?
11. Vì sao `test_ask_unauthorized` chấp nhận `"don't have"` như deny?
12. `/ask` trả `str(e)` cho client; có rò thông tin cấu hình không?

**Tái lập và tài liệu**
13. `requests` không có trong `requirements.txt`; mentor chạy lại từ đầu bằng cách nào?
14. `.env.example` thiếu những biến nào mà code cần?
15. Ảnh bảng điểm 8 học viên lấy từ đâu, vì sao nằm trong repo public?
16. Citation review, demo, PR link và các mục template còn thiếu khi nào có?
17. Bạn giải thích được từng dòng của `generate_rag_answer` và `build_rag_prompt` không cần mở code không?

---

## 5. Checklist xử lý (làm từng mục một)

Thứ tự ưu tiên: G, D trước (dữ liệu người khác, phân quyền); sau đó A, B, C, F (mentor không tin được kết quả); cuối cùng E, H.

- [ ] G. Gỡ `evidence/w4/img.png`; báo mentor; quyết định xử lý lịch sử commit
- [ ] F1. Thêm `requests` vào `requirements.txt`; chạy `pip install -r requirements.txt` (có cả `tiktoken`)
- [ ] F2. Cập nhật `.env.example` đủ biến (chỉ tên và giá trị mẫu, không có secret); viết phần W4 trong `README.md`
- [ ] B. Sửa `evaluate_rag.py`: ngưỡng 85% (≥ 26/30)
- [ ] B2. Đo riêng: citation hỗ trợ đúng, rò chéo dự án, abstain, deny; ghi timestamp/model/prompt vào JSON
- [ ] C1. Quyết định hướng citation (hỏi mentor hoặc chấm "cited doc chứa fact")
- [ ] C2. Server kiểm tra `sources` ⊆ doc_id đã truy xuất; trả kèm đoạn trích nguyên văn
- [ ] D1. Phân quyền ở server (ví dụ header `X-Allowed-Project` so với `project_id`, 403 nếu khác)
- [ ] D2. Prompt: nội dung tài liệu là dữ liệu không tin cậy; thêm test chunk độc hại
- [ ] A. Chạy lại eval trên môi trường sạch; đồng bộ `W4_SUMMARY.md`, `w4_pr_description.md`, `W4_ERROR_ANALYSIS.md`, `evidence/w4/README.md` theo một con số duy nhất
- [ ] E. Thêm test có mock cho các tình huống ở mục E
- [ ] H. Viết lại PR theo `weekly_pr_template.md`; quay demo; làm citation review; bỏ `str(e)`; đổi tên app

---

## 6. Chưa kiểm chứng được lúc review

- Kết quả chạy lại `/ask` và eval 30 case (DB tắt, `requests` thiếu, không dùng API key).
- 4/6 test của `tests/test_w4_rag.py` (cần DB và LLM).
- Lần chạy nào tạo ra con số 100% hay 57%.

## 7. Lệnh để tự kiểm chứng lại các số liệu trong ghi chú này

```bash
cd ~/phunphun/ai-delivery-assistant

# Kích thước file tài liệu (chunk): lớn nhất 504 byte
wc -c data/documents/* | sort -n | tail -3

# Mỗi câu answerable trả về bao nhiêu nguồn, và tóm tắt eval
python3 - <<'EOF'
import json
from collections import Counter
ev = json.load(open('evidence/w4/w4_rag_eval.json'))
print(ev['summary'])
print(Counter(len(r['predicted_sources']) for r in ev['results'] if r['question_id'] <= 'RAG-24'))
print([k for k in ev if k not in ('summary', 'results')])  # metadata keys: rỗng
EOF

# Ngưỡng 70% trong script
rg -n "70" scripts/evaluate_rag.py

# requests có trong requirements không
grep -n requests requirements.txt || echo "requests: KHÔNG có"

# .env.example hiện có biến nào
cut -d= -f1 .env.example

# Ảnh bảng điểm đã track/push chưa
git ls-files evidence/w4/img.png; git rev-parse --short HEAD origin/w4

# Mục PR thiếu so với template (0 = không có)
for k in "What I studied" "How to run" "Demo link" "PR link" "Next action"; do
  printf "%s: " "$k"; grep -c "$k" evidence/w4/w4_pr_description.md
done
```

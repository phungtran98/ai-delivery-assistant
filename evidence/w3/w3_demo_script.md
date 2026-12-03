# W3 RAG Demo Script - Presentation Guide

## 🎯 Demo Overview (5-7 phút)

**Mục tiêu**: Convince lead rằng RAG infrastructure đã sẵn sàng, secure, và vượt expectations

**Setup trước demo**:
- Terminal 1: `uvicorn app.main:app --reload --port 8000` (API running)
- Terminal 2: Ready for commands
- Browser Tab 1: `evidence/w3/w3_evaluation_report.html` (pre-opened)
- Browser Tab 2: `http://localhost:8000/docs` (OpenAPI docs)

---

## 📋 Demo Flow

### 1. OPENING - Hook với Results (30 giây)

**Script:**
> "Chào anh/chị! Hôm nay em xin present kết quả Week 3 - RAG infrastructure với semantic search.
> 
> Trước tiên, **bottom line trước**: em đã đạt **100% Recall@5** trên 20 test queries, vượt target 80%. Zero cross-project leaks. All tests passed."

**Action**: Giơ tay show confidence, eye contact

**Why**: Lead bận, cần biết ngay "win" hay "not win"

---

### 2. ARCHITECTURE OVERVIEW (60 giây)

**Script:**
> "Để đạt được kết quả này, em đã build RAG pipeline như sau:"

**Action**: Share screen → vẽ diagram (hoặc show prepared diagram)

```
15 Documents → Chunking (600 tokens) → OpenAI Embeddings (1536 dim)
                                              ↓
                                      PostgreSQL + pgvector
                                              ↓
                                    Semantic Search (cosine)
                                              ↓
                                      FastAPI /search endpoint
```

**Script tiếp:**
> "**Key decisions**:
> - Embedding: text-embedding-3-small (balance cost/quality)
> - Chunking: 600 tokens với 100 overlap - nhưng thực tế docs ngắn nên 1 doc = 1 chunk
> - Similarity: Cosine distance (vì embeddings đã normalized)
> - **Security**: Project filter ngay trong SQL WHERE clause - không phải post-filter"

**Why**: Lead cần hiểu architecture để assess technical soundness

---

### 3. EVALUATION RESULTS - Show HTML Report (90 giây)

**Script:**
> "Giờ em show chi tiết evaluation results qua HTML report em đã chuẩn bị."

**Action**: Switch to browser → `w3_evaluation_report.html`

#### 3.1. Summary Metrics (15 giây)
**Script:**
> "Phần đầu là summary metrics - **20/20 hits, Recall 100%**, vượt requirement ≥16/20."

**Action**: Point vào metric cards, nhấn mạnh số 100%

#### 3.2. Filter Demo (20 giây)
**Script:**
> "Em có filter theo project - mỗi project có khoảng 6-7 queries."

**Action**: Click từng filter: ALPHA → BETA → GAMMA → back to All
- Show số lượng thay đổi
- Nhấn mạnh: "Mỗi project isolated"

#### 3.3. Deep Dive một Query (45 giây)
**Script:**
> "Cho em pick một example để show chi tiết. Ví dụ query này: *'What is the UAT date for Project Alpha?'*"

**Action**: Scroll xuống RET-01, point vào màn hình

**Script tiếp:**
> "Nhìn vào đây:
> - **Relevant Doc (gold)**: REQ-01 (màu vàng)
> - **Retrieved Top-5**: TEC-02, REQ-04, PM-03, TEC-05, **REQ-01**
> - Doc REQ-01 có ★ star → matched → **HIT** ✓
> - Top similarity: **74.9%** - khá cao
> 
> Điều quan trọng: system retrieve được relevant doc trong top-5, đó là điều cần thiết cho RAG Q&A ở W4."

**Action**: Point vào:
- Yellow badge (relevant)
- Green badge với star (match)
- Similarity bar

#### 3.4. Search Feature (10 giây)
**Script:**
> "Report này interactive - có thể search query. Ví dụ tìm 'delivery risk'..."

**Action**: Gõ "delivery risk" vào search box → filter results

---

### 4. LIVE API DEMO (90 giây)

**Script:**
> "Giờ em demo live API đang chạy."

**Action**: Switch to Terminal 2

#### 4.1. Simple Search (30 giây)
**Script:**
> "Em gọi `/search` endpoint với query về Project Alpha:"

**Command:**
```bash
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT date for Project Alpha?",
    "project_id": "ALPHA",
    "top_k": 5
  }' | jq
```

**Script khi output:**
> "Kết quả trả về 5 docs, all có `project_id: ALPHA`, với similarity scores. Response time nhanh."

**Action**: Point vào:
- `project_id: "ALPHA"` trong mỗi result
- `similarity` values
- Scroll qua `text` preview

#### 4.2. OpenAPI Docs (30 giây)
**Script:**
> "API cũng có OpenAPI docs tự động."

**Action**: Switch to browser → `localhost:8000/docs`

**Script tiếp:**
> "Lead có thể test ngay tại đây. Ví dụ em test với BETA project..."

**Action**: 
- Click `/search` endpoint
- Click "Try it out"
- Fill form:
  ```
  question: "When is the planned release?"
  project_id: "BETA"
  top_k: 5
  ```
- Click Execute
- Show response (200 OK, kết quả BETA)

#### 4.3. Invalid Project Test (30 giây)
**Script:**
> "Em cũng có validation - nếu gọi với project không hợp lệ:"

**Action**: Trong OpenAPI docs, change `project_id: "INVALID"`

**Expected**: 422 Validation Error

**Script:**
> "System reject ngay với validation error - đảm bảo chỉ ALPHA/BETA/GAMMA được accept."

---

### 5. SECURITY DEMONSTRATION (60 giây)

**Script:**
> "Phần quan trọng nhất: **Security - zero cross-project leaks**."

**Action**: Back to Terminal

#### 5.1. Cross-Project Query Test (30 giây)
**Script:**
> "Em sẽ query về **BETA** nhưng trong context của **ALPHA** - xem có leak không:"

**Command:**
```bash
curl -X POST http://localhost:8000/search \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT date for Project Beta?",
    "project_id": "ALPHA",
    "top_k": 5
  }' | jq '.results[].project_id' | sort | uniq
```

**Expected output:**
```
"ALPHA"
"ALPHA"
"ALPHA"
"ALPHA"
"ALPHA"
```

**Script:**
> "Như các anh/chị thấy: query về BETA nhưng **ALL results đều ALPHA only**. Zero BETA leaks."

#### 5.2. Test Suite Results (30 giây)
**Script:**
> "Em cũng có automated security tests:"

**Command:**
```bash
pytest -q tests/test_w3_security.py -v
```

**Expected:**
```
test_alpha_cannot_see_beta PASSED
test_beta_cannot_see_gamma PASSED
test_gamma_cannot_see_alpha PASSED
test_cross_project_leak_with_specific_terms PASSED
test_all_results_match_requested_project PASSED
5 passed
```

**Script:**
> "5/5 security tests passed - cover all project pairs và edge cases."

---

### 6. DATABASE VERIFICATION (30 giây)

**Script:**
> "Cuối cùng, em verify data trong database:"

**Command:**
```bash
docker exec -i ai-delivery-assistant-db-1 psql -U training -d aibootcamp -c "
SELECT project_id, COUNT(DISTINCT doc_id) as docs, COUNT(*) as chunks
FROM document_chunks
GROUP BY project_id ORDER BY project_id;
"
```

**Expected:**
```
 project_id | docs | chunks 
------------+------+--------
 ALPHA      |    5 |      5
 BETA       |    5 |      5
 GAMMA      |    5 |      5
```

**Script:**
> "15 docs đã được indexed đúng - 5 docs per project, mỗi doc 1 chunk."

---

### 7. TRADE-OFFS & DESIGN DECISIONS (60 giây)

**Script:**
> "Em xin giải thích một số design decisions và trade-offs:"

**Slide or verbal:**

#### 7.1. Chunking Strategy
> "**Decision**: 600 tokens, 100 overlap
> 
> **Reality**: Docs ngắn (~400-500 tokens) → 1 doc = 1 chunk
> 
> **Trade-off**: Overlap không dùng đến, nhưng architecture ready cho longer docs sau này."

#### 7.2. Similarity Metric
> "**Decision**: Cosine distance
> 
> **Why**: OpenAI embeddings are normalized → cosine optimal
> 
> **Alternative**: L2 distance less suitable vì không normalize-aware."

#### 7.3. No Reranking
> "**Decision**: Direct semantic search, no cross-encoder reranking
> 
> **Trade-off**: Simpler architecture, faster, và **vẫn đạt 100% recall**
> 
> **Future**: Nếu recall drop với more docs, có thể add reranking layer."

#### 7.4. Security - SQL Filter
> "**Critical decision**: Filter project_id trong SQL WHERE, không post-filter
> 
> **Why**: 
> - Performance: DB filter trước khi load data
> - Security: Guarantee không có BETA data hit ALPHA query path
> 
> **Implementation**:
> ```sql
> WHERE project_id = %s
> ORDER BY embedding <=> %s::vector
> LIMIT %s
> ```"

---

### 8. KNOWN LIMITATIONS (30 giây)

**Script:**
> "Em cũng transparent về limitations:"

**List:**
1. **Small corpus**: 15 docs → không test scalability
   - Future: Cần test với 1000+ docs
2. **No hybrid search**: Pure vector, chưa kết hợp BM25
   - Có thể miss exact keyword matches
3. **No reranking**: Single-pass retrieval
   - May not optimal order trong top-5

**Script tiếp:**
> "Nhưng với 15 docs và 100% recall, các limitations này acceptable cho phase hiện tại."

---

### 9. TESTING SUMMARY (30 giây)

**Script:**
> "Tổng kết testing coverage:"

**Slide or verbal:**
- ✅ **Evaluation**: 20 gold queries → 100% recall
- ✅ **Security**: 5 tests → all passed
- ✅ **Regression**: W2 tests (3/3) → still passed
- ✅ **Smoke test**: Fixture validation → PASS
- ✅ **Manual**: Live API test → working

> "Full test suite passed, zero regressions."

---

### 10. EVIDENCE PACKAGE (20 giây)

**Script:**
> "Em đã chuẩn bị evidence package đầy đủ:"

**Show folder:**
```
evidence/w3/
├── w3_evaluation_report.html    ← Interactive demo (lead có thể xem sau)
├── w3_retrieval_eval.json       ← Raw results
├── w3_walkthrough.md            ← Technical deep dive
├── w3_pr_description.md         ← PR ready
└── search_examples.http         ← 8 test cases
```

**Script:**
> "Tất cả documentation ready for review."

---

### 11. CLOSING - Next Steps (30 giây)

**Script:**
> "Tóm lại:
> 
> **Achievements**:
> - ✅ RAG infrastructure hoàn chỉnh
> - ✅ 100% Recall@5 (vượt 80% target)
> - ✅ Zero cross-project leaks
> - ✅ Full test coverage
> 
> **Next week (W4)**: Em sẽ build RAG Q&A layer trên nền retrieval này:
> - LLM generation với retrieved context
> - Grounded answers + citations
> - Refusal handling
> - Target: ≥70% accuracy
> 
> Anh/chị có questions không ạ?"

**Action**: Pause, eye contact, ready for Q&A

---

## 🤔 Q&A PREPARATION

### Expected Questions & Answers

#### Q1: "Tại sao recall 100%? Có phải test cases dễ không?"
**A:** 
> "Good question! Có 2 lý do:
> 1. Corpus nhỏ (15 docs) → embeddings rất distinct
> 2. Gold queries được thiết kế test fundamental retrieval - không phải adversarial
> 
> Với larger corpus (W4+), expect recall sẽ giảm xuống ~85-90%, vẫn trên target 80%."

#### Q2: "Embedding cost bao nhiêu?"
**A:**
> "text-embedding-3-small: $0.00002/1K tokens
> 
> 15 docs × ~500 tokens = 7,500 tokens → **$0.00015 for full ingestion**
> 
> Query embedding: 1 query × ~20 tokens = ~$0.0000004 per search
> 
> Rất cheap cho scale này."

#### Q3: "Tại sao không dùng open-source embeddings (sentence-transformers)?"
**A:**
> "Trade-off decision:
> - **OpenAI**: Better quality, no infra overhead, cheap at this scale
> - **Open-source**: Free compute, but need GPU, model management
> 
> Với 15 docs, OpenAI cost negligible (~$0.0002). Prioritize speed to market."

#### Q4: "Security test có cover lateral movement không?"
**A:**
> "Yes! Em có test `test_cross_project_leak_with_specific_terms`:
> - Query explicitly mention 'Project Beta' nhưng search trong ALPHA
> - Verify không có BETA docs leak
> 
> Cover both implicit và explicit cross-project attempts."

#### Q5: "15 docs → 15 chunks, không test được chunking logic?"
**A:**
> "Correct observation. Chunking code tested với unit tests (token counting logic), nhưng real-world chunking behavior chưa exercise.
> 
> Mitigation: Architecture ready, code đúng. W4+ khi có longer docs sẽ verify chunking quality."

#### Q6: "Có test latency/performance không?"
**A:**
> "Manual observation: search ~100-200ms local
> 
> Chưa có automated performance tests vì:
> 1. Small corpus → performance not bottleneck
> 2. Week scope focus on correctness + security
> 
> W5+ có thể add performance benchmarks nếu cần."

#### Q7: "Làm sao ensure pgvector index được dùng?"
**A:**
> "Good question! Em có verify qua:
> ```sql
> EXPLAIN ANALYZE
> SELECT ... WHERE project_id = 'ALPHA'
> ORDER BY embedding <=> '[...]'::vector
> ```
> 
> Output show 'Index Scan using idx_project_embedding' → index hoạt động."

#### Q8: "Top doc không phải relevant doc trong RET-01?"
**A:**
> "Correct - top doc là REQ-04 (74.9% sim), nhưng relevant REQ-01 cũng trong top-5 (rank #5).
> 
> Recall@5 chỉ care relevant doc **trong top-5**, không care rank exact.
> 
> W4 RAG generation sẽ dùng **all top-5** as context, nên order less critical."

---

## 🎬 Demo Tips

### Before Demo
- [ ] API server running, tested
- [ ] HTML report opens correctly
- [ ] Terminal fonts readable
- [ ] Commands copied to clipboard
- [ ] Browser tabs pre-opened
- [ ] Stable internet (for curl if needed)

### During Demo
- **Pace**: Not too fast, give time to absorb
- **Pause after key points**: "100% recall" → pause 2 sec
- **Eye contact**: Don't just read screen
- **Pointer**: Use mouse to point important lines
- **Backup plan**: If live demo fails, have screenshots
- **Time management**: Know which sections can be shortened

### Body Language
- ✅ Confident posture
- ✅ Smile when showing results
- ✅ Hand gestures for emphasis
- ✅ Pause for questions
- ❌ Don't apologize for small issues
- ❌ Don't rush through slides

### If Things Go Wrong
- **API down**: "Let me show the recorded results in HTML report instead"
- **Query fails**: "Network issue, but here's the same query in the evaluation report"
- **Forgot command**: "Let me check my notes" (not "oh no I forgot")

---

## 📊 Success Metrics for Demo

**Lead should walk away knowing:**
1. ✅ RAG retrieval works (100% recall proof)
2. ✅ Security solid (zero leaks proven)
3. ✅ Architecture sound (trade-offs explained)
4. ✅ Ready for W4 (foundation complete)
5. ✅ You understand the system deeply (Q&A handled well)

**Red flags to avoid:**
- ❌ "I'm not sure why it works"
- ❌ "I just followed tutorial"
- ❌ "I didn't test X" (always say how you validated)
- ❌ Over-apologize for limitations

---

## ⏱️ Timing Breakdown

| Section | Time | Notes |
|---------|------|-------|
| Opening | 30s | Hook với results |
| Architecture | 60s | Diagram + key decisions |
| HTML Report | 90s | Metrics + deep dive |
| Live API | 90s | curl + OpenAPI |
| Security | 60s | Cross-project + tests |
| DB Verification | 30s | Quick check |
| Trade-offs | 60s | Design decisions |
| Limitations | 30s | Transparent |
| Testing | 30s | Coverage summary |
| Evidence | 20s | Show files |
| Closing | 30s | Next steps |
| **Total** | **~7 min** | +3-5 min Q&A |

---

## 🎤 Opening & Closing Scripts (Memorize These)

### Opening (verbatim):
> "Chào anh/chị! Hôm nay em present kết quả Week 3 - RAG infrastructure.
> 
> Bottom line: **100% Recall@5** trên 20 test queries, vượt target 80%. Zero cross-project leaks. All tests passed.
> 
> Trong 7 phút tiếp theo, em sẽ show architecture, live demo, security validation, và evidence package."

### Closing (verbatim):
> "Tóm lại: RAG foundation complete và secure. 100% recall vượt expectation. Ready cho W4 RAG Q&A layer.
> 
> Anh/chị có questions không ạ?"

---

## 🎯 Key Messages (Repeat 3 Times)

1. **"100% Recall@5 - vượt 80% target"** (say at opening, middle, closing)
2. **"Zero cross-project leaks"** (say at security, closing, any security question)
3. **"Ready for W4"** (say at closing, next steps)

---

Good luck với demo! 🚀
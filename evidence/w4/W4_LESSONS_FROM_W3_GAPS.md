# W4 Lessons: Gaps từ W3 Scoring

**Context**: W3 scores 74-89/100 → mất 11-26 điểm. Dưới đây là gaps phổ biến + checklist cho W4.

---

## 📉 W3 Gaps Analysis (11-15 điểm mất thường gặp)

### **1. Demo/Walkthrough không đủ (5-10 điểm)**
❌ **Thiếu gì:**
- Không có `w3_demo_script.md` với step-by-step commands
- Không có presentation slides (HTML/PDF)
- Walkthrough file có nhưng không đầy đủ flow

✅ **W4 cần:**
- `w4_demo_script.md` - commands rõ ràng cho mentor chạy thử
- `w4_presentation_slides.html` - 10-15 slides explain flow
- Video/GIF demo nếu có thể

---

### **2. Trade-offs Justification thiếu (5-10 điểm)**
❌ **Thiếu gì:**
- Chọn design nhưng không giải thích **tại sao**
- Không so sánh alternatives (Option A vs B vs C)
- Không mention limitations/trade-offs accepted

✅ **W4 cần:**
- **Prompt strategy**: Tại sao dùng format này? So sánh 2-3 alternatives
- **LLM choice**: GPT-4 vs Claude vs GPT-3.5 - pros/cons table
- **Citation format**: [REQ-01] vs (REQ-01) vs inline - trade-offs
- **Abstain trigger**: Similarity threshold vs LLM judgment - justify
- Document trong `w4_pr_description.md` section "Design Decisions & Trade-offs"

---

### **3. Improvement Roadmap thiếu (5 điểm)**
❌ **Thiếu gì:**
- Không mention "nếu scale lên 1000 queries/sec thì sao?"
- Không có future work section
- Không identify limitations hiện tại

✅ **W4 cần:**
- Section **"Known Limitations"**:
  - Accuracy 70% → làm sao đạt 90%?
  - Abstain logic đơn giản → improve thế nào?
  - Citation parsing brittle → structured output tốt hơn
- Section **"Future Improvements"**:
  - Reranking sau retrieval
  - Confidence score cho answers
  - Multi-hop reasoning
  - Caching LLM responses

---

### **4. Metrics Explanation thiếu (5-10 điểm)**
❌ **Thiếu gì (W3):**
- Chỉ report Recall@5, không có Top-1, MRR
- Không giải thích **tại sao** metrics này quan trọng
- Không có baseline comparison

✅ **W4 cần:**
- **Accuracy breakdown**:
  - Answerable: 17/24 (70%)
  - Unanswerable: 4/4 (100%)
  - Unauthorized: 2/2 (100%)
- **Error analysis**: Phân loại 7 fails (nếu có):
  - Fact wrong
  - Citation missing
  - Hallucination
  - Should abstain but answered
  - Should answer but abstained
- **Confusion matrix** nếu applicable
- Explain **tại sao 70% là reasonable threshold** (vs 90% or 50%)

---

### **5. Code Quality issues (3-5 điểm)**
❌ **Thiếu gì:**
- Magic numbers hardcoded (600 tokens, top_k=5)
- Docstrings thiếu hoặc không đầy đủ
- Error handling thiếu (no try/except hoặc generic)
- No logging/debugging support

✅ **W4 cần:**
- **Constants**: `MAX_CONTEXT_LENGTH = 4000`, `MIN_SIMILARITY = 0.3`
- **Docstrings**: Mỗi function có docstring rõ ràng (Args, Returns, Raises)
- **Error handling**: Specific exceptions (OpenAIError, DatabaseError)
- **Logging**: Log key decisions (abstain, cite sources, fact checks)

Example:
```python
# ❌ Bad
def ask(q, pid):
    chunks = search(q, pid, 5)  # Magic number
    answer = llm.generate(q, chunks)  # No error handling
    return answer

# ✅ Good
def ask_question(question: str, project_id: str) -> AskResponse:
    """
    Generate grounded answer từ retrieved docs
    
    Args:
        question: User question
        project_id: ALPHA, BETA, or GAMMA
        
    Returns:
        AskResponse with answer, sources, project_id
        
    Raises:
        RetrievalError: If retrieval fails
        LLMError: If LLM API fails
    """
    try:
        chunks = search_similar(question, project_id, top_k=TOP_K_CHUNKS)
        if not chunks:
            logger.info(f"No chunks found for query: {question}")
            return abstain_response(project_id)
        
        answer = generate_answer(question, chunks)
        logger.info(f"Generated answer with {len(answer.sources)} sources")
        return answer
    except OpenAIError as e:
        logger.error(f"LLM API failed: {e}")
        raise LLMError("Failed to generate answer") from e
```

---

### **6. Evidence Package không đầy đủ (5 điểm)**
❌ **Thiếu gì (W3):**
- Chỉ có eval JSON, không có HTML report
- Không có HTTP examples file
- Không có cost breakdown

✅ **W4 cần (theo template):**
```
evidence/w4/
├── w4_rag_eval.json          ✅ Required - 30 test cases results
├── w4_evaluation_report.html  ✅ Required - visual breakdown
├── ask_examples.http          ✅ Required - REST examples
├── w4_prompt_evolution.md     ✅ Required - prompt iterations
├── w4_walkthrough.md          ✅ Required - setup + demo
├── w4_pr_description.md       ✅ Required - PR template
├── w4_demo_script.md          🆕 Add - step-by-step demo
├── w4_presentation_slides.html 🆕 Add - slides
├── W4_COST_ANALYSIS.md        🆕 Add - LLM cost tracking
└── W4_ERROR_ANALYSIS.md       🆕 Add - failure breakdown
```

---

## ✅ W4 Submission Checklist (tránh mất điểm)

### **Core Deliverables**
- [ ] `/ask` endpoint working (answerable, unanswerable, unauthorized)
- [ ] Accuracy ≥70% (21/30)
- [ ] Citations 100% cho answerable cases
- [ ] Abstain 100% cho unanswerable
- [ ] Deny 100% cho unauthorized
- [ ] No hallucination (0 bịa facts)

### **Documentation**
- [ ] `w4_pr_description.md` - đầy đủ theo template
  - [ ] Architecture diagram (W3 retriever → W4 Q&A)
  - [ ] Design decisions với **justification** (tại sao chọn GPT-4, tại sao format này)
  - [ ] Trade-offs table (Option A vs B vs C)
  - [ ] Known limitations
  - [ ] Future improvements
- [ ] `w4_walkthrough.md` - setup + test commands
- [ ] `w4_prompt_evolution.md` - iterations (v1 → v2 → v3)
- [ ] `ask_examples.http` - REST examples (3 types)

### **Evaluation**
- [ ] `w4_rag_eval.json` - 30 cases kết quả
- [ ] `w4_evaluation_report.html` - visual report
- [ ] **Error analysis**: Phân loại fails (fact wrong, citation missing, hallucination, etc.)
- [ ] **Metrics explanation**: Tại sao 70%? Tại sao không 90%?

### **Demo/Presentation**
- [ ] `w4_demo_script.md` - step-by-step cho mentor
- [ ] `w4_presentation_slides.html` - 10-15 slides
- [ ] Screenshots hoặc GIF (optional nhưng plus)

### **Code Quality**
- [ ] Docstrings đầy đủ (Args, Returns, Raises)
- [ ] Constants không hardcode magic numbers
- [ ] Error handling specific (OpenAIError, DatabaseError)
- [ ] Logging key decisions
- [ ] Type hints (`question: str`, `-> AskResponse`)

### **Testing**
- [ ] Functional tests (3 types: answerable, unanswerable, unauthorized)
- [ ] Edge cases (empty retrieval, low similarity)
- [ ] Security tests (cross-project queries)
- [ ] Regression tests (W3 retrieval, W2 endpoints)

### **Cost Tracking**
- [ ] Log LLM API costs (tokens, $)
- [ ] Cost summary file (`W4_COST_ANALYSIS.md`)
- [ ] Compare cost vs W3 (embedding-only vs embedding+LLM)

---

## 🎯 W4 Scoring Estimation

| Category | Points | How to score full |
|----------|--------|-------------------|
| **Functionality** | 30 | ≥21/30 accuracy, citations, abstain, deny |
| **Code Quality** | 20 | Docstrings, error handling, logging, constants |
| **Documentation** | 25 | PR, walkthrough, prompt evolution, trade-offs |
| **Evaluation** | 15 | Eval JSON, HTML report, error analysis |
| **Demo/Presentation** | 10 | Demo script, slides, clear explanation |
| **Total** | 100 | |

**Target: ≥85/100** để tránh mất 15 điểm như W3.

---

## 🚀 Action Plan (5-7 days)

### **Day 1-2: Core Implementation**
1. Create `/ask` endpoint
2. Basic prompt (retrieve → LLM → answer)
3. Test với 1-2 answerable cases
4. Get first response working

### **Day 3: Citations + Types**
1. Structured output format `{answer, sources}`
2. Add abstain logic (unanswerable)
3. Add deny logic (unauthorized)
4. Test all 3 types

### **Day 4: Evaluation**
1. Run `evaluate_rag.py` với 30 cases
2. Analyze failures → improve prompt
3. Iterate until ≥70%
4. Document prompt evolution

### **Day 5: Documentation**
1. Write `w4_pr_description.md` - **đặc biệt chú ý Trade-offs section**
2. Write `w4_walkthrough.md`
3. Write `w4_prompt_evolution.md`
4. Create `ask_examples.http`

### **Day 6: Testing + Evidence**
1. Full test suite (functional, edge, security, regression)
2. Generate HTML report
3. Write error analysis
4. Cost tracking summary

### **Day 7: Demo + Polish**
1. **Write `w4_demo_script.md`** ⚠️ Đừng skip!
2. **Create slides (`w4_presentation_slides.html`)** ⚠️ Đừng skip!
3. Add screenshots/GIF
4. Review all deliverables
5. Self-review với W4_REQUIREMENTS_OVERVIEW.md

---

## 🔑 Key Lessons

### **From W3 → Apply to W4:**

1. **Document trade-offs WHILE coding**, không phải sau
   - Mỗi khi chọn design, ghi luôn: "Why chose X over Y?"

2. **Create demo script EARLY**
   - Không đợi đến cuối mới viết
   - Viết demo script → test theo script → fix bugs

3. **Iterate on prompt PUBLICLY**
   - Không chỉ chạy thầm, document iterations
   - `w4_prompt_evolution.md`: v1 → problems → v2 → improvements → v3

4. **Explain metrics TO NON-TECHNICAL**
   - "70% accuracy" → "7/10 questions correct, good for pilot"
   - "MRR 0.474" → "Average relevant doc at rank 2"

5. **Code quality = easy points**
   - 30 phút thêm docstrings + constants → +5 điểm
   - Đừng bỏ qua!

---

## 📌 Final Reminder

**Điểm mất W3 thường do:**
- ❌ Thiếu demo script / slides
- ❌ Trade-offs không justify
- ❌ Code quality issues (docstrings, magic numbers)
- ❌ Evidence package không đủ

**W4 cần avoid:**
- ✅ Viết demo script + slides TRƯỚC KHI submit
- ✅ Document trade-offs TRONG quá trình code
- ✅ Review checklist TRƯỚC deadline 1 ngày
- ✅ Self-test theo demo script để verify

**Good luck W4! 🚀**
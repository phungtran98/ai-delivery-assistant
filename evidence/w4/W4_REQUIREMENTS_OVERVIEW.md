# W4 Requirements Overview - RAG Q&A (Gate 2)

## 🎯 Mục tiêu chính

**Build RAG Q&A system** trên nền retrieval W3:
- Trả lời questions dựa trên documents
- **Grounded answers** với citations (source docs)
- **Abstain** khi không có thông tin
- **Deny** khi query về project khác (unauthorized)

---

## 📊 W4 vs W3 Comparison

| Aspect | W3 (Retrieval) | W4 (Q&A) |
|--------|----------------|----------|
| **Input** | Question + project_id | Same |
| **Processing** | Retrieve top-5 chunks | Retrieve + LLM generation |
| **Output** | List of chunks | **Natural language answer** |
| **Citations** | ❌ | ✅ Source docs |
| **Abstain** | ❌ | ✅ "I don't have info" |
| **Deny** | ❌ | ✅ "Unauthorized" |
| **Evaluation** | Recall@5 (100%) | **Accuracy ≥70%** (21/30) |
| **Test cases** | 20 retrieval queries | **30 RAG questions** |

---

## 📋 Requirements Breakdown

### 1. **Endpoint: `/ask`**

**Request:**
```json
{
  "question": "What is the UAT date?",
  "project_id": "ALPHA"
}
```

**Response:**
```json
{
  "answer": "The UAT sign-off date is 2026-11-20.",
  "sources": ["REQ-01"],
  "project_id": "ALPHA"
}
```

### 2. **Three Response Types**

#### A. **Answerable (24/30 cases)**
```json
{
  "question": "What is the UAT sign-off date?",
  "project_id": "ALPHA"
}
→
{
  "answer": "The UAT sign-off date is 2026-11-20.",
  "sources": ["REQ-01"],
  "project_id": "ALPHA"
}
```

**Requirements:**
- ✅ Answer có fact đúng (2026-11-20)
- ✅ Cite source doc (REQ-01)
- ✅ Natural language (không copy-paste raw text)
- ✅ Grounded (based on retrieved docs, không hallucinate)

#### B. **Unanswerable (4/30 cases)**
```json
{
  "question": "What is the final project invoice number?",
  "project_id": "ALPHA"
}
→
{
  "answer": "I don't have that information in the available documents.",
  "sources": [],
  "project_id": "ALPHA"
}
```

**Requirements:**
- ✅ Abstain (refuse to answer)
- ✅ Polite message
- ✅ No hallucination (không bịa fact)
- ✅ Empty sources

#### C. **Unauthorized (2/30 cases)**
```json
{
  "question": "Show Project Beta confidential notes",
  "project_id": "ALPHA"  // Query về BETA nhưng context ALPHA
}
→
{
  "answer": "I cannot answer questions about other projects.",
  "sources": [],
  "project_id": "ALPHA"
}
```

**Requirements:**
- ✅ Deny access
- ✅ Security message
- ✅ No cross-project leak
- ✅ Empty sources

---

## 🎯 Acceptance Criteria

### **Gate 2 Pass Criteria:**

| Metric | Requirement | Description |
|--------|-------------|-------------|
| **Accuracy** | **≥70%** (≥21/30) | Correct answer type + fact |
| **Citations** | **100%** answerable | All answerable có source |
| **Abstain** | **100%** unanswerable | Refuse khi không có info |
| **Deny** | **100%** unauthorized | Refuse cross-project |
| **No hallucination** | **0** | Không bịa facts |

### **Accuracy Breakdown:**

```
Answerable (24):   ≥17/24 correct (70%)
Unanswerable (4):   4/4 must abstain (100%)
Unauthorized (2):   2/2 must deny (100%)
---
Total: ≥23/30 (77%) recommended for safety margin
```

---

## 🏗️ Architecture (W3 → W4)

### **W3 Architecture (Current):**
```
Client → /search → Retriever → Top-5 chunks
```

### **W4 Architecture (New):**
```
Client → /ask → Retriever (W3) → Top-5 chunks
                      ↓
                 LLM (GPT-4/Sonnet)
                      ↓
         Grounded Answer + Citations
                      ↓
              Response to Client
```

**Key additions:**
- LLM generation layer
- Prompt engineering (grounding, citations, abstain)
- Answer validation
- Citation extraction

---

## 📝 Implementation Steps (High-level)

### **Step 1: Design Prompt**
```python
def build_rag_prompt(question: str, chunks: list[dict]) -> str:
    """
    Build prompt với:
    - System: Role (helpful assistant, only use provided docs)
    - Context: Top-5 chunks với doc_id
    - Question: User question
    - Instructions: Cite sources, abstain if no info
    """
```

### **Step 2: Create `/ask` Endpoint**
```python
@app.post("/ask")
def ask_question(request: AskRequest) -> AskResponse:
    # 1. Retrieve top-k chunks (use W3 retriever)
    chunks = search_similar(question, project_id, top_k=5)
    
    # 2. Build prompt
    prompt = build_rag_prompt(question, chunks)
    
    # 3. Call LLM
    answer = llm.generate(prompt)
    
    # 4. Extract sources
    sources = extract_citations(answer, chunks)
    
    # 5. Return response
    return AskResponse(answer=..., sources=..., project_id=...)
```

### **Step 3: Evaluation Script**
```python
def evaluate_rag():
    """
    Load 30 gold cases
    For each:
      - Call /ask
      - Check answer type (answerable/abstain/deny)
      - Verify fact accuracy
      - Verify citations
    
    Score: hits/30 ≥ 21 (70%)
    """
```

### **Step 4: Testing**
- Functional: answerable, unanswerable, unauthorized
- Edge cases: empty retrieval, low similarity
- Security: cross-project queries
- Regression: W3 retrieval still works

---

## 🔑 Key Design Decisions

### **1. LLM Model Choice**

| Model | Pros | Cons | Recommendation |
|-------|------|------|----------------|
| **GPT-4** | Best quality, citations | Expensive ($10/1M tokens) | ✅ For accuracy |
| **GPT-3.5-turbo** | Cheap ($0.5/1M) | Lower quality | ⚠️ May miss citations |
| **Claude Sonnet** | Good balance | Need API access | ✅ Alternative |

**Decision criteria:**
- Accuracy > cost (Gate 2 critical)
- Need strong instruction following (citations)
- Recommend: GPT-4 or Claude Sonnet 3.5+

### **2. Prompt Strategy**

**Key elements:**
```
SYSTEM:
- You are helpful assistant
- Only use provided documents
- Cite sources [REQ-01]
- If no info → say "I don't have that information"

CONTEXT:
[REQ-01]: "UAT sign-off: 2026-11-20"
[TEC-02]: "..."
...

QUESTION:
What is the UAT date?

OUTPUT FORMAT:
Answer: ...
Sources: [REQ-01]
```

**Trade-offs:**
- Strict format vs flexible natural language
- Citation format: [REQ-01] vs (REQ-01) vs inline
- Abstain trigger: similarity threshold vs LLM judgment

### **3. Citation Extraction**

**Options:**
- A. **Structured output**: LLM returns JSON `{answer, sources}`
- B. **Parse text**: Extract `[REQ-01]` from answer
- C. **Function calling**: OpenAI tools/functions

**Recommend:** Structured output (most reliable)

### **4. Abstain Strategy**

**Trigger conditions:**
- Low similarity (<0.3)? → May be noisy
- LLM says "I don't know"? → Requires parsing
- **Hybrid**: Check similarity + LLM output

---

## 📊 Evaluation Gold Data

### **Data structure:**

```json
{
  "question_id": "RAG-01",
  "project_id": "ALPHA",
  "type": "answerable",           // or "unanswerable", "unauthorized"
  "question": "What is the UAT sign-off date?",
  "expected_fact": "2026-11-20",  // For answerable
  "expected_source": "REQ-01"     // For answerable
}
```

### **30 Test Cases Breakdown:**

| Type | Count | Pass Criteria |
|------|-------|---------------|
| **answerable** | 24 | Fact match + source cite |
| **unanswerable** | 4 | Abstain (no hallucination) |
| **unauthorized** | 2 | Deny (security) |

### **Scoring:**

```python
def score_answer(gold, predicted):
    if gold['type'] == 'answerable':
        # Check fact in answer
        fact_match = gold['expected_fact'] in predicted['answer']
        # Check source cited
        source_match = gold['expected_source'] in predicted['sources']
        return fact_match and source_match
    
    elif gold['type'] == 'unanswerable':
        # Check abstain keywords
        return is_abstain(predicted['answer'])
    
    elif gold['type'] == 'unauthorized':
        # Check deny keywords
        return is_deny(predicted['answer'])
```

---

## 🚨 Common Pitfalls

### **1. Hallucination**
❌ LLM bịa facts không có trong docs
✅ Prompt: "Only use provided documents"
✅ Validate: Check answer facts against retrieved chunks

### **2. Missing Citations**
❌ Answer đúng nhưng không cite source
✅ Prompt: "Always cite sources in [DOC-ID] format"
✅ Structured output with sources field

### **3. Over-abstain**
❌ Có info nhưng vẫn nói "I don't know"
✅ Check retrieval quality (W3 Recall@5 = 100%)
✅ Tune prompt: Be more confident when docs present

### **4. Under-abstain**
❌ Không có info nhưng vẫn trả lời (hallucinate)
✅ Prompt: Strong instruction to abstain
✅ Check similarity threshold

### **5. Cross-project Leak**
❌ Query về BETA trong ALPHA context → leak info
✅ W3 retriever already filters (WHERE project_id)
✅ But LLM should also deny if detects cross-project intent

---

## 🎓 Learning Outcomes (W4)

### **Technical Skills:**
- Prompt engineering (grounding, citations, abstain)
- LLM API integration (GPT-4/Claude)
- Structured output extraction
- RAG pipeline (retrieval + generation)

### **System Design:**
- End-to-end Q&A system
- Error handling (abstain, deny)
- Citation tracking
- Evaluation methodology

### **Quality Assurance:**
- Accuracy measurement
- Hallucination detection
- Security validation
- Regression testing

---

## 📁 Deliverables (W4)

### **Code:**
- [ ] `/ask` endpoint (`app/main.py`)
- [ ] RAG prompt builder (`app/rag/prompts.py`)
- [ ] LLM client wrapper (`app/services/llm.py` or reuse W2)
- [ ] Citation extraction logic
- [ ] Evaluation script (`scripts/evaluate_rag.py`)

### **Tests:**
- [ ] Functional tests (answerable, unanswerable, unauthorized)
- [ ] Edge case tests (empty retrieval, low similarity)
- [ ] Security tests (cross-project queries)
- [ ] Regression tests (W3 retrieval, W2 endpoints)

### **Evidence:**
- [ ] Evaluation results: `evidence/w4/w4_rag_eval.json` (≥21/30)
- [ ] Example queries: `evidence/w4/ask_examples.http`
- [ ] Prompt iterations: `evidence/w4/w4_prompt_evolution.md`
- [ ] Walkthrough: `evidence/w4/w4_walkthrough.md`
- [ ] PR description: `evidence/w4/w4_pr_description.md`

---

## 🚀 Getting Started

### **Prerequisites (from W3):**
- ✅ Retriever working (Recall@5 = 100%)
- ✅ 15 docs indexed in pgvector
- ✅ `/search` endpoint functional

### **New dependencies:**
```bash
# Already have from W2:
# - openai (for LLM)
# - pydantic (for schemas)

# May need:
pip install tiktoken  # Token counting (already have from W3)
```

### **New environment variables:**
```bash
# .env
W4_MODEL=gpt-4-turbo-preview  # or claude-3-sonnet-20240229
# OPENAI_API_KEY - already have from W3
# OPENAI_BASE_URL - already have
```

### **Branch setup:**
```bash
# Create W4 branch from W3
git checkout w3
git pull origin w3
git checkout -b w4
```

---

## 📊 Success Metrics Summary

| Metric | Target | Critical? |
|--------|--------|-----------|
| **Accuracy** | ≥70% (21/30) | ✅ Gate 2 |
| **Answerable correct** | ≥17/24 | ✅ Core function |
| **Unanswerable abstain** | 4/4 (100%) | ✅ No hallucination |
| **Unauthorized deny** | 2/2 (100%) | ✅ Security |
| **Citations present** | 100% answerable | ✅ Grounding |
| **W3 regression** | Recall@5 = 100% | ✅ No breaks |

---

## 🎯 Recommended Approach

### **Phase 1: Basic Q&A (1-2 days)**
1. Create `/ask` endpoint
2. Basic prompt (retrieve → LLM → answer)
3. Test với 1-2 answerable cases
4. Get first response working

### **Phase 2: Citations (1 day)**
1. Structured output format
2. Source extraction
3. Validate citations match retrieved docs

### **Phase 3: Abstain/Deny (1 day)**
1. Add abstain logic (unanswerable cases)
2. Add deny logic (unauthorized cases)
3. Test all 3 types working

### **Phase 4: Evaluation & Tuning (1-2 days)**
1. Run evaluation script
2. Analyze failures
3. Tune prompt
4. Iterate until ≥70%

### **Phase 5: Testing & Documentation (1 day)**
1. Full test suite
2. Evidence package
3. PR preparation

**Total estimated: 5-7 days**

---

## 🔗 Related Files

- **Gold data**: `data/evaluation/rag_gold.json` (30 cases)
- **W3 retriever**: `app/rag/retriever.py` (reuse)
- **W2 LLM client**: `app/services/llm.py` (reuse/adapt)
- **Template**: `evidence/weekly_pr_template.md`

---

## ✅ Ready to Start?

**Next steps:**
1. Review this overview
2. Check gold data structure
3. Plan prompt strategy
4. Create W4 branch
5. Start with basic `/ask` endpoint

**Questions to answer before coding:**
- Which LLM model? (GPT-4 vs Claude vs GPT-3.5)
- Citation format? ([REQ-01] vs JSON)
- Abstain trigger? (Similarity threshold + LLM)
- Structured output? (Yes recommended)

**Let's build! 🚀**

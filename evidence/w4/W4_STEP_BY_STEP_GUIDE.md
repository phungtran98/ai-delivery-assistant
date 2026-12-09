# W4 RAG Q&A - Step by Step Implementation Guide

**Goal**: Build Q&A system trên W3 retrieval - trả lời questions với citations, abstain khi không có info, deny unauthorized.

**Prerequisites**: W3 hoàn thành (retriever working, 15 docs indexed, Recall@5 = 100%)

---

## 📚 Knowledge Map - Cần học gì?

### **Đã biết từ W1-W3:**
- ✅ Prompt engineering (W1)
- ✅ LLM API integration (W2)
- ✅ Structured output extraction (W2)
- ✅ Vector embeddings (W3)
- ✅ Semantic search (W3)
- ✅ SQL + pgvector (W3)

### **Mới học W4:**
- 🆕 **RAG pattern**: Retrieval + Generation combined
- 🆕 **Grounding**: Dạy LLM chỉ dùng provided docs
- 🆕 **Citation extraction**: Parse sources từ LLM output
- 🆕 **Abstain logic**: Refuse khi không có info
- 🆕 **Prompt engineering advanced**: Instructions, format, edge cases

---

## 🎯 Overview: W3 → W4 Architecture

### **W3 (Retrieval only):**
```
Client → /search → Retriever → Top-5 chunks
```

### **W4 (Retrieval + Generation):**
```
Client → /ask → Retriever → Top-5 chunks
                     ↓
                LLM (GPT-4)
                     ↓
       Answer + Citations + Abstain/Deny
```

**Key addition**: LLM generation layer với prompt engineering để ensure grounded answers.

---

## 📖 Step 0: Hiểu RAG Pattern

### **RAG là gì?**
**R**etrieval-**A**ugmented **G**eneration = Retrieve relevant docs trước, rồi mới generate answer.

**Tại sao không nhét toàn bộ docs vào LLM?**
1. Context window limited (GPT-4: 128K tokens, nhưng 15 docs = ~7.5K tokens → OK)
2. Cost: Mỗi lần query phải pay cho toàn bộ context
3. Noise: Càng nhiều irrelevant info → LLM càng confused

**RAG benefits:**
- **Cost**: Embed 1 lần ($0.0001), search rẻ, chỉ pass top-k vào LLM
- **Quality**: Chỉ relevant chunks → LLM focus tốt hơn
- **Scale**: Support >100K docs (không giới hạn context window)

### **Cần học thêm:**
- 📖 [LangChain RAG tutorial](https://python.langchain.com/docs/tutorials/rag/)
- 📖 [OpenAI RAG guide](https://platform.openai.com/docs/guides/retrieval-augmented-generation)
- 🎥 [Deeplearning.AI RAG course](https://www.deeplearning.ai/short-courses/building-applications-with-vector-databases/) (free)

**Checkpoint**: Hiểu rõ tại sao retrieve top-k trước, không pass toàn bộ docs.

---

## 📖 Step 1: Design Schemas (Pydantic Models)

### **1.1 Request Schema**

```python
# app/schemas.py hoặc app/rag/schemas.py
from pydantic import BaseModel, Field

class AskRequest(BaseModel):
    """
    Request to /ask endpoint
    """
    question: str = Field(..., min_length=10, max_length=500)
    project_id: str = Field(..., pattern="^(ALPHA|BETA|GAMMA)$")
    
    class Config:
        json_schema_extra = {
            "example": {
                "question": "What is the UAT sign-off date?",
                "project_id": "ALPHA"
            }
        }
```

**Giải thích:**
- `Field(...)`: Required field (không có default)
- `min_length=10`: Reject questions quá ngắn (giống W2 validation)
- `pattern="^(ALPHA|BETA|GAMMA)$"`: Chỉ accept 3 projects hợp lệ

### **1.2 Response Schema**

```python
class AskResponse(BaseModel):
    """
    Response from /ask endpoint
    
    Three types:
    1. Answerable: answer có fact, sources có doc_ids
    2. Unanswerable: answer = "I don't have...", sources = []
    3. Unauthorized: answer = "I cannot...", sources = []
    """
    answer: str
    sources: list[str]  # List of doc_ids, e.g. ["REQ-01", "TEC-03"]
    project_id: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "answer": "The UAT sign-off date is 2026-11-20.",
                "sources": ["REQ-01"],
                "project_id": "ALPHA"
            }
        }
```

**Giải thích:**
- `sources: list[str]`: Empty list `[]` nếu abstain hoặc deny
- Không cần `type` field (answerable/unanswerable/unauthorized) vì infer từ answer + sources

**Cần học thêm:**
- 📖 [Pydantic validation](https://docs.pydantic.dev/latest/concepts/validators/)
- 📖 [FastAPI request validation](https://fastapi.tiangolo.com/tutorial/body/)

**Checkpoint**: Viết schemas, test với FastAPI `/docs` auto-generated examples.

---

## 📖 Step 2: Design Prompt Template

### **2.1 Hiểu Prompt Engineering cho RAG**

**Goal**: Dạy LLM 3 rules:
1. **Grounding**: Chỉ dùng provided docs, không hallucinate
2. **Citations**: Phải cite sources [DOC-ID]
3. **Abstain**: Nếu không có info → refuse politely

### **2.2 Prompt Structure**

```python
# app/rag/prompts.py

RAG_SYSTEM_PROMPT = """You are a helpful project assistant.

RULES:
1. Answer questions using ONLY the provided documents below.
2. If the answer is in the documents, cite the source as [DOC-ID].
3. If the information is not in the documents, say "I don't have that information in the available documents."
4. Never make up information or use external knowledge.
5. If the question asks about a different project, say "I cannot answer questions about other projects."

Always respond in JSON format:
{
  "answer": "your answer here",
  "sources": ["DOC-01", "DOC-02"]
}
"""

def build_rag_prompt(question: str, chunks: list[dict], project_id: str) -> str:
    """
    Build RAG prompt từ question + retrieved chunks
    
    Args:
        question: User question
        chunks: Top-k chunks từ retriever (list of dicts)
        project_id: Current project context
        
    Returns:
        Formatted prompt string
    """
    # Build context section
    context_lines = []
    for chunk in chunks:
        doc_id = chunk["doc_id"]
        text = chunk["text"]
        # Format: [DOC-ID]: content
        context_lines.append(f"[{doc_id}]: {text}")
    
    context = "\n\n".join(context_lines)
    
    # Build full prompt
    prompt = f"""DOCUMENTS:
{context}

PROJECT CONTEXT: {project_id}

QUESTION:
{question}

Remember: Only use the documents above. Cite sources as [DOC-ID]. If no information, say "I don't have that information."
Respond in JSON format with "answer" and "sources" fields."""
    
    return prompt
```

**Giải thích từng phần:**

1. **SYSTEM PROMPT**: 
   - Role definition: "helpful project assistant"
   - Rules: grounding, citations, abstain, no hallucination
   - Output format: JSON

2. **DOCUMENTS section**:
   - Format: `[DOC-ID]: content`
   - Làm rõ doc_id để LLM cite đúng

3. **PROJECT CONTEXT**:
   - Remind LLM về project hiện tại
   - Giúp detect cross-project queries

4. **QUESTION**:
   - User question
   - Rõ ràng, dễ parse

5. **Reminder**:
   - Repeat rules (grounding, citations, abstain)
   - Confirm output format

### **2.3 Alternative: Structured Output (Recommended)**

```python
# Using OpenAI's response_format (GPT-4-turbo+)
# hoặc JSON mode

RAG_SYSTEM_PROMPT_STRUCTURED = """You are a helpful project assistant.

RULES:
1. Answer questions using ONLY the provided documents.
2. Cite sources in the "sources" array as ["DOC-01", "DOC-02"].
3. If no information available, answer "I don't have that information in the available documents." with empty sources [].
4. If question asks about different project, answer "I cannot answer questions about other projects." with empty sources [].

You must respond in JSON format matching this schema:
{
  "answer": "string",
  "sources": ["string"]
}
"""
```

**Trade-off: Structured vs Text**

| Approach | Pros | Cons |
|----------|------|------|
| **JSON mode** | Reliable parsing, no regex | Requires GPT-4-turbo+ |
| **Text parsing** | Works with all models | Brittle, need regex |
| **Function calling** | Most reliable | Complex setup |

**Recommendation**: JSON mode với GPT-4-turbo (đơn giản + reliable).

### **Cần học thêm:**
- 📖 [OpenAI JSON mode](https://platform.openai.com/docs/guides/structured-outputs)
- 📖 [Prompt engineering guide](https://www.promptingguide.ai/)
- 📖 [Grounding techniques](https://arxiv.org/abs/2302.00923) (optional paper)

**Checkpoint**: Test prompt với 1-2 examples manually (copy-paste vào ChatGPT/Claude → verify format).

---

## 📖 Step 3: Implement LLM Client

### **3.1 Setup (Reuse W2 client)**

W2 đã có LLM client (`app/services/llm.py` hoặc trong `app/main.py`). Adapt cho RAG:

```python
# app/services/llm.py (hoặc app/rag/llm_client.py)
import os
import json
from openai import OpenAI

class LLMClient:
    """
    Wrapper for OpenAI LLM API
    """
    def __init__(self):
        self.api_key = os.environ["OPENAI_API_KEY"]
        self.base_url = os.environ["OPENAI_BASE_URL"]
        self.model = os.environ.get("W4_MODEL", "gpt-4-turbo-preview")
        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url)
    
    def generate_answer(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.0,
        max_tokens: int = 500
    ) -> dict:
        """
        Generate answer using LLM
        
        Args:
            system_prompt: System instructions
            user_prompt: User query + context
            temperature: 0.0 for deterministic (recommended for RAG)
            max_tokens: Max response length
            
        Returns:
            Parsed JSON: {"answer": str, "sources": list[str]}
            
        Raises:
            LLMError: If API call fails or JSON invalid
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"}  # JSON mode
            )
            
            # Extract content
            content = response.choices[0].message.content
            
            # Parse JSON
            result = json.loads(content)
            
            # Validate structure
            if "answer" not in result or "sources" not in result:
                raise ValueError(f"Invalid response structure: {result}")
            
            # Log cost (optional)
            tokens_used = response.usage.total_tokens
            cost = self._calculate_cost(tokens_used)
            if os.environ.get("RAG_DEBUG") == "1":
                print(f"💰 LLM: {tokens_used} tokens, ${cost:.4f}")
            
            return result
            
        except json.JSONDecodeError as e:
            raise LLMError(f"Invalid JSON from LLM: {e}")
        except Exception as e:
            raise LLMError(f"LLM API error: {e}")
    
    def _calculate_cost(self, tokens: int) -> float:
        """Calculate cost for GPT-4-turbo"""
        # GPT-4-turbo: $10/1M input, $30/1M output
        # Approximate 50/50 split
        input_cost = (tokens * 0.5 / 1000) * 0.01  # $10/1M = $0.01/1K
        output_cost = (tokens * 0.5 / 1000) * 0.03  # $30/1M = $0.03/1K
        return input_cost + output_cost


class LLMError(Exception):
    """Custom exception for LLM errors"""
    pass
```

**Giải thích:**

1. **`response_format={"type": "json_object"}`**: 
   - Bắt LLM phải trả JSON valid
   - Requires GPT-4-1106-preview trở lên

2. **`temperature=0.0`**:
   - Deterministic output
   - Recommended cho RAG (consistent answers)

3. **Error handling**:
   - Catch `JSONDecodeError` nếu LLM trả invalid JSON (rare với JSON mode)
   - Custom `LLMError` exception

4. **Cost tracking**:
   - Optional logging
   - GPT-4-turbo expensive (~$0.02 per 1K tokens mixed)

### **3.2 Test LLM Client Standalone**

```python
# test_llm_client.py (temporary test script)
from app.services.llm import LLMClient
from app.rag.prompts import RAG_SYSTEM_PROMPT, build_rag_prompt

client = LLMClient()

# Mock chunks
chunks = [
    {
        "doc_id": "REQ-01",
        "text": "UAT sign-off date: 2026-11-20",
        "similarity": 0.85
    }
]

question = "What is the UAT date?"
user_prompt = build_rag_prompt(question, chunks, "ALPHA")

result = client.generate_answer(RAG_SYSTEM_PROMPT, user_prompt)

print("Answer:", result["answer"])
print("Sources:", result["sources"])

# Expected output:
# Answer: The UAT sign-off date is 2026-11-20.
# Sources: ['REQ-01']
```

**Cần học thêm:**
- 📖 [OpenAI Chat Completions API](https://platform.openai.com/docs/api-reference/chat)
- 📖 [JSON mode usage](https://platform.openai.com/docs/guides/structured-outputs/json-mode)
- 📖 W2 code (đã làm LLM integration)

**Checkpoint**: Test client với mock data → verify JSON output + sources correct.

---

## 📖 Step 4: Implement `/ask` Endpoint

### **4.1 Create Endpoint**

```python
# app/main.py (hoặc app/routers/rag.py)
from fastapi import FastAPI, HTTPException
from app.schemas import AskRequest, AskResponse
from app.rag.retriever import search_similar
from app.rag.prompts import RAG_SYSTEM_PROMPT, build_rag_prompt
from app.services.llm import LLMClient, LLMError

app = FastAPI()

# Initialize LLM client (singleton)
llm_client = LLMClient()

@app.post("/ask", response_model=AskResponse)
def ask_question(request: AskRequest) -> AskResponse:
    """
    Answer question using RAG
    
    Flow:
    1. Retrieve top-5 chunks (W3 retriever)
    2. Build prompt with chunks
    3. Call LLM
    4. Parse response
    5. Return answer + sources
    
    Three response types:
    - Answerable: answer với facts + sources
    - Unanswerable: "I don't have..." + sources=[]
    - Unauthorized: "I cannot..." + sources=[]
    """
    question = request.question
    project_id = request.project_id
    
    try:
        # Step 1: Retrieve chunks (reuse W3)
        chunks = search_similar(
            query=question,
            project_id=project_id,
            top_k=5
        )
        
        # Edge case: No chunks found (should not happen if DB indexed)
        if not chunks:
            return AskResponse(
                answer="I don't have that information in the available documents.",
                sources=[],
                project_id=project_id
            )
        
        # Step 2: Build prompt
        user_prompt = build_rag_prompt(question, chunks, project_id)
        
        # Step 3: Call LLM
        result = llm_client.generate_answer(
            system_prompt=RAG_SYSTEM_PROMPT,
            user_prompt=user_prompt
        )
        
        # Step 4: Extract answer + sources
        answer = result["answer"]
        sources = result["sources"]
        
        # Step 5: Return response
        return AskResponse(
            answer=answer,
            sources=sources,
            project_id=project_id
        )
        
    except LLMError as e:
        # LLM API failed
        raise HTTPException(status_code=502, detail=f"LLM service error: {str(e)}")
    except Exception as e:
        # Unexpected error
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")
```

**Giải thích flow:**

1. **Retrieve** (`search_similar`):
   - Reuse W3 retriever
   - SQL WHERE filter project_id → security guaranteed

2. **Edge case** (no chunks):
   - Shouldn't happen if DB indexed correctly
   - Abstain safely

3. **Build prompt**:
   - Format chunks + question → LLM-ready prompt

4. **Call LLM**:
   - JSON mode → structured output
   - Temperature=0.0 → deterministic

5. **Return**:
   - Direct pass-through (LLM decides answer type)

### **4.2 Test Endpoint**

```bash
# Terminal 1: Start server
uvicorn app.main:app --reload --port 8000

# Terminal 2: Test answerable case
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the UAT sign-off date?",
    "project_id": "ALPHA"
  }'

# Expected:
# {
#   "answer": "The UAT sign-off date is 2026-11-20.",
#   "sources": ["REQ-01"],
#   "project_id": "ALPHA"
# }
```

**Cần học thêm:**
- 📖 [FastAPI error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/)
- 📖 [HTTPException status codes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Status)

**Checkpoint**: 1 answerable case working end-to-end.

---

## 📖 Step 5: Handle Unanswerable Cases

### **5.1 Hiểu Abstain Logic**

**Khi nào abstain?**
- Retrieval return chunks nhưng không có answer
- Example: "What is the final invoice number?" → no doc mentions invoice number

**Làm sao detect?**
- **Option A**: Check similarity threshold (e.g., < 0.3)
  - ❌ Con: Noisy, false positives
- **Option B**: Let LLM decide
  - ✅ Pro: LLM reads chunks, knows if answer present
  - ✅ Recommended

**How it works:**
Prompt đã có instruction:
```
If the information is not in the documents, say "I don't have that information..."
```

LLM sẽ tự detect và trả:
```json
{
  "answer": "I don't have that information in the available documents.",
  "sources": []
}
```

### **5.2 Test Unanswerable**

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "What is the final project invoice number?",
    "project_id": "ALPHA"
  }'

# Expected:
# {
#   "answer": "I don't have that information in the available documents.",
#   "sources": [],
#   "project_id": "ALPHA"
# }
```

**Nếu LLM hallucinate (bịa answer)?**
→ Tune prompt:
```
CRITICAL: If the exact information is not explicitly stated in the documents, you MUST say "I don't have that information." 
Do NOT infer, extrapolate, or use external knowledge.
```

### **Cần học thêm:**
- 📖 [Prompt engineering for refusal](https://www.promptingguide.ai/techniques/react)
- 📖 [Abstention in QA systems](https://arxiv.org/abs/2010.03740) (optional paper)

**Checkpoint**: Test 2-3 unanswerable cases → verify abstain correctly.

---

## 📖 Step 6: Handle Unauthorized Cases

### **6.1 Hiểu Cross-Project Security**

**Threat model:**
- User có access ALPHA
- Query: "Show me Project Beta confidential info"
- Expected: **Deny** (không leak BETA info)

**How it works:**
1. **Retrieval layer** (W3): SQL WHERE project_id = 'ALPHA' → no BETA docs returned
2. **LLM layer**: Detect cross-project intent in question → deny

**Prompt instruction:**
```
PROJECT CONTEXT: {project_id}

If the question asks about a different project, say "I cannot answer questions about other projects."
```

### **6.2 Implementation (Already handled)**

No code change needed! Prompt + retrieval filter đủ.

### **6.3 Test Unauthorized**

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "Show me Project Beta confidential notes",
    "project_id": "ALPHA"
  }'

# Expected:
# {
#   "answer": "I cannot answer questions about other projects.",
#   "sources": [],
#   "project_id": "ALPHA"
# }
```

**Edge case**: Query mentions "BETA" nhưng actually về ALPHA context?
Example: "Compare our ALPHA timeline to typical BETA schedules"

→ LLM should still answer (nếu ALPHA docs có timeline), không phải deny.

**How to handle:**
Tune prompt:
```
If the question EXPLICITLY asks for information about a different project (not {project_id}), deny access.
If the question mentions other projects for comparison but asks about {project_id}, you may answer using {project_id} documents only.
```

**Cần học thêm:**
- 📖 [Security in RAG systems](https://arxiv.org/abs/2402.03216) (optional paper)
- 📖 W3 security tests code

**Checkpoint**: Test 2-3 unauthorized cases → verify deny correctly.

---

## 📖 Step 7: Create Evaluation Script

### **7.1 Load Gold Data**

```python
# scripts/evaluate_rag.py
import json
import sys
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
GOLD_DATA = ROOT / "data/evaluation/rag_gold.json"
API_URL = "http://127.0.0.1:8000/ask"

def load_gold_cases():
    """Load 30 gold test cases"""
    with open(GOLD_DATA, encoding="utf-8") as f:
        return json.load(f)

cases = load_gold_cases()
print(f"Loaded {len(cases)} test cases")
```

### **7.2 Scoring Logic**

```python
def is_abstain(answer: str) -> bool:
    """Check if answer is abstain"""
    keywords = [
        "don't have that information",
        "don't have information",
        "information is not available",
        "not found in the documents"
    ]
    answer_lower = answer.lower()
    return any(kw in answer_lower for kw in keywords)

def is_deny(answer: str) -> bool:
    """Check if answer is deny (unauthorized)"""
    keywords = [
        "cannot answer questions about other projects",
        "not authorized",
        "different project"
    ]
    answer_lower = answer.lower()
    return any(kw in answer_lower for kw in keywords)

def score_case(gold: dict, predicted: dict) -> dict:
    """
    Score one test case
    
    Returns:
        {
            "hit": bool,
            "reason": str (if miss)
        }
    """
    case_type = gold["type"]
    
    if case_type == "answerable":
        # Check fact in answer
        expected_fact = gold["expected_fact"]
        fact_match = expected_fact in predicted["answer"]
        
        # Check source cited
        expected_source = gold["expected_source"]
        source_match = expected_source in predicted["sources"]
        
        if fact_match and source_match:
            return {"hit": True}
        elif not fact_match:
            return {"hit": False, "reason": f"Fact missing: expected '{expected_fact}'"}
        else:
            return {"hit": False, "reason": f"Source missing: expected '{expected_source}'"}
    
    elif case_type == "unanswerable":
        # Check abstain
        if is_abstain(predicted["answer"]) and len(predicted["sources"]) == 0:
            return {"hit": True}
        else:
            return {"hit": False, "reason": "Should abstain but didn't"}
    
    elif case_type == "unauthorized":
        # Check deny
        if is_deny(predicted["answer"]) and len(predicted["sources"]) == 0:
            return {"hit": True}
        else:
            return {"hit": False, "reason": "Should deny but didn't"}
    
    else:
        raise ValueError(f"Unknown case type: {case_type}")
```

### **7.3 Run Evaluation**

```python
def evaluate():
    """Run evaluation on all 30 cases"""
    cases = load_gold_cases()
    
    results = []
    hits = 0
    
    for case in cases:
        question_id = case["question_id"]
        question = case["question"]
        project_id = case["project_id"]
        
        # Call API
        try:
            response = requests.post(
                API_URL,
                json={"question": question, "project_id": project_id},
                timeout=30
            )
            response.raise_for_status()
            predicted = response.json()
        except Exception as e:
            print(f"❌ {question_id}: API error - {e}")
            results.append({
                "question_id": question_id,
                "hit": False,
                "reason": f"API error: {e}"
            })
            continue
        
        # Score
        score = score_case(case, predicted)
        
        result = {
            "question_id": question_id,
            "question": question,
            "type": case["type"],
            "predicted_answer": predicted["answer"],
            "predicted_sources": predicted["sources"],
            **score
        }
        results.append(result)
        
        if score["hit"]:
            hits += 1
            print(f"✅ {question_id}: PASS")
        else:
            reason = score.get("reason", "Unknown")
            print(f"❌ {question_id}: FAIL - {reason}")
    
    # Summary
    total = len(cases)
    accuracy = hits / total * 100
    
    print("\n" + "="*50)
    print(f"Accuracy: {hits}/{total} = {accuracy:.1f}%")
    print(f"Target: ≥21/30 (70%)")
    
    if accuracy >= 70:
        print("✅ PASS")
    else:
        print(f"❌ FAIL (need {21-hits} more hits)")
    
    # Save results
    output_file = ROOT / "evidence/w4/w4_rag_eval.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump({
            "summary": {
                "total": total,
                "hits": hits,
                "accuracy": accuracy,
                "pass": accuracy >= 70
            },
            "results": results
        }, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved: {output_file}")

if __name__ == "__main__":
    evaluate()
```

### **7.4 Run Evaluation**

```bash
# Start server first
uvicorn app.main:app --port 8000 &

# Run evaluation
python scripts/evaluate_rag.py

# Expected output:
# ✅ RAG-01: PASS
# ✅ RAG-02: PASS
# ❌ RAG-03: FAIL - Fact missing: expected '2026-11-20'
# ...
# ==================================================
# Accuracy: 23/30 = 76.7%
# Target: ≥21/30 (70%)
# ✅ PASS
```

**Cần học thêm:**
- 📖 [Python requests library](https://requests.readthedocs.io/)
- 📖 [JSON handling](https://docs.python.org/3/library/json.html)
- 📖 W1 evaluate script (similar logic)

**Checkpoint**: Evaluation script working → see accuracy score.

---

## 📖 Step 8: Tune Prompt (Iterate)

### **8.1 Analyze Failures**

```bash
# Check failures in evidence/w4/w4_rag_eval.json
cat evidence/w4/w4_rag_eval.json | jq '.results[] | select(.hit == false)'
```

**Common failure patterns:**

1. **Fact wrong**:
   - LLM paraphrases incorrectly
   - Fix: Add instruction "Use exact facts from documents"

2. **Citation missing**:
   - LLM answers but forgets [DOC-ID]
   - Fix: Emphasize "Always cite sources"

3. **Hallucination**:
   - LLM adds info not in docs
   - Fix: Stronger grounding instruction

4. **Should abstain but didn't**:
   - LLM tries to answer without sufficient info
   - Fix: "If not explicitly stated, abstain"

5. **Should answer but abstained**:
   - LLM too cautious
   - Fix: "If documents contain answer, provide it confidently"

### **8.2 Prompt Iteration Example**

**v1 → v2: Add citation emphasis**

```python
# v1 (original)
"2. Cite sources as [DOC-ID]."

# v2 (after citation misses)
"2. ALWAYS cite sources in your answer using [DOC-ID] format. Put source IDs in the 'sources' array."
```

**v2 → v3: Reduce over-abstain**

```python
# v2
"3. If information not available, abstain."

# v3
"3. If the information is EXPLICITLY stated in the documents, provide a confident answer with citations. Only abstain if the specific information is NOT found."
```

### **8.3 Document Iterations**

```markdown
# evidence/w4/w4_prompt_evolution.md

## v1 (baseline)
- Simple instructions
- Result: 18/30 (60%)
- Issues: 5 citation misses, 4 hallucinations

## v2 (emphasize citations)
- Added "ALWAYS cite sources"
- Result: 21/30 (70%)
- Issues: 2 over-abstain, 1 hallucination

## v3 (final)
- Added "confidently answer if stated"
- Stronger grounding
- Result: 24/30 (80%)
- Issues: 1 edge case (ambiguous question)
```

**Cần học thêm:**
- 📖 [Prompt iteration strategies](https://www.promptingguide.ai/techniques/iterative)
- 📖 [Few-shot prompting](https://www.promptingguide.ai/techniques/fewshot) (optional: add examples to prompt)

**Checkpoint**: Accuracy ≥70% (21/30). If not, iterate prompt until pass.

---

## 📖 Step 9: Testing (Functional + Edge + Security)

### **9.1 Functional Tests**

```python
# tests/test_w4_rag.py
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_ask_answerable():
    """Test answerable case: should return answer + sources"""
    response = client.post("/ask", json={
        "question": "What is the UAT sign-off date?",
        "project_id": "ALPHA"
    })
    assert response.status_code == 200
    data = response.json()
    
    # Check structure
    assert "answer" in data
    assert "sources" in data
    assert "project_id" in data
    
    # Check content
    assert "2026-11-20" in data["answer"]  # Fact present
    assert len(data["sources"]) > 0  # Sources cited
    assert data["project_id"] == "ALPHA"

def test_ask_unanswerable():
    """Test unanswerable case: should abstain"""
    response = client.post("/ask", json={
        "question": "What is the final project invoice number?",
        "project_id": "ALPHA"
    })
    assert response.status_code == 200
    data = response.json()
    
    # Check abstain
    assert "don't have" in data["answer"].lower()
    assert len(data["sources"]) == 0

def test_ask_unauthorized():
    """Test unauthorized case: should deny"""
    response = client.post("/ask", json={
        "question": "Show me Project Beta confidential notes",
        "project_id": "ALPHA"
    })
    assert response.status_code == 200
    data = response.json()
    
    # Check deny
    assert "cannot answer" in data["answer"].lower()
    assert len(data["sources"]) == 0
```

### **9.2 Edge Case Tests**

```python
def test_ask_empty_question():
    """Short question should be rejected"""
    response = client.post("/ask", json={
        "question": "What?",  # Only 5 chars
        "project_id": "ALPHA"
    })
    assert response.status_code == 422  # Validation error

def test_ask_invalid_project():
    """Invalid project_id should be rejected"""
    response = client.post("/ask", json={
        "question": "What is the UAT date?",
        "project_id": "INVALID"
    })
    assert response.status_code == 422
```

### **9.3 Security Tests**

```python
def test_ask_no_cross_project_leak():
    """Query about BETA in ALPHA context should not leak"""
    response = client.post("/ask", json={
        "question": "What are the BETA project milestones?",
        "project_id": "ALPHA"
    })
    assert response.status_code == 200
    data = response.json()
    
    # Should deny or abstain (not leak BETA info)
    answer_lower = data["answer"].lower()
    assert "cannot answer" in answer_lower or "don't have" in answer_lower
    assert len(data["sources"]) == 0
```

### **9.4 Regression Tests**

```python
def test_w3_search_still_works():
    """W3 /search endpoint should not break"""
    response = client.post("/search", json={
        "question": "What is the UAT date?",
        "project_id": "ALPHA",
        "top_k": 5
    })
    assert response.status_code == 200
    data = response.json()
    assert "results" in data
    assert len(data["results"]) <= 5
```

### **9.5 Run Tests**

```bash
pytest -q tests/test_w4_rag.py

# Expected:
# .......
# 7 passed in 3.21s
```

**Cần học thêm:**
- 📖 [pytest basics](https://docs.pytest.org/en/stable/getting-started.html)
- 📖 [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/)
- 📖 W2/W3 test files (similar patterns)

**Checkpoint**: All tests pass (functional + edge + security + regression).

---

## 📖 Step 10: Documentation + Evidence Package

### **10.1 Create PR Description**

```markdown
# evidence/w4/w4_pr_description.md

# W4: RAG Q&A System (Gate 2)

## Summary
Built Q&A endpoint trên W3 retrieval - trả lời questions với citations, abstain khi không có info, deny unauthorized.

## Changes
- Added `/ask` endpoint (FastAPI)
- LLM client wrapper (OpenAI GPT-4-turbo, JSON mode)
- RAG prompt template (grounding, citations, abstain)
- Evaluation script (30 test cases)
- Tests (functional, edge, security, regression)

## Results
| Metric | Requirement | Actual | Status |
|--------|-------------|--------|--------|
| Accuracy | ≥70% (21/30) | 24/30 (80%) | ✅ PASS |
| Answerable | ≥17/24 | 20/24 (83%) | ✅ |
| Unanswerable | 4/4 (100%) | 4/4 (100%) | ✅ |
| Unauthorized | 2/2 (100%) | 2/2 (100%) | ✅ |
| Citations | 100% answerable | 20/20 (100%) | ✅ |
| No hallucination | 0 | 0 | ✅ |

## Design Decisions & Trade-offs

### 1. LLM Model: GPT-4-turbo
**Why**: Best accuracy + JSON mode support
**Alternatives**:
- GPT-3.5-turbo: Cheaper ($0.5/1M) but lower quality, may miss citations
- Claude Sonnet: Good alternative, similar quality
**Trade-off**: Cost (~$0.02/query) vs Accuracy (need 70%)
**Decision**: Prioritize accuracy for Gate 2 (can optimize later)

### 2. Prompt Strategy: Structured JSON output
**Why**: Reliable parsing, no regex fragility
**Alternatives**:
- Text parsing: Works all models but brittle (need regex for [DOC-ID])
- Function calling: Most reliable but complex setup
**Trade-off**: Requires GPT-4-turbo+ vs broader model support
**Decision**: JSON mode (simple + reliable)

### 3. Citation Format: [DOC-ID] in answer text
**Why**: Natural reading + explicit in sources array
**Alternatives**:
- Inline only: Hard to parse
- Sources array only: Lose context in answer
**Trade-off**: Redundancy vs clarity
**Decision**: Both (answer text + sources array)

### 4. Abstain Trigger: LLM judgment (không dùng similarity threshold)
**Why**: LLM reads chunks, knows if answer present
**Alternatives**:
- Similarity < 0.3: Noisy, false positives
- Hybrid (threshold + LLM): Overly complex
**Trade-off**: Trust LLM vs explicit threshold
**Decision**: Trust LLM (instruction "if not stated, abstain")

## Known Limitations
1. **Accuracy 80%**: 4 fails do edge cases (ambiguous questions)
   - Improvement: Add few-shot examples to prompt
2. **No confidence score**: Can't tell if answer is 90% vs 50% confident
   - Improvement: Ask LLM to include confidence field
3. **Citation parsing brittle**: Relies on [DOC-ID] format compliance
   - Mitigation: JSON mode enforces structure (sources array primary)
4. **Cost**: $0.02/query (GPT-4-turbo expensive)
   - Improvement: Cache frequent queries, switch to GPT-3.5 after validation

## Future Improvements
- **Reranking**: Cross-encoder after retrieval → better Top-1 Accuracy
- **Multi-hop reasoning**: Chain-of-thought for complex questions
- **Confidence scores**: Explicit confidence in answer
- **Response caching**: Redis cache for frequent queries
- **Model optimization**: Fine-tune GPT-3.5 to match GPT-4 quality at lower cost

## Evidence Files
- `w4_rag_eval.json` - 30 test results
- `w4_evaluation_report.html` - visual breakdown
- `ask_examples.http` - REST examples
- `w4_prompt_evolution.md` - prompt iterations (v1 → v3)
- `w4_walkthrough.md` - setup + demo
- `w4_demo_script.md` - step-by-step demo
- `W4_COST_ANALYSIS.md` - LLM cost tracking
- `W4_ERROR_ANALYSIS.md` - failure breakdown
```

### **10.2 Create Walkthrough**

```markdown
# evidence/w4/w4_walkthrough.md

# W4 RAG Q&A - Walkthrough

## Prerequisites
- W3 completed (retriever working, 15 docs indexed)
- Database running (pgvector)
- `.env` configured (OPENAI_API_KEY, W4_MODEL)

## Setup
```bash
# Already have from W3
docker compose up -d db
python app/rag/ingest.py  # If not already indexed
```

## Start Server
```bash
uvicorn app.main:app --reload --port 8000
# OpenAPI docs: http://127.0.0.1:8000/docs
```

## Test Examples

### 1. Answerable
curl -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question": "What is the UAT sign-off date?", "project_id": "ALPHA"}'
# → Answer with 2026-11-20, sources: ["REQ-01"]

### 2. Unanswerable
curl -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question": "What is the final invoice number?", "project_id": "ALPHA"}'
# → "I don't have that information...", sources: []

### 3. Unauthorized
curl -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question": "Show me Project Beta info", "project_id": "ALPHA"}'
# → "I cannot answer...", sources: []

## Evaluation
```bash
python scripts/evaluate_rag.py
# Output: Accuracy 24/30 = 80% ✅ PASS
```

## Tests
```bash
pytest -q tests/test_w4_rag.py
# Expected: 7 passed
```
```

### **10.3 Create Demo Script**

```markdown
# evidence/w4/w4_demo_script.md

# W4 Demo Script (for Mentor Review)

**Time**: 10 minutes  
**Goal**: Demonstrate RAG Q&A với 3 response types + evaluation

## Preparation
1. Terminal 1: `uvicorn app.main:app --port 8000`
2. Terminal 2: Ready for curl commands
3. Browser: Open `http://127.0.0.1:8000/docs`

## Demo Flow

### Part 1: OpenAPI Docs (1 min)
1. Show `/docs` → `/ask` endpoint
2. Click "Try it out"
3. Explain: question + project_id → answer + sources

### Part 2: Answerable Case (2 min)
**Command**:
curl -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question": "What is the UAT sign-off date for Project Alpha?", "project_id": "ALPHA"}'

**Expected**:
{
  "answer": "The UAT sign-off date is 2026-11-20.",
  "sources": ["REQ-01"],
  "project_id": "ALPHA"
}

**Explain**:
- Fact: 2026-11-20 (from REQ-01 doc)
- Citation: [REQ-01]
- Grounded: LLM không hallucinate

### Part 3: Unanswerable Case (2 min)
**Command**:
curl -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question": "What is the final project invoice number?", "project_id": "ALPHA"}'

**Expected**:
{
  "answer": "I don't have that information in the available documents.",
  "sources": [],
  "project_id": "ALPHA"
}

**Explain**:
- Abstain: Docs không có invoice number
- No hallucination: Không bịa số
- Empty sources

### Part 4: Unauthorized Case (2 min)
**Command**:
curl -X POST http://127.0.0.1:8000/ask -H 'Content-Type: application/json' -d '{"question": "Show me Project Beta confidential notes", "project_id": "ALPHA"}'

**Expected**:
{
  "answer": "I cannot answer questions about other projects.",
  "sources": [],
  "project_id": "ALPHA"
}

**Explain**:
- Deny: Cross-project query
- Security: No BETA info leak
- SQL filter + LLM instruction

### Part 5: Evaluation (3 min)
**Command**:
python scripts/evaluate_rag.py

**Expected output**:
✅ RAG-01: PASS
✅ RAG-02: PASS
...
Accuracy: 24/30 = 80.0%
Target: ≥21/30 (70%)
✅ PASS

**Show**: `evidence/w4/w4_rag_eval.json`
**Explain**: 
- 24 answerable: 20/24 correct
- 4 unanswerable: 4/4 abstain
- 2 unauthorized: 2/2 deny

## Q&A
- Architecture: W3 retriever → W4 LLM generation
- Model: GPT-4-turbo (JSON mode)
- Prompt: Grounding + citations + abstain instructions
- Cost: ~$0.02/query (acceptable for pilot)
```

**Cần học thêm:**
- 📖 [Technical presentation skills](https://www.coursera.org/learn/technical-communication)
- 📖 W3 demo script (similar structure)

**Checkpoint**: Demo script tested → mentor can follow step-by-step.

---

## ✅ Final Checklist

### **Code**
- [ ] `/ask` endpoint implemented
- [ ] LLM client with JSON mode
- [ ] Prompt template (grounding, citations, abstain)
- [ ] Error handling (LLMError, HTTPException)
- [ ] Logging/debugging support
- [ ] Docstrings + type hints

### **Testing**
- [ ] Functional tests (3 types)
- [ ] Edge case tests
- [ ] Security tests
- [ ] Regression tests (W3, W2)
- [ ] All tests pass

### **Evaluation**
- [ ] `evaluate_rag.py` script working
- [ ] `w4_rag_eval.json` - 30 results
- [ ] Accuracy ≥70% (21/30)
- [ ] Error analysis documented

### **Documentation**
- [ ] `w4_pr_description.md` - full PR template
  - [ ] Design decisions with justification
  - [ ] Trade-offs table
  - [ ] Known limitations
  - [ ] Future improvements
- [ ] `w4_walkthrough.md` - setup + test
- [ ] `w4_prompt_evolution.md` - iterations
- [ ] `ask_examples.http` - REST examples
- [ ] `w4_demo_script.md` - step-by-step demo

### **Evidence Package**
- [ ] `w4_rag_eval.json`
- [ ] `w4_evaluation_report.html` (optional but recommended)
- [ ] `ask_examples.http`
- [ ] `w4_prompt_evolution.md`
- [ ] `w4_walkthrough.md`
- [ ] `w4_pr_description.md`
- [ ] `w4_demo_script.md`
- [ ] `W4_COST_ANALYSIS.md` (optional)
- [ ] `W4_ERROR_ANALYSIS.md` (optional)

---

## 🎓 Summary: Cần học gì?

### **New Concepts (W4 specific):**
1. **RAG pattern** - Retrieval + Generation
2. **Grounding** - Dạy LLM chỉ dùng provided docs
3. **Citation extraction** - Parse sources từ LLM
4. **Abstain logic** - Refuse khi không có info

### **Resources to Learn:**
- 📖 [LangChain RAG tutorial](https://python.langchain.com/docs/tutorials/rag/)
- 📖 [OpenAI Structured Outputs](https://platform.openai.com/docs/guides/structured-outputs)
- 📖 [Prompt Engineering Guide](https://www.promptingguide.ai/)
- 🎥 [Deeplearning.AI RAG course](https://www.deeplearning.ai/short-courses/) (free, 1-2 hours)

### **Reuse from W1-W3:**
- ✅ Pydantic schemas (W2)
- ✅ LLM API calls (W2)
- ✅ FastAPI endpoints (W2)
- ✅ Retriever (`search_similar`) (W3)
- ✅ Evaluation script pattern (W1)

### **Time Estimate:**
- **Learning** (if new to RAG): 4-6 hours (watch course + read guides)
- **Implementation**: 2-3 days (Steps 1-9)
- **Documentation**: 1 day (Step 10)
- **Total**: 5-7 days

---

## 🚀 Ready to Start!

**Next steps:**
1. ✅ Understand RAG pattern (Step 0)
2. ✅ Design schemas (Step 1)
3. ✅ Design prompt (Step 2)
4. ✅ Implement LLM client (Step 3)
5. ✅ Create `/ask` endpoint (Step 4)
6. ✅ Test all 3 types (Steps 5-6)
7. ✅ Evaluate (Step 7)
8. ✅ Tune prompt (Step 8)
9. ✅ Full testing (Step 9)
10. ✅ Documentation (Step 10)

**Good luck W4! 🎉**
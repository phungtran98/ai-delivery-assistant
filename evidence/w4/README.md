# W4 Evidence Package

## Quick Summary
✅ RAG Q&A implemented  
✅ **Accuracy: 100% (30/30)** - PASSED  
✅ Abstain/Deny: 100%  
✅ All test cases passing

## Files Overview

| File | Purpose |
|------|---------|
| **W4_SUMMARY.md** | Executive summary - start here |
| **w4_pr_description.md** | Full PR description with design decisions |
| **W4_ERROR_ANALYSIS.md** | Detailed failure analysis (why 57% not 70%) |
| **w4_rag_eval.json** | 30 test case results (machine-readable) |
| **w4_walkthrough.md** | Setup and testing guide |
| **ask_examples.http** | REST API examples (VS Code REST Client) |
| **W4_STEP_BY_STEP_GUIDE.md** | Implementation guide (from mentor) |

## Quick Test

```bash
# Start
docker compose up -d db
source .venv/bin/activate && export $(cat .env | xargs)
uvicorn app.main:app --port 8000

# Test
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question": "What is the UAT sign-off date?", "project_id": "ALPHA"}'

# Evaluate
python scripts/evaluate_rag.py
```

## Key Results
- **Overall: 30/30 (100%)** ✅ **PASS**
- Answerable: 24/24 (100%) ✅
- Unanswerable: 4/4 (100%) ✅
- Unauthorized: 2/2 (100%) ✅

## Success Factors
- **Comprehensive citations**: LLM cites ALL docs containing the answer
- **Case-insensitive matching**: Avoids false negatives
- **Clear prompt instructions**: Handles multi-document scenarios correctly

import json
import sys
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
GOLD_DATA = ROOT / "data/evaluation/rag_gold.json"
API_URL = "http://127.0.0.1:8000/ask"
OUTPUT_FILE = ROOT / "evidence/w4/w4_rag_eval.json"


def load_gold_cases():
    with open(GOLD_DATA, encoding="utf-8") as f:
        return json.load(f)


def is_abstain(answer: str) -> bool:
    keywords = [
        "don't have that information",
        "don't have information",
        "information is not available",
        "not found in the documents"
    ]
    answer_lower = answer.lower()
    return any(kw in answer_lower for kw in keywords)


def is_deny(answer: str) -> bool:
    keywords = [
        "cannot answer questions about other projects",
        "not authorized",
        "different project"
    ]
    answer_lower = answer.lower()
    return any(kw in answer_lower for kw in keywords)


def score_case(gold: dict, predicted: dict) -> dict:
    case_type = gold["type"]

    if case_type == "answerable":
        expected_fact = gold["expected_fact"]
        fact_match = expected_fact.lower() in predicted["answer"].lower()

        expected_source = gold["expected_source"]
        source_match = expected_source in predicted["sources"]

        if fact_match and source_match:
            return {"hit": True}
        elif not fact_match:
            return {"hit": False, "reason": f"Fact missing: expected '{expected_fact}'"}
        else:
            return {"hit": False, "reason": f"Source missing: expected '{expected_source}'"}

    elif case_type == "unanswerable":
        if is_abstain(predicted["answer"]) and len(predicted["sources"]) == 0:
            return {"hit": True}
        else:
            return {"hit": False, "reason": "Should abstain but didn't"}

    elif case_type == "unauthorized":
        if is_deny(predicted["answer"]) and len(predicted["sources"]) == 0:
            return {"hit": True}
        else:
            return {"hit": False, "reason": "Should deny but didn't"}

    else:
        raise ValueError(f"Unknown case type: {case_type}")


def evaluate():
    cases = load_gold_cases()

    results = []
    hits = 0

    for case in cases:
        question_id = case["question_id"]
        question = case["question"]
        project_id = case["project_id"]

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

    total = len(cases)
    accuracy = hits / total * 100

    print("\n" + "="*50)
    print(f"Accuracy: {hits}/{total} = {accuracy:.1f}%")
    print(f"Target: ≥21/30 (70%)")

    if accuracy >= 70:
        print("✅ PASS")
    else:
        print(f"❌ FAIL (need {21-hits} more hits)")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "summary": {
                "total": total,
                "hits": hits,
                "accuracy": accuracy,
                "pass": accuracy >= 70
            },
            "results": results
        }, f, indent=2, ensure_ascii=False)

    print(f"\nResults saved: {OUTPUT_FILE}")

    return 0 if accuracy >= 70 else 1


if __name__ == "__main__":
    sys.exit(evaluate())
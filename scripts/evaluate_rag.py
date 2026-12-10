import json
import sys
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
GOLD_DATA = ROOT / "data/evaluation/rag_gold.json"
MANIFEST = ROOT / "data/documents/manifest.json"
API_URL = "http://127.0.0.1:8000/ask"
OUTPUT_FILE = ROOT / "evidence/w4/w4_rag_eval.json"
PASS_HITS = 26  # Gate 2: >=85% của 30 câu (0.85*30 = 25.5 -> cần >=26)


def load_gold_cases():
    with open(GOLD_DATA, encoding="utf-8") as f:
        return json.load(f)


def load_docs():
    with open(MANIFEST, encoding="utf-8") as f:
        return {d["doc_id"]: {"project_id": d["project_id"], "text": (ROOT / d["path"]).read_text(encoding="utf-8").lower()} for d in json.load(f)}


DOCS = load_docs()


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

        sources = predicted["sources"]
        source_match = gold["expected_source"] in sources  # chỉ để tham khảo, không quyết định hit

        if not fact_match:
            return {"hit": False, "source_match": source_match, "reason": f"Fact missing: expected '{expected_fact}'"}
        if not sources:
            return {"hit": False, "source_match": source_match, "reason": "No source cited"}
        wrong = [s for s in sources if s not in DOCS or DOCS[s]["project_id"] != gold["project_id"]]
        if wrong:
            return {"hit": False, "source_match": source_match, "reason": f"Cited doc not in project {gold['project_id']}: {wrong}"}
        if not any(expected_fact.lower() in DOCS[s]["text"] for s in sources):
            return {"hit": False, "source_match": source_match, "reason": f"Cited docs {sources} do not contain '{expected_fact}'"}
        return {"hit": True, "source_match": source_match}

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
                headers={"X-Allowed-Project": project_id},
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
            "predicted_citations": predicted.get("citations", []),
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
    print(f"Target: ≥{PASS_HITS}/30 (85%)")

    if hits >= PASS_HITS:
        print("✅ PASS")
    else:
        print(f"❌ FAIL (need {PASS_HITS-hits} more hits)")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump({
            "summary": {
                "total": total,
                "hits": hits,
                "accuracy": accuracy,
                "threshold": PASS_HITS,
                "pass": hits >= PASS_HITS
            },
            "results": results
        }, f, indent=2, ensure_ascii=False)

    print(f"\nResults saved: {OUTPUT_FILE}")

    return 0 if hits >= PASS_HITS else 1


if __name__ == "__main__":
    sys.exit(evaluate())
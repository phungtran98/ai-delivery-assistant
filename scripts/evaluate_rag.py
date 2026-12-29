import json
import os
import sys
from pathlib import Path
import requests
import re
from collections import Counter
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.report_auth import ReportActor, demo_token, local_demo_enabled

GOLD_DATA = ROOT / "data/evaluation/rag_gold.json"
MANIFEST = ROOT / "data/documents/manifest.json"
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


def tokenize(text: str) -> set:
    """Tokenize text into lowercase words for F1 calculation"""
    return set(re.findall(r'\w+', text.lower()))


def calculate_f1(predicted: set, expected: set) -> dict:
    """Calculate precision, recall, F1 for set comparison"""
    if len(predicted) == 0 and len(expected) == 0:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}
    if len(predicted) == 0:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    if len(expected) == 0:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    true_positive = len(predicted & expected)
    precision = true_positive / len(predicted) if len(predicted) > 0 else 0.0
    recall = true_positive / len(expected) if len(expected) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return {"precision": precision, "recall": recall, "f1": f1}


def score_case(gold: dict, predicted: dict) -> dict:
    case_type = gold["type"]

    if case_type == "answerable":
        expected_fact = gold["expected_fact"]
        fact_match = expected_fact.lower() in predicted["answer"].lower()

        sources = predicted["sources"]
        source_match = gold["expected_source"] in sources  # chỉ để tham khảo, không quyết định hit

        # Calculate answer F1 (token-based)
        expected_tokens = tokenize(expected_fact)
        answer_tokens = tokenize(predicted["answer"])
        answer_metrics = calculate_f1(answer_tokens, expected_tokens)

        # Calculate citation F1 (set-based: predicted sources vs expected source)
        predicted_sources = set(sources)
        expected_sources = {gold["expected_source"]}
        citation_metrics = calculate_f1(predicted_sources, expected_sources)

        # Calculate citation correctness (all cited docs contain the fact)
        docs_with_fact = [s for s in sources if s in DOCS and expected_fact.lower() in DOCS[s]["text"]]
        citation_correctness = len(docs_with_fact) / len(sources) if sources else 0.0

        result = {
            "source_match": source_match,
            "answer_f1": answer_metrics["f1"],
            "answer_precision": answer_metrics["precision"],
            "answer_recall": answer_metrics["recall"],
            "citation_f1": citation_metrics["f1"],
            "citation_precision": citation_metrics["precision"],
            "citation_recall": citation_metrics["recall"],
            "citation_correctness": citation_correctness,
            "num_sources_cited": len(sources)
        }

        if not fact_match:
            result["hit"] = False
            result["reason"] = f"Fact missing: expected '{expected_fact}'"
            return result
        if not sources:
            result["hit"] = False
            result["reason"] = "No source cited"
            return result
        wrong = [s for s in sources if s not in DOCS or DOCS[s]["project_id"] != gold["project_id"]]
        if wrong:
            result["hit"] = False
            result["reason"] = f"Cited doc not in project {gold['project_id']}: {wrong}"
            return result
        if not any(expected_fact.lower() in DOCS[s]["text"] for s in sources):
            result["hit"] = False
            result["reason"] = f"Cited docs {sources} do not contain '{expected_fact}'"
            return result
        result["hit"] = True
        return result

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
    load_dotenv(ROOT / ".env")
    api_url = os.environ.get("DELIVERY_API_URL", "http://127.0.0.1:8000").rstrip("/") + "/ask"
    cases = load_gold_cases()
    projects = {case["project_id"] for case in cases}
    tokens = {
        project: demo_token(ReportActor(project, "member")) if local_demo_enabled() else os.environ[f"W7_EVAL_{project}_TOKEN"]
        for project in projects
    }

    results = []
    hits = 0

    # Accumulators for F1 metrics
    answer_f1_scores = []
    citation_f1_scores = []
    citation_precision_scores = []
    citation_recall_scores = []
    citation_correctness_scores = []

    for case in cases:
        question_id = case["question_id"]
        question = case["question"]
        project_id = case["project_id"]

        try:
            response = requests.post(
                api_url,
                json={"question": question, "project_id": project_id},
                headers={"Authorization": f"Bearer {tokens[project_id]}"},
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

        # Collect F1 metrics for answerable cases
        if case["type"] == "answerable":
            answer_f1_scores.append(score.get("answer_f1", 0.0))
            citation_f1_scores.append(score.get("citation_f1", 0.0))
            citation_precision_scores.append(score.get("citation_precision", 0.0))
            citation_recall_scores.append(score.get("citation_recall", 0.0))
            citation_correctness_scores.append(score.get("citation_correctness", 0.0))

        if score["hit"]:
            hits += 1
            print(f"✅ {question_id}: PASS")
        else:
            reason = score.get("reason", "Unknown")
            print(f"❌ {question_id}: FAIL - {reason}")

    total = len(cases)
    accuracy = hits / total * 100

    # Calculate aggregate F1 metrics
    avg_answer_f1 = sum(answer_f1_scores) / len(answer_f1_scores) if answer_f1_scores else 0.0
    avg_citation_f1 = sum(citation_f1_scores) / len(citation_f1_scores) if citation_f1_scores else 0.0
    avg_citation_precision = sum(citation_precision_scores) / len(citation_precision_scores) if citation_precision_scores else 0.0
    avg_citation_recall = sum(citation_recall_scores) / len(citation_recall_scores) if citation_recall_scores else 0.0
    avg_citation_correctness = sum(citation_correctness_scores) / len(citation_correctness_scores) if citation_correctness_scores else 0.0

    print("\n" + "="*50)
    print(f"Accuracy: {hits}/{total} = {accuracy:.1f}%")
    print(f"Target: ≥{PASS_HITS}/30 (85%)")
    print("\n" + "="*50)
    print("F1 METRICS (answerable cases only):")
    print(f"Answer F1:              {avg_answer_f1:.3f}")
    print(f"Citation F1:            {avg_citation_f1:.3f}")
    print(f"Citation Precision:     {avg_citation_precision:.3f}")
    print(f"Citation Recall:        {avg_citation_recall:.3f}")
    print(f"Citation Correctness:   {avg_citation_correctness:.3f}")
    print("="*50)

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
                "pass": hits >= PASS_HITS,
                "f1_metrics": {
                    "avg_answer_f1": avg_answer_f1,
                    "avg_citation_f1": avg_citation_f1,
                    "avg_citation_precision": avg_citation_precision,
                    "avg_citation_recall": avg_citation_recall,
                    "avg_citation_correctness": avg_citation_correctness,
                    "num_answerable_cases": len(answer_f1_scores)
                }
            },
            "results": results
        }, f, indent=2, ensure_ascii=False)

    print(f"\nResults saved: {OUTPUT_FILE}")

    return 0 if hits >= PASS_HITS else 1


if __name__ == "__main__":
    sys.exit(evaluate())

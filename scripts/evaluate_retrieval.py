"""
Evaluate Recall@5 on retrieval gold set
Run: python scripts/evaluate_retrieval.py
"""
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

# Setup
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
load_dotenv(root / ".env")

from app.rag.retriever import search_similar

# Config
GOLD_FILE = root / "data/evaluation/retrieval_gold.json"
OUTPUT_FILE = root / "evidence/w3/w3_retrieval_eval.json"
GATE_THRESHOLD = 16  # 80% of 20


def evaluate_retrieval():
    """
    Evaluate Recall@5 on 20 gold queries

    Hit rule: ANY relevant_doc_id in top-5 retrieved doc_ids
    Pass: ≥ 16/20 (80%)
    """
    print("📂 Loading gold cases...")
    gold_cases = json.loads(GOLD_FILE.read_text(encoding="utf-8"))
    print(f"   Found {len(gold_cases)} queries")

    results = []
    hits = 0
    errors = 0

    print("\n🔍 Running evaluation...\n")

    for case in gold_cases:
        query_id = case["query_id"]
        question = case["question"]
        project_id = case["project_id"]
        relevant_docs = set(case["relevant_doc_ids"])

        print(f"{query_id} ({project_id}): {question[:50]}...")

        # Search
        try:
            search_results = search_similar(question, project_id, top_k=5)
            retrieved_ids = [r["doc_id"] for r in search_results]  # ordered: index 0 = rank 1
            retrieved_docs = set(retrieved_ids)

            # Check hit: ANY overlap between relevant and retrieved
            hit = bool(relevant_docs & retrieved_docs)

            # Rank of the first relevant doc (1-based); None if not in top-5
            rank = next((i + 1 for i, d in enumerate(retrieved_ids) if d in relevant_docs), None)
            reciprocal_rank = 1 / rank if rank else 0.0

            if hit:
                hits += 1
                print(f"  ✅ HIT - Found: {relevant_docs & retrieved_docs}")
            else:
                print(f"  ❌ MISS - Expected: {relevant_docs}, Got: {retrieved_docs}")

            results.append({
                "query_id": query_id,
                "question": question,
                "project_id": project_id,
                "relevant_docs": list(relevant_docs),
                "retrieved_docs": retrieved_ids,
                "top_doc": search_results[0]["doc_id"] if search_results else None,
                "top_similarity": search_results[0]["similarity"] if search_results else 0.0,
                "rank": rank,
                "reciprocal_rank": reciprocal_rank,
                "hit": hit,
            })

        except Exception as e:
            print(f"  ⚠️  ERROR: {e}")
            errors += 1
            results.append({
                "query_id": query_id,
                "question": question,
                "project_id": project_id,
                "relevant_docs": list(relevant_docs),
                "retrieved_docs": [],
                "error": str(e),
                "rank": None,
                "reciprocal_rank": 0.0,
                "hit": False,
            })

    # Calculate metrics
    total = len(gold_cases)
    recall_at_5 = hits / total if total > 0 else 0.0
    passed = hits >= GATE_THRESHOLD
    top1_hits = sum(1 for r in results if r.get("rank") == 1)
    top1_accuracy = top1_hits / total if total > 0 else 0.0
    mrr = sum(r.get("reciprocal_rank", 0.0) for r in results) / total if total > 0 else 0.0

    # Save results
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    output = {
        "total": total,
        "hits": hits,
        "misses": total - hits - errors,
        "errors": errors,
        "recall_at_5": recall_at_5,
        "top1_hits": top1_hits,
        "top1_accuracy": top1_accuracy,
        "mrr": mrr,
        "threshold": GATE_THRESHOLD,
        "pass": passed,
        "results": results
    }
    OUTPUT_FILE.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")

    # Print summary
    print("\n" + "=" * 60)
    print("📊 EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Total queries:    {total}")
    print(f"Hits:             {hits}")
    print(f"Misses:           {total - hits - errors}")
    print(f"Errors:           {errors}")
    print(f"Recall@5:         {hits}/{total} = {recall_at_5:.1%}")
    print(f"Top-1 accuracy:   {top1_hits}/{total} = {top1_accuracy:.1%}")
    print(f"MRR (top-5):      {mrr:.3f}")
    print(f"Threshold:        ≥{GATE_THRESHOLD}/{total} ({GATE_THRESHOLD / total:.0%})")
    print(f"Result:           {'✅ PASS' if passed else '❌ FAIL'}")
    print("=" * 60)

    # Print misses
    misses = [r for r in results if not r["hit"] and "error" not in r]
    if misses:
        print(f"\n❌ Missed queries ({len(misses)}):")
        for m in misses:
            print(f"\n  {m['query_id']}: {m['question']}")
            print(f"    Expected: {m['relevant_docs']}")
            print(f"    Got:      {m['retrieved_docs']}")
            if m.get('top_doc'):
                print(f"    Top:      {m['top_doc']} (sim={m['top_similarity']:.3f})")

    print(f"\n💾 Results saved to: {OUTPUT_FILE}")

    # Exit code for CI
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    evaluate_retrieval()
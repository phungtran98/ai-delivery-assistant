"""
Demo F1 metrics with real gold cases
Run: python scripts/demo_f1_on_gold.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate_rag import tokenize, calculate_f1

ROOT = Path(__file__).resolve().parent.parent
GOLD_FILE = ROOT / "data/evaluation/rag_gold.json"

def demo_scenarios():
    """Demo F1 với các scenarios từ gold cases"""

    print("=" * 70)
    print("DEMO F1 METRICS - Real Gold Cases")
    print("=" * 70)

    # Load gold cases
    with open(GOLD_FILE, encoding="utf-8") as f:
        gold_cases = json.load(f)

    # Pick some interesting cases
    demo_cases = [
        {
            "name": "RAG-01: What is the UAT sign-off date?",
            "expected_fact": "2026-11-20",
            "expected_source": "REQ-01",
            "scenarios": [
                {
                    "desc": "Perfect: đúng fact, đúng nguồn",
                    "answer": "2026-11-20",
                    "sources": ["REQ-01"]
                },
                {
                    "desc": "Overciting: đúng fact, cite 5 nguồn",
                    "answer": "2026-11-20",
                    "sources": ["REQ-01", "REQ-04", "TEC-02", "PM-03", "TEC-05"]
                },
                {
                    "desc": "Wrong source: đúng fact, sai nguồn",
                    "answer": "2026-11-20",
                    "sources": ["TEC-02"]
                },
                {
                    "desc": "Verbose: đúng fact nhưng answer dài",
                    "answer": "The UAT sign-off date is 2026-11-20.",
                    "sources": ["REQ-01"]
                },
                {
                    "desc": "Wrong: sai fact",
                    "answer": "2026-12-08",
                    "sources": ["REQ-01"]
                }
            ]
        },
        {
            "name": "RAG-03: What is the primary delivery risk?",
            "expected_fact": "staging access delays",
            "expected_source": "REQ-03",
            "scenarios": [
                {
                    "desc": "Perfect: full answer",
                    "answer": "staging access delays",
                    "sources": ["REQ-03"]
                },
                {
                    "desc": "Partial: thiếu 'staging'",
                    "answer": "access delays",
                    "sources": ["REQ-03"]
                },
                {
                    "desc": "Verbose: đúng nhưng dài",
                    "answer": "The primary delivery risk is staging access delays.",
                    "sources": ["REQ-03"]
                }
            ]
        }
    ]

    for case in demo_cases:
        print(f"\n{'=' * 70}")
        print(f"📋 {case['name']}")
        print(f"   Expected fact: '{case['expected_fact']}'")
        print(f"   Expected source: {case['expected_source']}")
        print(f"{'=' * 70}\n")

        for scenario in case['scenarios']:
            print(f"  🔸 {scenario['desc']}")
            print(f"     Answer: '{scenario['answer']}'")
            print(f"     Sources: {scenario['sources']}")

            # Calculate Answer F1
            expected_tokens = tokenize(case['expected_fact'])
            answer_tokens = tokenize(scenario['answer'])
            answer_metrics = calculate_f1(answer_tokens, expected_tokens)

            # Calculate Citation F1
            predicted_sources = set(scenario['sources'])
            expected_sources = {case['expected_source']}
            citation_metrics = calculate_f1(predicted_sources, expected_sources)

            # Binary hit (simplified)
            fact_match = case['expected_fact'].lower() in scenario['answer'].lower()
            source_match = case['expected_source'] in scenario['sources']
            binary_hit = fact_match and source_match

            print(f"     Binary: {'✅ PASS' if binary_hit else '❌ FAIL'}")
            print(f"     Answer F1:    {answer_metrics['f1']:.3f} (P={answer_metrics['precision']:.2f}, R={answer_metrics['recall']:.2f})")
            print(f"     Citation F1:  {citation_metrics['f1']:.3f} (P={citation_metrics['precision']:.2f}, R={citation_metrics['recall']:.2f})")
            print()


def compare_scenarios():
    """So sánh các scenarios có cùng binary result"""

    print("\n" + "=" * 70)
    print("SO SÁNH: Binary giống nhau nhưng F1 khác nhau")
    print("=" * 70 + "\n")

    scenarios = [
        {
            "name": "Scenario A: Cite 1 nguồn đúng",
            "answer": "2026-11-20",
            "sources": ["REQ-01"],
            "expected_fact": "2026-11-20",
            "expected_source": "REQ-01"
        },
        {
            "name": "Scenario B: Cite 5 nguồn (overciting)",
            "answer": "2026-11-20",
            "sources": ["REQ-01", "REQ-04", "TEC-02", "PM-03", "TEC-05"],
            "expected_fact": "2026-11-20",
            "expected_source": "REQ-01"
        }
    ]

    print("Cả 2 scenarios đều:")
    print("  - Đúng fact: '2026-11-20'")
    print("  - Expected source 'REQ-01' có trong sources")
    print("  → Binary: ✅ PASS\n")

    for scenario in scenarios:
        expected_tokens = tokenize(scenario['expected_fact'])
        answer_tokens = tokenize(scenario['answer'])
        answer_metrics = calculate_f1(answer_tokens, expected_tokens)

        predicted_sources = set(scenario['sources'])
        expected_sources = {scenario['expected_source']}
        citation_metrics = calculate_f1(predicted_sources, expected_sources)

        print(f"  {scenario['name']}:")
        print(f"    Sources: {scenario['sources']}")
        print(f"    Citation Precision: {citation_metrics['precision']:.3f}")
        print(f"    Citation Recall:    {citation_metrics['recall']:.3f}")
        print(f"    Citation F1:        {citation_metrics['f1']:.3f}")
        print()

    print("  💡 F1 cho thấy scenario B đang overciting (Precision=0.2)")
    print("     → Có thể cải thiện bằng cách chỉ cite 1-2 nguồn chính\n")


def show_metrics_interpretation():
    """Giải thích cách đọc metrics"""

    print("=" * 70)
    print("CÁCH ĐỌC F1 METRICS")
    print("=" * 70 + "\n")

    interpretations = [
        {
            "metrics": "Answer F1 = 1.0, Citation F1 = 1.0",
            "meaning": "Perfect! Đúng fact, đúng nguồn, không thừa không thiếu"
        },
        {
            "metrics": "Answer F1 = 1.0, Citation F1 = 0.33",
            "meaning": "Đúng fact nhưng overciting (cite nhiều nguồn khi chỉ cần 1)"
        },
        {
            "metrics": "Answer F1 = 0.8, Citation F1 = 1.0",
            "meaning": "Cite đúng nguồn nhưng answer thiếu ~20% thông tin"
        },
        {
            "metrics": "Answer F1 = 1.0, Citation F1 = 0.0",
            "meaning": "Đúng fact nhưng cite sai nguồn hoàn toàn"
        },
        {
            "metrics": "Answer Precision = 1.0, Recall = 0.67",
            "meaning": "100% từ trả lời là đúng, nhưng thiếu 33% từ cần trả lời"
        },
        {
            "metrics": "Citation Precision = 0.2, Recall = 1.0",
            "meaning": "Cite đủ nguồn cần thiết nhưng thừa 80% (cite 5 khi cần 1)"
        }
    ]

    for interp in interpretations:
        print(f"  📊 {interp['metrics']}")
        print(f"     → {interp['meaning']}\n")


if __name__ == "__main__":
    demo_scenarios()
    compare_scenarios()
    show_metrics_interpretation()

    print("=" * 70)
    print("✅ Demo completed")
    print("=" * 70)
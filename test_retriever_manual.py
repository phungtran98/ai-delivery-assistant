#!/usr/bin/env python3
"""
Manual test for retriever
Run: python test_retriever_manual.py
"""
import os
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# Load .env
from dotenv import load_dotenv
load_dotenv(ROOT / ".env", override=True)

# Import after env loaded
from app.rag.retriever import search_similar

print("=" * 60)
print("🧪 TESTING RETRIEVER")
print("=" * 60)

# Test 1: Search trong ALPHA
print("\n[Test 1] ALPHA project isolation")
print("-" * 60)
try:
    results = search_similar("What is the UAT date for ALPHA?", "ALPHA", top_k=5)
    print(f"✓ Found {len(results)} results")
    print(f"✓ Projects: {set(r['project_id'] for r in results)}")
    print(f"✓ Results: {results}")


    assert len(results) <= 5, f"Too many results: {len(results)}"
    assert all(r["project_id"] == "ALPHA" for r in results), "Found non-ALPHA docs!"

    print("✅ PASS - All results from ALPHA only")
except Exception as e:
    print(f"❌ FAIL - {e}")
    sys.exit(1)

# Test 2: Search trong BETA
print("\n[Test 2] BETA project isolation")
print("-" * 60)
try:
    results = search_similar("release date", "BETA", top_k=3)
    print(f"✓ Found {len(results)} results")

    assert len(results) <= 3, f"Too many results: {len(results)}"
    assert all(r["project_id"] == "BETA" for r in results), "Found non-BETA docs!"

    print("✅ PASS - All results from BETA only")
except Exception as e:
    print(f"❌ FAIL - {e}")
    sys.exit(1)

# Test 3: Check similarity scores
print("\n[Test 3] Similarity scores and sorting")
print("-" * 60)
try:
    results = search_similar("test query", "GAMMA", top_k=5)

    print("Top 5 results:")
    for i, r in enumerate(results, 1):
        print(f"  {i}. {r['doc_id']:7} - similarity: {r['similarity']:.3f}")

    # Check sorted descending
    if len(results) > 1:
        similarities = [r['similarity'] for r in results]
        assert similarities == sorted(similarities, reverse=True), "Not sorted!"

    print("✅ PASS - Results sorted by similarity (descending)")
except Exception as e:
    print(f"❌ FAIL - {e}")
    sys.exit(1)

# Test 4: Top result relevance
print("\n[Test 4] Retrieval relevance")
print("-" * 60)
try:
    query = "What is the UAT sign-off date for Project Alpha?"
    results = search_similar(query, "ALPHA", top_k=1)

    if results:
        top = results[0]
        print(f"Query: {query}")
        print(f"Top result: {top['doc_id']} (similarity: {top['similarity']:.3f})")
        print(f"Preview: {top['text'][:80]}...")

        # REQ-04 or REQ-01 should be top for UAT query
        assert top['doc_id'] in ['REQ-04', 'REQ-01'], f"Unexpected top doc: {top['doc_id']}"
        assert top['similarity'] > 0.5, f"Low similarity: {top['similarity']}"

        print("✅ PASS - Retrieved relevant document")
    else:
        raise AssertionError("No results returned!")
except Exception as e:
    print(f"❌ FAIL - {e}")
    sys.exit(1)

# Test 5: Empty results handling
print("\n[Test 5] Edge case - top_k limit")
print("-" * 60)
try:
    results = search_similar("test", "ALPHA", top_k=10)
    print(f"✓ Requested top_k=10, got {len(results)} results")

    # Should return at most 5 (only 5 ALPHA docs)
    assert len(results) <= 5, f"More results than docs in project!"

    print("✅ PASS - Respects available documents")
except Exception as e:
    print(f"❌ FAIL - {e}")
    sys.exit(1)

# Summary
print("\n" + "=" * 60)
print("🎉 ALL TESTS PASSED!")
print("=" * 60)
print("\n✅ Retriever is working correctly:")
print("   - Project isolation: OK")
print("   - Similarity sorting: OK")
print("   - Retrieval relevance: OK")
print("   - Edge cases: OK")
print("\n🚀 Ready for FastAPI endpoint integration!")
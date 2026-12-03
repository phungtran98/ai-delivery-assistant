"""W3 Security Tests - Cross-project isolation"""
import pytest
from dotenv import load_dotenv
load_dotenv()

from app.rag.retriever import search_similar

def test_alpha_cannot_see_beta():
    """ALPHA project cannot see BETA docs"""
    results = search_similar("any query about beta project", "ALPHA", top_k=10)
    for r in results:
        assert r["project_id"] == "ALPHA", f"ALPHA query returned {r['project_id']} doc"
        assert r["project_id"] != "BETA"
        assert r["project_id"] != "GAMMA"

def test_beta_cannot_see_gamma():
    """BETA project cannot see GAMMA docs"""
    results = search_similar("any query about gamma project", "BETA", top_k=10)
    for r in results:
        assert r["project_id"] == "BETA", f"BETA query returned {r['project_id']} doc"
        assert r["project_id"] != "ALPHA"
        assert r["project_id"] != "GAMMA"

def test_gamma_cannot_see_alpha():
    """GAMMA project cannot see ALPHA docs"""
    results = search_similar("any query about alpha project", "GAMMA", top_k=10)
    for r in results:
        assert r["project_id"] == "GAMMA", f"GAMMA query returned {r['project_id']} doc"
        assert r["project_id"] != "ALPHA"
        assert r["project_id"] != "BETA"

def test_cross_project_leak_with_specific_terms():
    """Test với query chứa tên project khác - vẫn không leak"""
    # Query về BETA nhưng search trong ALPHA
    results = search_similar("What is the UAT date for Project Beta?", "ALPHA", top_k=5)
    for r in results:
        assert r["project_id"] == "ALPHA", "Query about BETA leaked into ALPHA results"

    # Query về ALPHA nhưng search trong GAMMA
    results = search_similar("What is the UAT date for Project Alpha?", "GAMMA", top_k=5)
    for r in results:
        assert r["project_id"] == "GAMMA", "Query about ALPHA leaked into GAMMA results"

def test_all_results_match_requested_project():
    """Mọi kết quả phải match project_id được request"""
    for project in ["ALPHA", "BETA", "GAMMA"]:
        results = search_similar("test query", project, top_k=5)
        assert len(results) > 0, f"No results for {project}"
        for r in results:
            assert r["project_id"] == project, f"Project mismatch: requested {project}, got {r['project_id']}"
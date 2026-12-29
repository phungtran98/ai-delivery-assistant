from app import auth_seed


def test_alpha_seed_fixtures_match_w7_demo():
    rows = {username: (actor_id, project_id, role) for username, actor_id, project_id, role in auth_seed.SEEDS}
    assert rows["alpha-author"] == ("alpha-author", "ALPHA", "member")
    assert rows["alpha-pm"] == ("alpha-reviewer", "ALPHA", "pm")


def test_seed_skips_existing_user(monkeypatch):
    import psycopg

    calls = []

    def fake_create(username, password, *, actor_id, project_id, role, audit_projects=()):
        calls.append(username)
        if username == "alpha-pm":
            raise psycopg.errors.UniqueViolation("duplicate username")
        return None

    monkeypatch.setattr(auth_seed, "create_user", fake_create)
    created = auth_seed.seed_alpha_training_users(password="x" * 8)
    assert created == ("alpha-author",)
    assert calls == ["alpha-author", "alpha-pm"]
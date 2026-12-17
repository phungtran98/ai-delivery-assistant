import pytest
from app.agent import context


def test_set_and_get_allowed_project():
    context.set_allowed_project("ALPHA")
    assert context.get_allowed_project() == "ALPHA"
    context.set_allowed_project(None)


def test_get_without_set_raises():
    context.set_allowed_project(None)
    with pytest.raises(RuntimeError, match="allowed_project"):
        context.get_allowed_project()

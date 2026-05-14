"""Tests that SCOPE_COLLECTION_MAP is internally consistent."""


def test_all_scope_map_keys_use_read_suffix() -> None:
    from app.rag.retriever import SCOPE_COLLECTION_MAP

    for scope in SCOPE_COLLECTION_MAP:
        assert scope.endswith(":read"), f"Scope {scope!r} should end with ':read'"


def test_scope_collection_map_covers_all_three_sources() -> None:
    from app.rag.retriever import SCOPE_COLLECTION_MAP

    assert "codebase:read" in SCOPE_COLLECTION_MAP
    assert "confluence:read" in SCOPE_COLLECTION_MAP
    assert "jira:read" in SCOPE_COLLECTION_MAP


def test_scope_collection_map_values_are_non_empty_strings() -> None:
    from app.rag.retriever import SCOPE_COLLECTION_MAP

    for scope, collection in SCOPE_COLLECTION_MAP.items():
        assert isinstance(collection, str), f"Collection for {scope!r} must be a string"
        assert collection, f"Collection for {scope!r} must not be empty"

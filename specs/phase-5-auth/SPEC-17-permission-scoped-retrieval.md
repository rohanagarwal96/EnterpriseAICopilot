# SPEC-17: Permission-Scoped RAG Retrieval

## Goal
Extend the RAG retriever from SPEC-09 to enforce the user's allowed scopes
when querying the vector DB. A user with `codebase:read` but not
`confluence:read` should never receive Confluence chunks in their context
window, even if semantically similar content exists there.

## Dependencies
- SPEC-09 (retriever module)
- SPEC-16 (UserContext with scopes available on every request)

## Scope
- Update `backend/app/rag/retriever.py` to accept scopes from `UserContext`
- Scope-to-collection mapping: which scopes unlock which Qdrant collections
- Verify that all existing retriever tests still pass with scope filtering
- Update the `/api/chat` route to pass user scopes into the agent context
- Integration test confirming out-of-scope chunks are never returned

## Out of Scope
- Adding new collections beyond `codebase` (Confluence collection added in SPEC-11 flow)
- Row-level security within a collection (all chunks in `codebase` are readable by anyone with `codebase:read`)

## Acceptance Criteria
1. A user with only `codebase:read` scope cannot retrieve chunks tagged `confluence:read`
2. A user with `codebase:read,confluence:read` retrieves chunks from both sources
3. Passing an empty `scopes` list returns zero results
4. Existing retriever unit tests still pass unchanged
5. `pytest tests/unit/test_permission_retrieval.py -v` passes

## Technical Design

### Scope-to-Collection Mapping
```python
SCOPE_COLLECTION_MAP: dict[str, str] = {
    "codebase:read": "codebase",
    "confluence:read": "confluence",
    "jira:read": "jira",
}
```

### Updated retrieve() signature
```python
async def retrieve(
    query: str,
    scopes: list[str],          # from UserContext.scopes
    top_k: int = 8,
) -> list[RetrievedChunk]:

    # Determine which collections to query
    allowed_collections = [
        SCOPE_COLLECTION_MAP[s]
        for s in scopes
        if s in SCOPE_COLLECTION_MAP
    ]

    if not allowed_collections:
        return []

    # Query each allowed collection and merge results
    all_chunks: list[RetrievedChunk] = []
    per_collection_k = max(top_k // len(allowed_collections), 2)

    for collection in allowed_collections:
        chunks = await _retrieve_from_collection(
            query=query,
            collection=collection,
            top_k=per_collection_k,
        )
        all_chunks.extend(chunks)

    # Re-rank merged results by score, return top_k
    return sorted(all_chunks, key=lambda c: c.score, reverse=True)[:top_k]
```

### Agent Context Update
In `backend/app/agent/core.py`, pass user scopes into the agent's system context
so tools know which collections to query:

```python
def build_agent(session_id: str, user_token: str, user_scopes: list[str]):
    tools = get_tools(user_token=user_token, user_scopes=user_scopes)
    ...
```

### Chat Route Update
```python
@router.post("/chat")
async def chat(request: ChatRequest, user: UserContext = CurrentUser):
    agent = build_agent(
        session_id=request.session_id,
        user_token=user.raw_token,
        user_scopes=user.scopes,    # ← new
    )
```

## Test Plan

`tests/unit/test_permission_retrieval.py`:
- Assert user with `codebase:read` only gets codebase chunks (mocked Qdrant)
- Assert user with both scopes gets chunks from both collections
- Assert empty scopes returns empty list
- Assert unknown scopes are ignored gracefully

`tests/unit/test_scope_collection_map.py`:
- Assert all defined scopes map to valid collection names
- Assert `SCOPE_COLLECTION_MAP` stays in sync with actual Qdrant collections

## Files Created / Modified
```
backend/
├── app/
│   ├── rag/
│   │   └── retriever.py      (updated — scope-based multi-collection query)
│   └── agent/
│       ├── core.py            (updated — scopes passed to tool builder)
│       └── tools.py           (updated — scopes passed to retrieve calls)
│   └── api/
│       └── routes/
│           └── chat.py        (updated — pass user_scopes to build_agent)
└── tests/
    └── unit/
        ├── test_permission_retrieval.py  (new)
        └── test_scope_collection_map.py  (new)
```

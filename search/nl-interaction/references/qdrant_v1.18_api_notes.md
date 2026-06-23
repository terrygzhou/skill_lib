# Qdrant v1.18 API Changes

## Key Breaking Changes (vs v1.7)

### Search → Query Points
```python
# OLD (v1.7)
hits = client.search(collection_name="...", query_vector=vec, limit=10)

# NEW (v1.18)
hits = client.query_points(collection_name="...", query=vec, limit=10)
# Returns QueryResponse; access via hits.points
```

### Upsert with explicit IDs
```python
# v1.18 requires explicit 'id' field in PointStruct
from qdrant_client.models import PointStruct
from uuid import uuid4

point = PointStruct(
    id=str(uuid4()),  # REQUIRED in v1.18
    vector=[0.1, 0.2, ...],
    payload={"key": "value"}
)
client.upsert(collection_name="...", points=[point])
```

### Delete by IDs
```python
# v1.18: pass list of IDs directly
client.delete(
    collection_name="...",
    points_selector=["uuid-1", "uuid-2"]
)
```

## Scroll API
```python
# Get points with pagination
recs, next_offset = client.scroll(
    collection_name="personal_kb",
    limit=200,
    offset=None,  # Use previous next_offset for pagination
    with_payload=True
)

# Scroll continues until next_offset is None or recs is empty
```

## Embedding Model Compatibility
- **BGE-small-en-v1.5**: 384-dim, used by AnythingLLM and `qdrant-nl-interaction`
- **all-MiniLM-L6-v2**: 384-dim, used by `personal-kb` capture.py
- **DO NOT MIX**: Different models produce vectors in different spaces. Cosine scores between mixed models are meaningless.

## Performance Notes
- CPU embedding: ~1-2s per batch of 100 chunks on BGE-small
- Embedder reload cost: ~2s cold start per process invocation
- For batch operations, load embedder once and reuse across all items
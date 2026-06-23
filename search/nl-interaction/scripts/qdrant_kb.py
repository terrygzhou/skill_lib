#!/usr/bin/env python3
"""Natural language Qdrant personal_kb — embed on CPU, search/write locally."""
import argparse
import uuid
from datetime import datetime, timezone

from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, Filter, MatchValue, VectorParams, Distance
from sentence_transformers import SentenceTransformer

COLLECTION = "personal_kb"
COLLECTION_NAME = COLLECTION  # alias for compatibility
MODEL_NAME = "BAAI/bge-small-en-v1.5"

client = QdrantClient("http://localhost:6333")
model = SentenceTransformer(MODEL_NAME, device="cpu")


def get_embedding(text: str) -> list[float]:
    return model.encode(text).tolist()


def search(query: str, limit: int = 10, threshold: float = 0.2):
    vec = get_embedding(query)
    result = client.query_points(collection_name=COLLECTION, query=vec,
                                 limit=limit, score_threshold=threshold, with_payload=True)
    hits = result.points or []
    if not hits:
        print("No results above threshold.")
        return
    print(f"\nQuery: {query}")
    print(f"Found {len(hits)} results (threshold={threshold}):\n")
    for i, h in enumerate(hits, 1):
        p = h.payload
        score = f"{h.score:.4f}"
        title = p.get("source_title", p.get("title", ""))
        source = p.get("source_url", p.get("source", ""))
        tags = ", ".join(p.get("tags", []))
        snippet = (p.get("content_snippet", p.get("content", "")) or "")[:300]
        print(f"[{i}] score={score}  tags=[{tags}]")
        if title:
            print(f"    {title}")
        if source:
            print(f"    {source}")
        print(f"    {snippet}...")
        print()


def add(text: str, source: str = "", tags: list[str] | None = None, title: str = ""):
    vec = get_embedding(text)
    payload = {"source": "manual", "content": text, "content_snippet": text[:500],
               "captured_at": datetime.now(timezone.utc).isoformat(),
               "tags": tags or [], "chunk_index": 0, "total_chunks": 1}
    if source:
        payload["source_url"] = source
    if title:
        payload["source_title"] = title
    new_id = str(uuid.uuid4())
    client.upsert(collection_name=COLLECTION,
                  points=[PointStruct(id=new_id, vector=vec, payload=payload)])
    print(f"Added. ID: {new_id}")


def scroll(limit: int = 10):
    pts, next_offset = client.scroll(collection_name=COLLECTION, limit=limit,
                                     with_payload=True)
    print(f"Showing {len(pts)} points:\n")
    for p in pts:
        pl = p.payload
        title = (pl.get("source_title", pl.get("content", "")) or "")[:80]
        tags = ", ".join(pl.get("tags", []))
        print(f"  {str(p.id)[:16]}  [{tags}]  {title}")
    if next_offset:
        print(f"\nNext offset: {next_offset}")


def delete(ids: list[str]):
    client.delete(collection_name=COLLECTION_NAME, points_selector=ids)
    print(f"Deleted {len(ids)} point(s).")


def ingest(folder: str, tags: list[str] | None = None):
    from pathlib import Path
    import json

    folder_path = Path(folder)
    if not folder_path.is_dir():
        print(f"Error: {folder} is not a directory.")
        return

    exts = {".md", ".txt", ".json", ".csv"}
    files = [f for f in folder_path.rglob("*") if f.is_file() and f.suffix in exts]
    print(f"Found {len(files)} text files in {folder}")

    total_chunks = 0
    for fp in files:
        try:
            if fp.suffix == ".json":
                text = json.dumps(json.loads(fp.read_text(encoding="utf-8")), ensure_ascii=False)
            else:
                text = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            print(f"  Skip {fp.name}: {e}")
            continue

        if not text.strip():
            continue

        # Chunk into ~1000-char blocks
        chunks = [text[i:i+1000] for i in range(0, len(text), 900)]
        rel = fp.relative_to(folder_path)

        for ci, chunk in enumerate(chunks):
            vec = get_embedding(chunk)
            payload = {
                "source": "document",
                "source_file": fp.name,
                "source_folder": str(rel.parent),
                "source_url": str(fp),
                "source_title": str(rel),
                "content": chunk,
                "content_snippet": chunk[:200],
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "tags": tags or [],
                "chunk_index": ci,
                "total_chunks": len(chunks),
                "content_hash": f"{str(fp):{ci}}",
            }
            new_id = str(uuid.uuid4())
            client.upsert(collection_name=COLLECTION_NAME,
                          points=[PointStruct(id=new_id, vector=vec, payload=payload)])
            total_chunks += 1

        print(f"  {rel}: {len(chunks)} chunks")

    print(f"\nIngested {total_chunks} chunks from {len(files)} files.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Qdrant personal_kb CLI")
    ap.add_argument("command", choices=["search", "add", "scroll", "delete", "ingest"], help="Command")
    ap.add_argument("args", nargs="*", help="Arguments")
    ap.add_argument("-l", "--limit", type=int, default=10, help="Limit results")
    ap.add_argument("-t", "--threshold", type=float, default=0.2, help="Min score")
    ap.add_argument("--source", default="", help="Source URL for add")
    ap.add_argument("--title", default="", help="Title for add")
    ap.add_argument("--tags", default="", help="Comma-separated tags for add")
    args = ap.parse_args()

    if args.command == "search":
        assert args.args, "Usage: search <query>"
        search(" ".join(args.args), limit=args.limit, threshold=args.threshold)
    elif args.command == "add":
        assert args.args, "Usage: add <text>"
        add(" ".join(args.args), source=args.source, title=args.title,
            tags=[t.strip() for t in args.tags.split(",")] if args.tags else None)
    elif args.command == "scroll":
        scroll(limit=args.limit)
    elif args.command == "delete":
        delete(args.args)
    elif args.command == "ingest":
        assert args.args, "Usage: ingest <folder_path>"
        ingest(args.args[0], tags=[t.strip() for t in args.tags.split(",")] if args.tags else None)

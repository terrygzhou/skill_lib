---
name: qdrant-nl-interaction
title: Qdrant Natural Language Interaction
description: Search, add, scroll, and delete Qdrant personal_kb using natural language queries. Embeds on CPU via BGE-small-en-v1.5 (384-dim).
---

## Prerequisites

- Qdrant running on `localhost:6333` with `personal_kb` collection
- `qdrant-client>=1.18.0` (install: `pip install "qdrant-client>=1.18.0"`)
- `sentence_transformers` (install: `pip install sentence-transformers`)
- First run downloads BGE-small model (~130MB, cached in `~/.cache/huggingface/hub/`)

## Script

Located at `scripts/qdrant_kb.py` (relative to this skill)

```bash
SKILL_DIR=~/.hermes/skills/self-hosted-ai-stack/qdrant-nl-interaction
SCRIPT="$SKILL_DIR/scripts/qdrant_kb.py"
```

## Model Note

Uses `BAAI/bge-small-en-v1.5` (384-dim, CPU). This matches the AnythingLLM embedder used for the original 506 points in `personal_kb`. Do NOT mix with `all-MiniLM-L6-v2` embeddings (used by the `personal-kb` skill's `capture.py`) — different vector spaces produce inaccurate cosine scores.

## Usage

```bash
# Search
python3 qdrant_kb.py search "query text" -l 5 -t 0.2

# Add single item
python3 qdrant_kb.py add "content here" --tags "topic,tag" --title "Title" --source "url"

# Batch ingest from folder (scans *.md, *.txt, *.json, *.csv)
python3 qdrant_kb.py ingest /path/to/folder --tags "topic"

# Scroll (browse)
python3 qdrant_kb.py scroll -l 10

# Delete
python3 qdrant_kb.py delete <uuid>
```

## Options

| Flag | Default | Description |
|---|---|---|
| `-l` / `--limit` | 10 | Max results |
| `-t` / `--threshold` | 0.2 | Min cosine score |
| `--source` | "" | Source URL |
| `--title` | "" | Title |
| `--tags` | "" | Comma-separated tags |

## Batch Ingestion

For folder ingestion (`ingest` command), the script:
1. Scans for `.md`, `.txt`, `.json`, `.csv` files
2. Chunks content into ~1000-char blocks for better retrieval
3. Tags each chunk with `source_file`, `source_folder`, `captured_at`
4. Embeds via BGE-small on CPU

Usage: `python3 qdrant_kb.py ingest /path/to/folder --tags "topic,category"`

**For bulk session ingestion** (100+ items), DO NOT loop over this CLI — each invocation reloads the model. Instead, use `personal-kb` skill's `scripts/batch_ingest_sessions.py` as a template. See `personal-kb` skill's `references/session-ingestion-pattern.md` for the full workflow.

## Config

- **Embedding model:** `BAAI/bge-small-en-v1.5` (384-dim, CPU)
- **Collection:** `personal_kb`
- **Distance:** Cosine
- **Qdrant version:** 1.18.0 (uses `query_points` API, not `search`)

## External Source Ingestion

For bulk ingestion from external sources (Notion, Obsidian, web pages), see `references/bulk-ingest-patterns.md` for the full pipeline pattern.

## Pitfalls

- **Per-invocation model reload**: `qdrant_kb.py` loads `sentence_transformers` fresh on every run (~10-15s on CPU). For bulk operations (100+ items), write a single-process batch script — see `personal-kb` skill's `scripts/batch_ingest_sessions.py` as a template.
- **qdrant-client 2.x** broke the API — use `qdrant-client<2` or exactly `1.18.0`. The `query_points()` method returns a `QueryResponse` object — access hits via `result.points`, NOT by unpacking a tuple.
- **CUDA OOM** — vLLM hogs GPU, so embedding MUST run on CPU (`device="cpu"`)
- **Threshold tuning** — default 0.2 works for BGE-small; lower for broader recall. With only a few hundred points, scores cluster tightly — 0.1-0.3 is realistic range.
- **`ids` field required** on POST to `/points` in Qdrant 1.18 — use Python client to avoid this
- **Data lives on host** at `/opt/qdrant/storage/` (bind mount) — survives container removal. Back up before major schema changes.
- **Batch ingest is CPU-bound** — expect ~1-2s per chunk with BGE-small on CPU. For 1000 files, budget 10-20 minutes.
- **No `--stats` flag** — the `qdrant_kb.py` CLI does not support `--stats`. Use `curl 'http://localhost:6333/collections/personal_kb'` for collection stats, or `python3 scripts/qdrant_kb.py scroll -l N` to browse.

# Bulk Ingest: Notion → Qdrant

Full pipeline for ingesting an entire Notion workspace into `personal_kb`. Run when the user asks to ingest Notion notes.

## Steps

1. **Read token** from `~/.hermes/config.yaml` (`mcp_servers.notion.env.NOTION_API_TOKEN`)
2. **Search all pages** via `POST /v1/search` with `filter: {"value": "page", "property": "object"}`, paginate with `start_cursor` until `has_more` is false
3. **For each page**: `GET /v1/pages/{id}` to get title, then `POST /v1/blocks/{id}/children` to get all blocks (paginate)
4. **Convert blocks to text** — map block types (paragraph, heading, bullet, todo, quote, code, etc.) to readable markdown-like text
5. **Chunk** at ~800 chars on paragraph boundaries. Each chunk gets a UUID via `uuid5(NAMESPACE_DNS, f"notion:{page_id}:{chunk_idx}")`
6. **Embed** in batches of 32 using `BAAI/bge-small-en-v1.5` on CPU
7. **Upsert** to `personal_kb` collection with payload: `source: "notion"`, `title`, `page_id`, `content`, `chunk_index`, `ingested_at`

## Key Pitfalls

- Notion search returns pages **without titles** — must `GET /pages/{id}` separately
- Block types vary: handle `paragraph`, `heading_1/2/3`, `bullet_list_item`, `numbered_list_item`, `to_do`, `quote`, `toggle`, `divider`, `code`, `table_row`, `image`
- Empty pages (no blocks) should be skipped
- Add `time.sleep(0.1-0.15)` between API calls to avoid rate limiting
- Use `urllib.request` from stdlib — `pip install notion-client` fails on PEP 668 systems

## Script

A working implementation is at `/tmp/notion_ingest.py` — adapt for reuse.

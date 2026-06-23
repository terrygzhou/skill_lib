# Local LLM Timeout Configuration

## The httpx Read Timeout Bug (May 2026 Discovery)

### Problem
Even with `timeout=900` on `ChatOpenAI`, LLM calls to local vLLM models fail with:

```
openai.APITimeoutError: Request timed out.
```

**Root cause:** The `timeout` parameter on `ChatOpenAI` only sets the CONNECT timeout. httpx has a **default 5-second READ timeout** that kills the connection while tokens are still streaming.

### Fix

```python
import httpx
from langchain_openai import ChatOpenAI

def _get_llm(model, base_url, api_key, temp=0.7):
    httpx_timeout = httpx.Timeout(connect=30.0, read=600.0, write=60.0, pool=30.0)
    return ChatOpenAI(
        model=model,
        openai_api_base=base_url,
        openai_api_key=api_key,
        temperature=temp,
        timeout=900,           # This is NOT enough alone
        max_retries=1,
        http_client=httpx.Client(timeout=httpx_timeout)  # THIS is the fix
    )
```

### Why It Works
- `read=600.0` allows 10 minutes of token streaming (for 4096 tokens at ~98 tok/s)
- `write=60.0` allows time to send large prompts (requirements + context)
- `connect=30.0` is generous for local connections
- `pool=30.0` is standard for connection pooling

### Diagnostic Checklist

When LLM call times out with local model:

1. Is `timeout=900` set on ChatOpenAI? ✅ (but not enough)
2. Is `http_client=httpx.Client(timeout=...)` set? ❌ ← THIS IS THE MISSING PIECE
3. Is `max_tokens` set on `llm.invoke()`? ❌ ← Can cause runaway generation

### Timeout Matrix by Model Size

| Model | Output Size | httpx read | timeout | max_tokens |
|-------|------------|------------|---------|------------|
| 7B | Small (<512) | 120s | 120 | 1024 |
| 7B | Medium (1-3K) | 300s | 300 | 4096 |
| 27B | Small (<512) | 300s | 300 | 1024 |
| 27B | Medium (1-3K) | 600s | 900 | 4096 |
| 27B | Large (3K+) | 600s | 900 | 4096 |
| 70B | Any | 900s | 900 | 4096 |

## Docker Compose Command Fix

### Problem
Pipeline's DevOps agent uses `docker-compose` (standalone binary) which is not installed on modern Docker installations.

### Fix
Replace all occurrences of `docker-compose` with `docker compose` (two words, plugin):

```python
# BAD
subprocess.run(["docker-compose", "-f", path, "config"])

# GOOD
subprocess.run(["docker", "compose", "-f", str(path), "config"])
```

### Diagnostic
```bash
docker-compose --version  # Command not found on modern systems
docker compose version    # Works — this is the Docker Compose V2 plugin
```

## File Listing Bug

### Problem
```python
for root, dirs, files in sorted(mvp_dir.rglob("*")):
# TypeError: cannot unpack non-iterable PosixPath object
```

### Fix
```python
import os
for root, dirs, files in sorted(os.walk(mvp_dir)):
# Correct — os.walk returns tuples of (dirpath, dirnames, filenames)
```

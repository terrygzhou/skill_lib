# Docker Stack Deployment on Pop!_OS

Reference: /Users/terryzhou/.hermes/skills/devops/linux-remote-management/

## Host Machine
- SSH: `ssh pop-os` (Tailscale: 100.92.91.108, user: terry, UID/GID: 1000)
- NVIDIA GPU with CUDA 13.0
- llama.cpp built at `~/llama.cpp/build/bin/llama-server`
- Qwen3.6-27B-Q4_K_M.gguf running on port 8080 (ctx-size 65536, n-gpu-layers 99)

## Qdrant (Vector DB)
- **Location:** `/opt/qdrant/docker-compose.yml`
- **Ports:** 6333 (REST), 6334 (gRPC)
- **Storage:** `/opt/qdrant/storage`
- **Healthcheck:** Container uses `wget` for healthcheck but wget isn't installed — shows "(unhealthy)" in `docker ps` despite working fine. Access via `curl http://localhost:6333/healthz`.
- **Dashboard:** `http://100.92.91.108:6333/dashboard`
- **Docker network:** `qdrant_default` (external, used by other containers)

## AnythingLLM (RAG App)
- **Location:** `/opt/anythingllm/docker-compose.yml`
- **Port:** 3001
- **Storage:** `/opt/anythingllm/storage`
- **UI:** `http://100.92.91.108:3001`
- **LLM connection:** Uses OpenAI-compatible mode → llama.cpp at `http://host.docker.internal:8080`
- **Vector DB:** Connected to Qdrant via `qdrant_default` Docker network
- **Critical Linux fix:** `extra_hosts: - "host.docker.internal:host-gateway"` required for container→host communication
- **Embeddings:** Using AnythingLLM built-in (can be changed later)

## Key Patterns

### Container → Host communication (Linux)
On Linux (unlike Mac/Windows), `host.docker.internal` does NOT resolve automatically.
Fix: Add to docker-compose:
```yaml
extra_hosts:
  - "host.docker.internal:host-gateway"
```

### Container → Container communication
Share Docker networks:
```yaml
networks:
  - qdrant_default
networks:
  qdrant_default:
    external: true
```

### llama.cpp as OpenAI-compatible backend
llama-server on port 8080 serves OpenAI-compatible API at `/v1/models` and `/v1/completions`.
AnythingLLM connects via `LLM_PROVIDER=openai` with `OPENAI_API_BASE_URL=http://host.docker.internal:8080`.

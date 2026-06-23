# Docker vLLM — Gemma-4-31B-IT-NVFP4-turbo (LilaRest)

**Deployed:** 2026-06-18  
**Container:** `vllm-gemma4-turbo`, port 8083  
**Model name:** `Gemma-4-31B-turbo`

## Key Difference vs Google Lighthouse NVFP4

| Aspect | Google/nvidia (lighthouse) | LilaRest (turbo) |
|---|---|---|
| Architecture | `Gemma4ForConditionalGeneration` (vision+text+audio) | `Gemma4ForCausalLM` (text-only) |
| Model size | ~32.6 GB (4 shards) | ~19.3 GB (4 shards) |
| Fits 32GB 5090? | ❌ — OOM at init, needs 48GB+ | ✅ — fits at 128K context |
| Vision tower | Yes (+~1.5 GB) | No (text-only) |
| Needs `--language-model-only` | Yes | No (no-op) |
| MTP embedded | No | No |
| Separate MTP drafter | Yes (google/gemma-4-31B-it-assistant) | Not tested |

## Download

```bash
mkdir -p /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4-turbo
cd /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4-turbo
hf download LilaRest/gemma-4-31B-it-NVFP4-turbo --local-dir .
```

**Download time:** ~7m 16s without HF_TOKEN (throttled). With HF_TOKEN expect ~2-3 min.

**Files:** 24 files total, 4 safetensors shards (6.2+5.8+5.8+1.6 GB = 19.3 GB)

## Docker Compose

```yaml
services:
  vllm:
    image: vllm/vllm-openai:v0.23.0-cu129
    container_name: vllm-gemma4-turbo
    environment:
    - PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
    restart: on-failure
    ipc: host
    runtime: nvidia
    ports:
    - 8083:8000
    volumes:
    - /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4-turbo:/model
    deploy:
      resources:
        reservations:
          devices:
          - driver: nvidia
            count: all
            capabilities:
            - gpu
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 5
      start_period: 300s
    command:
    - /model
    - --served-model-name
    - Gemma-4-31B-turbo
    - --trust-remote-code
    - --quantization
    - modelopt
    - --max-model-len
    - '131072'
    - --max-num-seqs
    - '4'
    - --kv-cache-dtype
    - fp8
    - --gpu-memory-utilization
    - '0.96'
    - --max-num-batched-tokens
    - '8192'
    - --enable-prefix-caching
    - --enable-chunked-prefill
```

## VRAM Budget (RTX 5090, 32GB, 128K ctx)

| Component | Size |
|---|---|
| Model weights (NVFP4) | 18.4 GiB |
| KV cache (fp8, 128K, 60 layers) | 8.52 GiB |
| Working memory + compilation overhead | ~1.7 GiB |
| **Total** | **~28.8 GiB** (89.6%) |
| **Free** | **~3.3 GiB** |

## KV Cache Memory Shortfall

At `--gpu-memory-utilization 0.94` (30.08 GiB total budget):
- KV cache allocation: 8.05 GiB
- Required for 128K: 8.52 GiB
- **Shortfall: 0.47 GiB** — container crashes with: `"ValueError: To serve at least one request with the model's max seq len (131072), (8.52 GiB KV cache is needed...)"`

At `--gpu-memory-utilization 0.96` (30.72 GiB total budget):
- KV cache allocation: 8.52 GiB ✅ (exactly fits)
- Estimated max model length at 0.94: ~118,688 tokens

**Mitigation options when 128K must fit on 32GB:**
1. Bump `--gpu-memory-utilization` to 0.96 (adds ~0.64 GiB) — ✅ proven
2. Enable `--enforce-eager` (saves ~1.5 GiB from CUDA graphs — more than enough)
3. Reduce `--max-num-seqs` to 2 or 1
4. Reduce `--max-num-batched-tokens` to 4096

## Startup Performance

| Phase | Duration | Notes |
|---|---|---|
| Weight loading (4 shards) | 0.96s | FlashInferCutlassNvFp4LinearKernel |
| Total model init | 1.3s | 18.4 GiB loaded |
| Dynamo bytecode transform | 8.5s | torch.compile range (1, 8192) |
| CUDA graph profiling | ~30s | Cached on restart |
| **Total cold start** | **~65s** | Faster on restart (compile cache) |

## Config Summary (from model config.json)

| Parameter | Value |
|---|---|
| `architectures` | `Gemma4ForCausalLM` |
| `model_type` | `gemma4_text` |
| `hidden_size` | 5376 |
| `intermediate_size` | 21504 |
| `num_hidden_layers` | 60 (55 sliding + 5 full attention) |
| `num_attention_heads` | 32 |
| `num_key_value_heads` | 16 |
| `sliding_window` | 1024 |
| `max_position_embeddings` | 262144 (256K) |
| `head_dim` | 256 |
| `global_head_dim` | 512 |
| `quantization` | NVFP4 (modelopt) |
| `mtp_num_hidden_layers` | Not present |
| `final_logit_softcapping` | 30.0 |

## Attn Backend

vLLM forces `TRITON_ATTN` due to heterogeneous head dimensions (head_dim=256, global_head_dim=512):

```
INFO: Gemma4 model has heterogeneous head dimensions (head_dim=256, global_head_dim=512).
Forcing TRITON_ATTN backend to prevent mixed-backend numerical divergence.
```

## Verification

```bash
# Health
curl -s http://localhost:8083/health

# Test completion
curl -s http://localhost:8083/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"Gemma-4-31B-turbo","messages":[{"role":"user","content":"Hello"}],"max_tokens":50,"temperature":0}'

# List models
curl -s http://localhost:8083/v1/models | python3 -m json.tool
```

## Pitfalls

- **`--gpu-memory-utilization` must be ≥0.96 on RTX 5090 for 128K context** — 0.94 is exactly 0.47 GiB short
- **No `--language-model-only` needed** — model is already text-only (`Gemma4ForCausalLM`), the flag is a no-op
- **No MTP** — model has no MTP head layers. Do NOT set `--speculative-config`
- **TRITON_ATTN forced** — cannot use flashinfer or flash-attn backends due to heterogeneous head dimensions
- **Port 8083** — avoids conflict with Qwen3.6 containers (8080) and full Gemma4 (8082)

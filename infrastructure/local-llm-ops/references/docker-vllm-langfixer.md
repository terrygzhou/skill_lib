# Docker vLLM Lang-Fixer (NVFP4, `--language-model-only`)

## Purpose

The lang-fixer container runs the **Qwen3.6-27B Uncensored NVFP4** model with `--language-model-only`, which strips the Mamba/SSM layers from the hybrid architecture. This makes it a pure attention-only transformer:

- **No Mamba layers** → avoids the hybrid-model KV cache issues (TurboQuant incompatibility, etc.)
- **No speculative decoding** → simpler, more predictable latency
- **NVFP4 precision** → ~18 GiB weights on 32GB GPU leaves headroom for full 131K context

## Compose File

```
/home/terry/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml
```

**Container name:** `vllm-lang`

## Key Configuration

```yaml
command:
- /model
- --served-model-name
- Qwen3.6-27B
- --language-model-only          # strips Mamba layers → pure attention
- --max-model-len
- '131072'                       # full context, thanks to NVFP4 headroom
- --gpu-memory-utilization
- '0.92'
- --kv-cache-dtype
- fp8                            # works because pure attention (not hybrid)
- --max-num-seqs
- '2'
- --max-num-batched-tokens
- '4096'
- --enable-chunked-prefill
- --trust-remote-code
- --default-chat-template-kwargs
- '{"enable_thinking": false}'
- --enable-auto-tool-choice
- --tool-call-parser
- qwen3_coder
```

**Environment:**
```yaml
environment:
- VLLM_NVFP4_GEMM_BACKEND=marlin   # Marlin kernel for NVFP4
```

## ⚠️ Key Restrictions

1. **NVFP4 and tool calling:** The Marlin kernel for NVFP4 uses `--enable-auto-tool-choice` + `--tool-call-parser qwen3_coder` — verified working on this model.

2. **`--language-model-only` effect:** Strips ALL non-attention layers (Mamba). The model cannot process the DFlash draft model — this is intentional (not a speculative config).

3. **`--max-num-seqs 2`** — conservative to avoid OOM. Increase carefully.

## Cold Boot Timing (RTX 5090, first start)

| Phase | Duration | Detail |
|---|---|---|
| Weights load (6 safetensors shards) | ~9s | 17.76 GiB, Marlin NVFP4 |
| torch.compile (1-4096 range) | ~26s | AOT cached for future |
| Warmup/profiling | ~38s | CUDA graph profiling |
| **Total to serving** | **~65s** | |

Subsequent starts with AOT cache: ~10-15s.

## Key Differences vs DFlash (AWQ-INT4)

| Aspect | Lang-Fixer (NVFP4) | DFlash (AWQ-INT4) |
|---|---|---|
| Quant | NVFP4 (~18 GiB) | AWQ-INT4 (~16 GiB) |
| Model type | Pure attention (Mamba stripped) | Hybrid (attention + Mamba) |
| KV cache dtype | fp8 (works because no Mamba) | auto only (non-causal blocks q) |
| Max context | 131,072 tokens | ~20,000 tokens (VRAM bound) |
| Spec decoding | None | DFlash draft model |
| Cold start | ~65s | ~30s |
| Tool calling | ✅ qwen3_coder | ✅ qwen3_coder |
| Uncensored? | ✅ (Uncensored model) | ❌ (standard Qwen) |

## Quick Management

```bash
# Start
docker compose -f ~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml up -d

# Stop (frees VRAM)
docker stop vllm-lang 2>/dev/null; docker rm vllm-lang 2>/dev/null

# Logs
docker logs --tail 50 vllm-lang

# Health
curl -s http://localhost:8080/health
```

## Verify Serving

```bash
curl -s http://localhost:8080/v1/models | python3 -c "import sys,json; print([m['id'] for m in json.load(sys.stdin)['data']])"
# → ['Qwen3.6-27B']

# Quick test
curl -s -X POST http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen3.6-27B","messages":[{"role":"user","content":"Say exactly: OK"}],"max_tokens":10,"temperature":0}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['choices'][0]['message']['content'])"
```

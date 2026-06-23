# Docker vLLM — AutoRound int4 Multimodal (Lorbus/Qwen3.6-27B-int4-AutoRound)

## Overview

AutoRound int4 quantized **multimodal** Qwen3.6-27B with vision capability + built-in MTP speculative decoding. Supports both text and image-in/text-out inference.

## Model Details

- **Source:** `Lorbus/Qwen3.6-27B-int4-AutoRound` on HuggingFace
- **Quantization:** AutoRound int4, group_size=128, w4g128, packing: `auto_round:auto_gptq`
- **Architecture:** `Qwen3_5ForConditionalGeneration` (multimodal)
- **Vision:** Yes — full ViT encoder, 16K token encoder cache budget
- **MTP:** Built-in MTP head (shares embeddings + lm_head with target)
- **Context:** Native 262,144 max_position_embeddings
- **VRAM at load:** ~17.73 GiB (model) + encoder cache + KV cache
- **Disk size:** ~18 GiB (10 safetensor shards + extra tensors)

## Location

```
/home/terry/llms/vllms/Qwen3.6-27B-int4-AutoRound/
```

## Docker Compose Configuration

```yaml
services:
  vllm:
    image: vllm/vllm-openai:v0.22.1-cu129
    container_name: ${CONTAINER:-vllm-mtp}
    restart: on-failure
    ipc: host
    runtime: nvidia
    ports:
      - 8080:8000
    volumes:
      - /home/terry/llms/vllms/Qwen3.6-27B-int4-AutoRound:/model
    environment:
      - PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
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
      start_period: 180s
    command:
      - /model
      - --served-model-name
      - ${MODEL:-Qwen3.6-27B}
      - --trust-remote-code
      - --max-model-len
      - '65536'
      - --max-num-seqs
      - '4'
      - --kv-cache-dtype
      - fp8
      - --gpu-memory-utilization
      - '0.88'
      - --max-num-batched-tokens
      - '4096'
      - --enable-chunked-prefill
      - --speculative-config
      - '{"method":"mtp","num_speculative_tokens":3}'
      - --enable-auto-tool-choice
      - --tool-call-parser
      - qwen3_coder
      - --reasoning-parser
      - qwen3
      - --dtype
      - bfloat16
      - --compilation-config.cudagraph_mode
      - none
```

### No `--language-model-only` and no `--quantization` flag

- **No `--language-model-only`** — this preserves the vision encoder for multimodal inference
- **No `--quantization`** — vLLM auto-detects AutoRound from `quantization_config.json`
- **No `--enforce-eager`** — torch.compile works fine with this model and saves memory via AOT caching (~26s first compile)

### ⚠️ Blackwell SM120 Fix: `cudagraph_mode none`

RTX 5090 (Blackwell SM120) crashes during CUDA graph capture on the MTP module (`cudaErrorStreamCaptureInvalidated`). **Required flag:**

```
--compilation-config.cudagraph_mode none
```

Setting `none` keeps torch.compile active (AOT caching still works, ~26s first compile) but skips the specific CUDA graph capture that crashes. Without this, the model loads and serves requests normally but any request that triggers a new graph size (e.g., first inference) crashes silently.

## Flag Rationale

| Flag | Value | Why |
|------|-------|-----|
| `--max-model-len` | 65536 | Conservative fit on 32GB GPU with vision overhead. Model native is 262K. |
| `--max-num-seqs` | 4 | Balanced for 32GB; 8 OOMs with vision + MTP |
| `--kv-cache-dtype` | fp8 | Halves KV memory — enables 65K context to fit |
| `--gpu-memory-utilization` | 0.88 | Lower than text-only (0.95); vision encoder needs headroom. Can increase to 0.92 on 32GB with `cudagraph_mode none` (no graph capture overhead). |
| `PYTORCH_CUDA_ALLOC_CONF` | expandable_segments:True | Reduces fragmentation from compile intermediates |
| `--speculative-config` | `mtp`, num_speculative_tokens=3 | MTP n=3, uses `mtp` (not deprecated `qwen3_5_mtp`) |
| `--enable-chunked-prefill` | (flag) | Reduces peak prefill memory for long+image prompts |
| `--dtype` | bfloat16 | Compute dtype for Marlin/AutoRound dequant path |

## Startup Timing (RTX 5090, cold boot)

| Phase | Duration |
|-------|----------|
| Model weights load (11 shards, 17.73 GiB) | 2.5s |
| torch.compile (range 1-4096) | ~26s (AOT cached, ~4s on subsequent runs) |
| Encoder cache profile (1 image) | ~1s |
| Warmup/profiling | ~48s total |
| **Total cold start** | ~75s |

## Inference Testing

### Text-only
```bash
curl -s -X POST "http://localhost:8080/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen3.6-27B","messages":[{"role":"user","content":"Hello"}],"max_tokens":200,"temperature":0.1}'
```

### Image + text
```bash
curl -s -X POST "http://localhost:8080/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen3.6-27B","messages":[{"role":"user","content":[{"type":"image_url","image_url":{"url":"https://picsum.photos/200/300"}},{"type":"text","text":"Describe briefly."}]}],"max_tokens":100,"temperature":0.1}'
```

## Download Procedure

The `huggingface-cli` command is deprecated — use the `hf` CLI:

```bash
mkdir -p /home/terry/llms/vllms/Qwen3.6-27B-int4-AutoRound
cd /home/terry/llms/vllms/Qwen3.6-27B-int4-AutoRound
hf download Lorbus/Qwen3.6-27B-int4-AutoRound --local-dir .
```

Downloads 22 files (~18 GiB). Files are flat copies (no symlinks) — Docker-safe.

## Memory Budget (32GB RTX 5090)

| Component | Size |
|-----------|------|
| Model weights (int4) | ~17.73 GiB |
| Encoder cache (16K tokens) | ~2 GiB budget |
| KV cache (65K × 4 seq, fp8) | ~4-5 GiB |
| torch.compile workspace | ~1-2 GiB |
| **Total at 0.88 util** | **~27.6 GiB** (leaves ~3.8 GiB free) |

## Benchmark Results (RTX 5090, MTP n=3, ~0.92 util)

Tested June 2026 with vLLM 0.22.1-cu129, 65K context, fp8 KV cache, cudagraph_mode none:

| Test | Tokens | Wall Time | Throughput |
|------|--------|-----------|------------|
| Warmup (3x 1000 tok) | 1000 | 7.5-7.9s | **127-133 tok/s** |
| Narrative (3x 1000 tok) | 1000 | 7.7-8.3s | **120-130 tok/s** |
| Code generation (800 tok) | 800 | 4.8s | **165 tok/s** |

**MTP SpecDecoding metrics:**
- Mean acceptance length: 2.60-3.06 tokens/draft step
- Accepted throughput: 74.6-96.7 tokens/s
- Drafted throughput: 139.8-140.7 tokens/s
- Per-position acceptance rate: 0.755, 0.515, 0.330 (positions 1, 2, 3)
- Avg draft acceptance rate: 53-69%

GPU state during inference: 28.9 GiB used / 32 GiB total, 446W, 59°C

## Comparison to Other Variants

| Feature | Text NVFP4 MTP | AWQ-INT4 + DFlash | **AutoRound int4 MTP** |
|---------|---------------|-------------------|------------------------|
| Vision | ❌ | ❌ | **✅ Yes** |
| Quant | modelopt (NVFP4) | AWQ-INT4 | **auto-round (int4)** |
| Spec decoding | MTP n=3 | DFlash n=16 | **MTP n=3** |
| Context | 256K | 20K | **65K** |
| Flag | `--quantization modelopt` | none (auto) | **none (auto)** |
| GPU mem util | 0.9 | 0.95 | **0.88** |
| Model mem | ~15 GiB | ~18 GiB | **~17.73 GiB** |

## OOM Troubleshooting

If the first image request causes an OOM (`torch.OutOfMemoryError` with "Tried to allocate X MiB"):
1. Reduce `--gpu-memory-utilization` to 0.85
2. Reduce `--max-model-len` to 32768
3. Reduce `--max-num-seqs` to 2
4. Add `--enforce-eager` (disables torch.compile, frees ~1 GiB during compile)

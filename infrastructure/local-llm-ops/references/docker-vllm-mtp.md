# Docker vLLM — MTP Model (Qwen3.6-27B-Text-NVFP4-MTP)

## Overview

NVFP4-quantized text-only Qwen3.6-27B with the MTP (Multi-Token Prediction) head restored in bf16 for working speculative decoding. Built for NVIDIA Blackwell (SM120) GPUs.

## Model Details

- **Source:** `sakamakismile/Qwen3.6-Text-NVFP4-MTP` on HuggingFace
- **Quantization:** modelopt NVFP4 (native Blackwell SM120 path)
- **MTP head:** Restored in bf16 (15 tensors, ~850 MB) — enables n=3 speculative decoding
- **Vision tower:** Stripped (text-only)
- **License:** Apache 2.0
- **Model size:** ~14 GB after NVFP4 + bf16 MTP

## Docker Compose Configuration

```yaml
services:
  vllm:
    image: vllm/vllm-openai:v0.22.1-cu129
    container_name: vllm-mtp
    restart: on-failure
    ipc: host
    runtime: nvidia
    ports:
    - 8080:8000
    volumes:
    - /home/terry/llms/vllms/Qwen3.6-27B-Text-NVFP4-MTP:/model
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
      start_period: 120s
    command:
    - /model
    - --served-model-name
    - Qwen3.6-27B
    - --language-model-only
    - --trust-remote-code
    - --quantization
    - modelopt
    - --max-model-len
    - '262144'
    - --max-num-seqs
    - '2'
    - --kv-cache-dtype
    - fp8
    - --gpu-memory-utilization
    - '0.9'
    - --reasoning-parser
    - qwen3
    - --speculative-config
    - '{"method":"mtp","num_speculative_tokens":3}'
```

## Flag Rationale

| Flag | Value | Why |
|---|---|---|
| `--max-model-len` | 262144 | Full 256K context (Qwen3.6 trained max) |
| `--kv-cache-dtype` | fp8 | Halves KV memory; enables 256K to fit |
| `--max-num-seqs` | 2 | Load-bearing limit; 4+ with 256K+fp8+MTP OOMs at CUDA graph capture |
| `--quantization` | modelopt | Native NVFP4 fast path on Blackwell SM120 |
| `--speculative-config` | `{"method":"mtp","num_speculative_tokens":3}` | MTP n=3 recursive application, ~1.7× throughput gain |
| `--gpu-memory-utilization` | 0.9 | Per model card recommendation |
| `--reasoning-parser` | qwen3 | Qwen3 reasoning output parsing |

## Performance (per model card, RTX PRO 6000 Blackwell)

| Metric | Baseline (compressed-tensors, no MTP) | This build (modelopt + MTP n=3) | Gain |
|---|---|---|---|
| Single decode (700 tok) | 59 tok/s | 100 tok/s | 1.7× |
| 2-parallel (700 tok) | 119 tok/s | 207 tok/s | 1.74× |
| MTP acceptance (n=3) | N/A | ~87/72/61% per position | — |
| Mean accepted length | — | ~3.0-4.0 tokens/draft | — |

## Download Procedure

```bash
mkdir -p ~/llms/vllms/Qwen3.6-27B-Text-NVFP4-MTP
cd ~/llms/vllms/Qwen3.6-27B-Text-NVFP4-MTP
hf download sakamakismile/Qwen3.6-27B-Text-NVFP4-MTP --local-dir . --max-workers 8
```

**Note:** `--local-dir-use-symlinks` is NOT a valid flag for the `hf` CLI — use `--local-dir .` only. Files are written as flat copies (no symlinks) by default with the `hf` tool.

## VRAM Budget

- Model weights (NVFP4): ~14 GB
- MTP head (bf16): ~850 MB
- KV cache (256K, fp8): ~491K tokens × 2 × layers × fp8 ≈ significant but manageable
- Total: ~15 GB at load, fitting comfortably on RTX 5090 (32 GB)
- Remaining VRAM: ~17 GB for KV cache + working memory

## Swap from Existing Containers

The MTP container (`vllm-mtp`) uses port 8080, shared with `vllm-lang` and `vllm-dflash`. Always stop+remove the active container first:

```bash
# Example: swap from vllm-lang to vllm-mtp
docker stop vllm-lang 2>/dev/null
docker rm vllm-lang 2>/dev/null
sleep 2

cd ~/llms/vllms/Qwen3.6-27B-Text-NVFP4-MTP
docker compose up -d
sleep 5 && curl -s http://localhost:8080/health
```

## Key Differences from Other Variants

| Feature | vllm-lang | vllm-dflash | vllm-mtp |
|---|---|---|---|
| Quantization | NVFP4 (compressed-tensors) | AWQ-INT4 | NVFP4 (modelopt) |
| Speculative decoding | None | DFlash (separate draft model) | MTP n=3 (built-in) |
| Context window | 131K | 20K | 256K |
| KV cache | fp8 | auto (fp16, DFlash constraint) | fp8 |
| Max sequences | 2 | N/A | 2 |
| Draft model | None | z-lab/Qwen3.6-27B-DFlash (gated) | Built-in MTP head |

## Troubleshooting

**MTP not working:** If `qwen3_5_mtp` is normalized to `mtp` internally, the deprecation warning is harmless.

**OOM at startup:** The `--max-num-seqs 2` is critical — increasing to 4 with 256K context + fp8 + MTP will OOM during CUDA graph capture.

**Silent crash:** Check `docker logs vllm-mtp --tail 20` for OOM or quantization errors. Common cause: `--quantization modelopt` not recognized if vLLM version is too old.

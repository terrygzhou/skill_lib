# llama-bench Reference Data: RTX 5090

**System:** Ryzen 5955WX, 128GB DDR4
**GPU:** NVIDIA GeForce RTX 5090 (32,109 MiB VRAM, compute 12.0, sm_120)
**Build:** 25b1bc9c2 (9182)

## Qwen3.6-27B — Production Config (Q5_K_M + q4_0 KV cache)

Flags matching the current systemd service:

```bash
~/llama.cpp/build/bin/llama-bench \
  -m ~/llms/gguf/Qwen3.6-27B-Q5_K_M.gguf \
  -n 256 -p 512 -ngl 99 -t 8 -b 4096 -ub 2048 -fa 1 -ctk q4_0 -ctv q4_0 -r 3
```

| mmap | pp512 | tg256 |
|---|---|---|
| mmap=0 (no-mmap) | 3,806 ± 105 tok/s | 64.79 ± 0.01 tok/s |
| mmap=1 | 3,779 ± 107 tok/s | 64.76 ± 0.01 tok/s |

**Takeaway:** `--no-mmap` causes <1% difference in this short benchmark (512 prompt).
The real benefit is TTFT at 131K context — ~1.8x faster due to zero page faults.

## Qwen3.6-27B — Q4_K_M (lighter quant, prior reference)

Flags:
```bash
~/llama.cpp/build/bin/llama-bench \
  -m ~/llms/gguf/Qwen3.6-27B-Q4_K_M.gguf \
  -n 256 -p 512 -ngl 99 -t 8 -b 8192 -ub 2048 -fa 1 -r 3
```

| pp512 | tg256 |
|---|---|
| 3,991 ± 114 tok/s | 73.7 ± 0.01 tok/s |

## Ollama Real-World API Benchmarks (RTX 5090, 27.8B Q4_K_M)

API-level throughput via `POST /v1/chat/completions`, 1024 output tokens, temperature=0, non-streaming.
Both models = same underlying blob (same SHA256). Difference is Modelfile config only.

### With `PARAMETER num_gpu 99` (qwen3-27b-custom)

Stable ~**65 tok/s** across all prompt types — consistent, no degradation.

| Prompt | Total | Speed |
|---|---|---|
| Math | 15.69s | 65.3 tok/s |
| Code gen | 15.66s | 65.4 tok/s |
| Reasoning | 15.67s | 65.3 tok/s |
| Long list | 15.68s | 65.3 tok/s |

### Without `num_gpu` (qwen3.6:27b — default)

**Degrades 39→14 tok/s** across successive requests — CPU fallback for unoffloaded layers.

| Prompt | Total | Speed |
|---|---|---|
| Math (1st) | 25.93s | 39.5 tok/s |
| Code gen (2nd) | 44.12s | 23.2 tok/s |
| Reasoning (3rd) | 73.25s | 14.0 tok/s |
| Long list (4th) | 64.80s | 15.8 tok/s |

**Diagnosis:** Without `num_gpu 99`, Ollama doesn't fully offload all layers to GPU. Subsequent requests cause increasing memory thrash. On RTX 5090 with 32GB VRAM, a 27B Q4_K_M (17GB) fits entirely — always set `PARAMETER num_gpu 99` in the Modelfile.

### Performance tuning checklist for Ollama on this system

1. `ollama list` → check the model name tag (this is what clients send as `"model"`)
2. `ollama show <model> --modelfile` → verify `PARAMETER num_gpu 99` is present
3. Systemd: verify `OLLAMA_FLASH_ATTENTION=1` in `/etc/systemd/system/ollama.service.d/override.conf`
4. `nvidia-smi` → confirm model fully loaded on GPU (~31GB VRAM used for 27B Q4_K_M)

## Flag Compatibility Notes

- `--mmap=0` (with `=`) is **not** accepted by this version — use `-mmp 0` instead
- `-ctk` and `-ctv` are supported in this build for KV cache type selection
- `--no-mmap` (llama-server flag) → `-mmp 0` (llama-bench flag)
- llmama-server `--no-mmap` and llama-bench `-mmp 0` are equivalent; both enable full in-RAM model loading

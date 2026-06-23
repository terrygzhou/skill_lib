# Model Profiles & Benchmark Results

## Qwen3.6-27B-Q5_K_M on llama.cpp (RTX 5090)

**Hardware:** RTX 5090 (32GB VRAM), 8-core CPU, 60GB RAM
**Config:** n-gpu-layers=-1, ctx=131072, batch=4096, threads=8, flash-attn=on, cache-type q8_0
**GPU state:** 32,073/32,607 MB VRAM (98%), 585W during inference
**Benchmark date:** 2026-05-25

| Test | Prompt tok | Reasoning tok | Output tok | TTFT | Gen Speed |
|---|---|---|---|---|---|
| Trivial (2+2) | 4 | ~117 | 4 | 2.95s | 33.5 tok/s |
| Short (quantum) | 6 | ~584 | 72 | 7.29s | 52.7 tok/s |
| Code (binary search) | 8 | ~1,605 | 257 | 26.26s | 32.4 tok/s |
| Code (full REST API) | 27 | ~4,612 | 1,390 | 70.93s | 29.2 tok/s |

**Key findings:**
- Reasoning:output ratio ranges from ~30:1 (trivial) to ~3.3:1 (complex coding)
- TTFT dominated by reasoning, not prompt processing
- Generation speed drops from 52→29 tok/s as prompt complexity increases
- VRAM at 98% — KV cache pressure is likely a bottleneck
- --threads 8 is too low for this hardware (recommend 16-24)
- --cache-type q8_0 doubles cache memory vs f16 (recommend switching if VRAM is constrained)

**Optimization recommendations:**
1. Increase `--threads` to 16-24
2. Reduce `--ctx-size` to 32768-65536 if full 131k context not needed
3. Switch to `--cache-type-k f16 --cache-type-v f16` to halve KV cache memory
4. For Qwen3.6 specifically, always set `max_tokens >= 8192` to allow reasoning budget
5. Consider `--ubatch-size 4096` with f16 cache for improved prompt throughput

## Qwen3.6-27B-Q5_K_M on llama.cpp (RTX 5090) — `--no-mmap` Comparison

**Benchmark date:** 2026-05-26
**Hardware:** RTX 5090 (32GB VRAM), 60GB RAM, 8 cores
**Config:** ctx=131072, batch=8192, ubatch=2048, threads=8, flash-attn, cache q4_0, n-gpu-layers=-1

Two runs: (A) default mmap · (B) `--no-mmap --mlock`

| Test | Baseline TTFT | `--no-mmap` TTFT | Speedup |
|---|---|---|---|
| Trivial (2+2) | 6.1s | 2.6s | **2.3×** |
| Short (quantum) | 13.8s | 7.5s | **1.8×** |
| Code (binary search) | 54.0s | 35.5s | **1.5×** |
| Code (REST API) | 94.0s | 50.2s | **1.9×** |

**Key findings:**
- `--no-mmap` forced full model load into RAM at startup → eliminated page faults during inference
- kswapd0 at 0% CPU (not thrashing despite `--mlock` — 60GB RAM had enough headroom)
- Gen speed unchanged (GPU-bound, ~28-54 tok/s across all tests)
- **Conclusion:** On RAM-rich systems (60GB+), `--no-mmap` is a clear TTFT win with no swap penalty

## Qwen3.6-27B-Q4_K_M on llama.cpp (RTX 5090) — llama-bench Results

**Benchmark date:** 2026-05-26
**Tool:** `llama-bench` (official llama.cpp benchmark)
**Config:** ngl=99, threads=8, batch=8192, ubatch=2048, fa=1, mmap=0, 3 reps

| Metric | Result |
|---|---|
| Prompt processing (512 tok) | 3,991 ± 114 tok/s |
| Text generation (256 tok) | 73.7 ± 0.01 tok/s |

**Note:** Q5_K_M (18GB) could not load via llama-bench due to VRAM fragmentation from a coexisting uvicorn process (6.7GB on GPU). Q4_K_M (15.7GB) loaded cleanly.


**Benchmark date:** 2026-05-26
**Config:** ctx=131072, batch=4096, ubatch=2048, cache q8_0, VRAM 98.6% full

| Test | Prompt tok | Output tok | Time | Prompt tok/s | Output tok/s |
|---|---|---|---|---|---|
| Count 1-50 (non-stream) | 23 | 300 | 9.79s | 2.3 | 30.6 |

**Key findings:**
- Prompt processing at 2.3 tok/s — severely bottlenecked by 98.6% VRAM usage
- Generation at 30.6 tok/s is solid but would improve with more headroom
- Estimated VRAM budget: model ~19GB, KV cache (q8, 128K) ~5-6GB, overhead ~5GB = ~30GB of 32GB
- **Fix:** Switch to `--cache-type-k f16 --cache-type-v f16` + `--ctx-size 65536` would free ~5GB, enabling `--ubatch-size 4096` and likely 15-20+ prompt tok/s

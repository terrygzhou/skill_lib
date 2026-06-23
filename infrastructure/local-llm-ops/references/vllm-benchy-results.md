# vLLM Benchmark Results — llama-benchy

## Test Environment
- **GPU:** RTX 5090 (32GB VRAM)
- **Model:** Qwen3.6-27B (AWQ-INT4 quantization)
- **vLLM version:** v0.22.1 (Docker container `vllm-coding`)
- **Endpoint:** http://localhost:8080/v1
- **Date:** 2026-06-08

## Test Matrix

| Config | Prompt Processing (tok/s) | TTFT (ms) | Generation (tok/s) | Peak (tok/s) |
|---|---|---|---|---|
| pp=512 | 3,730 ± 26 | 127 ± 2 | — | — |
| pp=512, tg=128 | — | — | 81.9 ± 0.01 | 82.0 |
| pp=512, tg=256 | — | — | 81.9 ± 0.01 | 82.0 |
| pp=512, tg=512 | — | — | 81.6 ± 0.32 | 82.3 |
| pp=2048 | 4,106 ± 9 | 450 ± 5 | — | — |
| pp=2048, tg=128 | — | — | 81.8 ± 0.01 | 82.0 |
| pp=2048, tg=256 | — | — | 81.4 ± 0.55 | 82.4 |
| pp=2048, tg=512 | — | — | 81.7 ± 0.01 | 82.0 |
| pp=8192 | 3,995 ± 3 | 1,862 ± 18 | — | — |
| pp=8192, tg=128 | — | — | 80.7 ± 0.01 | 81.0 |
| pp=8192, tg=256 | — | — | 80.6 ± 0.00 | 81.0 |
| pp=8192, tg=512 | — | — | 80.5 ± 0.08 | 81.0 |

## Key Findings

1. **Generation throughput is remarkably stable:** ~80.5–82 tok/s across all context sizes — hardware-limited, not model-limited
2. **Prompt processing peaks at pp=2048** (~4,106 tok/s) — optimal batch size for GPU utilization
3. **TTFT scales linearly with context:** 127ms (512) → 450ms (2048) → 1,862ms (8192)
4. **Peak throughput caps at ~82 tok/s** — single-seq, single-GPU ceiling for this model/hardware combo

## Optimization Levers

To push beyond 82 tok/s:
- Increase `max_num_seqs` (currently 1) for concurrent request handling
- Test with `--concurrency 2 4 8` in llama-benchy to measure multi-request throughput
- Evaluate DFlash speculative decoding for generation acceleration
- Consider model quantization trade-offs (AWQ-INT4 vs NVFP4)

See `docker-vllm-dflash.md` for DFlash setup and KV cache dtype constraints.

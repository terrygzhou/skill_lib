# Unsloth NVFP4 Models — vLLM Guide

Source: Session 2026-06-12, research on unsloth NVFP4 Qwen3.6 variants for vLLM on Pop!_OS / RTX 5090.

## Available Unsloth NVFP4 Models

| HF Repo | Size | Notes |
|---------|------|-------|
| `unsloth/Qwen3.6-27B-NVFP4` | **26.4 GB** | Dense 27B with MTP tensors grafted in |
| `unsloth/Qwen3.6-35B-A3B-NVFP4` | Larger | MoE 35B variant |

**Why 26.4 GB (bigger than expected ~19 GB):** Many layers are deliberately left unquantized to preserve quality, and vision encoder layers are still included. NVFP4 uses compressed-tensors format.

**Benchmark (NVFP4 vs BF16 original):**
- GSM8K: 0.20 (NVFP4) vs 0.20 (BF16) — no loss
- MMLU-Pro: 0.63 (NVFP4) vs 0.64 (BF16) — minimal loss
- MTP speculative decoding: 1.4-2.2× faster generation

## vLLM Serve Commands

### Basic (no MTP)
```bash
vllm serve unsloth/Qwen3.6-27B-NVFP4 \
  --trust-remote-code --dtype bfloat16 --max-model-len 4096
```

### With MTP Speculative Decoding
```bash
vllm serve unsloth/Qwen3.6-27B-NVFP4 \
  --trust-remote-code --dtype bfloat16 \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3}'
```

### Full Config (tested on RTX PRO 6000 48GB)
```bash
SAFETENSORS_FAST_GPU=1 \
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
vllm serve unsloth/Qwen3.6-27B-NVFP4 \
  --trust-remote-code --tensor-parallel-size 1 \
  --max-num-batched-tokens 8192 --gpu-memory-utilization 0.95 \
  --max-num-seqs 16 --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder --reasoning-parser qwen3 \
  --dtype bfloat16 --enable-prefix-caching \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3}'
```

### MTP Speculative Config Notes
- vLLM `0.22.0+`: use `"method":"mtp"` (NOT the legacy `"qwen3_next_mtp"`)
- `num_speculative_tokens`: 2-4, hardware-dependent. Start at 3.
  - Acceptance rate drops from ~83% (n=2) to ~50% (n=4)
  - Optimal value varies: GB10 vs RTX 5090 vs H100

### SGLang Alternative
```bash
python -m sglang.launch_server \
  --model-path unsloth/Qwen3.6-27B-NVFP4 \
  --speculative-algo NEXTN \
  --speculative-num-steps 3 \
  --speculative-eagle-topk 1 \
  --speculative-num-draft-tokens 4
```

## RTX 5090 (32 GB VRAM) — Known Issue

**⚠️ unsloth NVFP4 is too large for RTX 5090.** 26.4 GB weights + KV cache + working memory exceeds 32 GB VRAM. Multiple users confirmed: "impossible to run... even limiting context to 8192."

The MoE 35B-A3B variant can actually fit on 5090 because its active weights per forward pass are smaller, but the dense 27B NVFP4 cannot.

### Workarounds for 5090
1. **GGUF UD-Q4_K_XL** (~16 GB) — best fit:
   ```bash
   ./llama-server -hf unsloth/Qwen3.6-27B-GGUF:UD-Q4_K_XL \
     --ctx-size 8192 --temp 0.7 --top-p 0.8 --top-k 20 \
     --chat-template-kwargs '{"enable_thinking":false}' \
     --port 8080
   ```
2. **Reduce `--max-model-len`** aggressively (to 4096 or less) — still likely OOM
3. **`--kv-cache-dtype fp8`** + `--gpu-memory-utilization 0.85` — may help but uncertain
4. **Third-party quant:** `NeuralNet-Hub/Qwen3.6-27B-NVFP4` (28.6 GB — even larger, not better for 5090)

### CUDA Version Note
Unsloth docs warn: "Do NOT use CUDA 13.2 as you may get gibberish outputs. Use below CUDA 13.2 or CUDA 13.3."

## Memory Budget (27B NVFP4)

| Component | Approx Size |
|-----------|-----------|
| Model weights | 26.4 GB |
| KV cache (256K ctx, fp16) | ~8-12 GB |
| KV cache (256K ctx, fp8) | ~4-6 GB |
| CUDA graph profiling | ~1.5 GB |
| Working memory | ~3-5 GB |
| **Total (fp16 KV)** | ~40-49 GB |
| **Total (fp8 KV)** | ~36-43 GB |

Neither fits in 32 GB. Fits comfortably on 48+ GB cards (RTX PRO 6000, RTX 5090 Dual).

## References
- Model card: https://huggingface.co/unsloth/Qwen3.6-27B-NVFP4
- Unsloth docs: https://unsloth.ai/docs/models/qwen3.6
- Discussions: https://huggingface.co/unsloth/Qwen3.6-27B-NVFP4/discussions
  - #1 "Why is it too big?" — size discussion
  - #2 "Impossible to run in a 5090" — confirmed 5090 OOM
  - #4 "MTP added in!" — MTP support confirmed working

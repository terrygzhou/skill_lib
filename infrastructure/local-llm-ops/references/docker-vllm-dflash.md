# Docker vLLM + DFlash Speculative Decoding Setup

## Session: 2026-06-05

## DFlash Architecture

DFlash uses a **draft model** to speculatively generate tokens, which the **target model** then verifies. Accepted tokens skip full forward passes, accelerating throughput.

## Verified Setup

### vLLM Version Check

Confirmed working on `vllm 0.19.2rc1.dev134+gfe9c3d6c5.cu130` (nightly build).

**Flag support verification:**
- `EngineArgs` has `attention_backend` ✅
- `EngineArgs` has `speculative_config` (dict) ✅ — **NOT individual flags**
- `SpeculativeConfig` has `model`, `num_speculative_tokens`, `draft_tensor_parallel_size` ✅

### ⚠️ Gated Repo — DFlash Requires HF Authentication

`z-lab/Qwen3.6-27B-DFlash` on HuggingFace returns **401 error** without authentication:

```
OSError: You are trying to access a gated repo.
401 Client Error. Cannot access gated repo for url https://huggingface.co/z-lab/Qwen3.6-27B-DFlash/resolve/main/config.json.
Access to model z-lab/Qwen3.6-27B-DFlash is restricted.
```

**Action required:**
1. Request access at https://huggingface.co/z-lab/Qwen3.6-27B-DFlash (click "Agree and access repository")
2. Authenticate on host: `huggingface-cli login --token <token>`
3. Download locally (preferred) or mount HF cache into Docker

**Without auth, container enters restart loop:** crash → `restart: on-failure` → crash again.

### DFlash Model Info

- Model: `z-lab/Qwen3.6-27B-DFlash` on HuggingFace
- Downloads: ~77K (as of June 2026)
- Tags: `dflash`, `speculative-decoding`, `qwen3`, `diffusion-language-model`, `text-generation`
- Paper: arxiv:2602.06036
- Source: https://huggingface.co/z-lab/Qwen3.6-27B-DFlash

### ⚠️ CRITICAL: AWQ-INT4 + DFlash Requires `--dtype bfloat16`

**Discovered 2026-06-05.** When using an AWQ-INT4 main model with DFlash speculative decoding, `--dtype half` or `--float16` causes a dtype mismatch at inference:

```
RuntimeError: expected mat1 and mat2 to have the same dtype, but got: float != c10::Half
```

**Root cause:** The AWQ Marlin kernel (`CompressedTensorsWNA16`) dequantizes to fp32 during compute even with `--dtype half`. The DFlash FC adapter has fp16 weights — fp32 activations hitting fp16 weights crashes in `combine_hidden_states()` → `self.model.fc()`.

**Fix:** Use `--dtype bfloat16`. The Marlin kernel produces bf16 activations with this flag, compatible with the DFlash layers.

**Error signature:**
```
File "qwen3_dflash.py", line 588, in combine_hidden_states
  result = self.model.fc(hidden_states)
RuntimeError: expected mat1 and mat2 to have the same dtype, but got: float != c10::Half
```

**Note:** Only affects AWQ-quantized main models. Non-quantized (fp16/bf16) models work with `--dtype half`.

### ⚠️ CRITICAL: `--speculative-config` JSON Format

In vLLM `0.19.2rc1`+, speculative decoding is configured via **`--speculative-config`** taking a JSON string. The **individual flags** (`--speculative-model`, `--num-speculative-tokens`, `--speculative-draft-tensor-parallel-size`) cause `unrecognized arguments` error:

```
vllm: error: unrecognized arguments: --speculative-model z-lab/Qwen3.6-27B-DFlash --num-speculative-tokens 16 --speculative-disable-by-batch-size 8
```

### Docker Compose Configuration

```yaml
services:
  vllm:
    image: vllm/vllm-openai:cu130-nightly
    container_name: vllm-dflash
    restart: on-failure
    ipc: host
    runtime: nvidia
    ports:
    - 8080:8000
    volumes:
    - /home/terry/llms/vllm/Qwen3.6-27B-AWQ-INT4/:/model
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
    - --tensor-parallel-size
    - '1'
    - --gpu-memory-utilization
    - '0.95'
    - --max-model-len
    - '20000'              # see OOM section — no quantized KV cache fallback
    - --dtype
    - bfloat16             # REQUIRED for AWQ+DFlash (not half — Marlin dequant bug)
    - --max-num-batched-tokens
    - '4096'
    - --kv-cache-dtype
    - auto                  # only auto/float16/bfloat16 work with non-causal
    - --default-chat-template-kwargs
    - '{"enable_thinking": false}'
    - --speculative-config
    - '{"model": "/dflash", "num_speculative_tokens": 16, "draft_tensor_parallel_size": 1}'
    - --enable-auto-tool-choice
    - --tool-call-parser
    - qwen3_coder
    - --enable-chunked-prefill
    - --enforce-eager
    - --trust-remote-code
```

### Parameter Reference

| Parameter | Value | Purpose |
|---|---|---|
| `--tensor-parallel-size` | 1 | Single GPU |
| `--gpu-memory-utilization` | 0.95 | Aggressive VRAM usage |
| `--max-model-len` | 20000 | Working max on RTX 5090 (32GB) — see OOM section |
| `--max-num-batched-tokens` | 4096 | Batch size limit |
| `--kv-cache-dtype` | auto | Only auto/float16/bfloat16 work with non-causal attention |
| `--speculative-config` | JSON string | Speculative decoding config (see below) |
| `--enable-auto-tool-choice` | — | Auto tool selection |
| `--tool-call-parser` | qwen3_coder | Qwen3 coder parser |
| `--enable-chunked-prefill` | — | Chunked prefill for long contexts |
| `--enforce-eager` | — | Disables CUDAGraphs, saves VRAM |
| `--trust-remote-code` | — | Trust remote model code |

**Speculative-config JSON fields:**

| JSON Key | Value | Description |
|---|---|---|
| `model` | `z-lab/Qwen3.6-27B-DFlash` | HF model ID of DFlash draft model |
| `num_speculative_tokens` | `16` | Number of speculative tokens to propose per step |
| `draft_tensor_parallel_size` | `1` | Tensor parallel size for draft model |

### Verifying Correct Configuration

Check vLLM logs for the parsed config (note: `kv_cache_dtype` will be `auto` — the only option that works with DFlash's non-causal attention):

```
(APIServer pid=1) INFO ... non-default args: {
  ...
  'speculative_config': {
    'model': '/dflash',
    'num_speculative_tokens': 16,
    'draft_tensor_parallel_size': 1
  },
  'kv_cache_dtype': 'auto',
  'enable_chunked_prefill': True
}
```

### Identifying Individual vs JSON Config Format

Run this inside the vLLM container to check which format is supported:

```bash
docker exec <container> python3 -c "
from vllm.engine.arg_utils import EngineArgs
import dataclasses
fields = [f.name for f in dataclasses.fields(EngineArgs)]
spec_individual = [f for f in fields if 'specul' in f.lower()]
print('Individual speculative flags:', spec_individual)
print('Has speculative_config:', 'speculative_config' in fields)
"
```

If `speculative_config` is the only field, use JSON format. If individual flags exist too, both formats work.

## Pre-Launch Checklist

1. **Get HF access:** https://huggingface.co/z-lab/Qwen3.6-27B-DFlash
2. **Download DFlash model locally** (avoids runtime auth):
   ```bash
   huggingface-cli login --token <token>
   huggingface-cli download z-lab/Qwen3.6-27B-DFlash \
     --local-dir /home/terry/workspace/models/qwen3.6-27b-dflash \
     --local-dir-use-symlinks False
   ```
3. **Stop + remove old container** (free VRAM):
   ```bash
   docker stop vllm-lang 2>/dev/null; docker rm vllm-lang 2>/dev/null
   sleep 2
   ```
4. **Verify VRAM is freed:** `nvidia-smi --query-gpu=memory.free --format=csv,noheader`
5. **Launch DFlash container** via docker-compose

## Troubleshooting

### "unrecognized arguments: --speculative-model"

**Cause:** Using individual flags (`--speculative-model`, `--num-speculative-tokens`) in vLLM 0.19.2rc1+

**Fix:** Replace with `--speculative-config` JSON string.

### Container Restart Loop (401 Error)

**Cause:** DFlash model is gated on HF and no auth is configured.

**Fix:** Either mount HF credentials or download locally first. See Pre-Launch Checklist above.

### FlashInfer Backend Not Found

If `--attention-backend flashinfer` is rejected, pull a newer nightly image.

### OOM During Draft Model Load

DFlash draft model + target model both need to fit in VRAM. If OOM:
1. **Primary fix:** Reduce `--max-model-len` — no quantized KV cache fallback with DFlash
2. Increase `--gpu-memory-utilization` from 0.95 to 0.98
3. Reduce `--num-speculative-tokens` from 16 to 8
4. Use a smaller target model quantization

## ⚠️ KV Cache DType — Backend + Non-Causal Compatibility Matrix

DFlash requires `use_non_causal=True`. This **fundamentally changes** which attention backends are eligible, and consequently which `--kv-cache-dtype` values work:

### Actual Behavior (verified 2026-06-05)

| `--kv-cache-dtype` | Works with DFlash? | Actual reason |
|---|---|---|
| `auto` / `float16` / `bfloat16` | ✅ | FLASH_ATTN backend selected (supports non-causal + unquantized) |
| `fp8` / `fp8_e4m3` | ❌ | No backend supports BOTH fp8 AND non-causal: FLASH_ATTN rejects fp8, FLASHINFER rejects non-causal |
| `turboquant_k8v4` | ❌ | Hybrid model (attention + Mamba) — TurboQuant requires uniform attention layers |
| `turboquant_4bit_nc` | ❌ | Same hybrid model restriction |
| `turboquant_3bit_nc` | ❌ | Same hybrid model restriction |
| `nvfp4` | ❌ | No backend supports nvfp4 + non-causal |
| `int8_per_token_head` | ❌ | No backend supports this + non-causal |
| `fp8_per_token_head` | ❌ | No backend supports this + non-causal |

### Error Signatures

**fp8 + non-causal:**
```
ValueError: No valid attention backend found for cuda with
AttentionSelectorConfig(head_size=256, dtype=torch.float16,
kv_cache_dtype=fp8, use_non_causal=True)
Reasons: {
  FLASH_ATTN: [kv_cache_dtype not supported],
  FLASHINFER: [non-causal attention not supported],
  TRITON_ATTN: [non-causal attention not supported],
  FLEX_ATTENTION: [kv_cache_dtype not supported],
  TURBOQUANT: [kv_cache_dtype not supported, non-causal attention not supported]
}
```

**TurboQuant + hybrid model:**
```
NotImplementedError: TurboQuant KV cache is not supported for hybrid
(attention + Mamba) models. Boundary layer protection requires uniform
attention layers.
```

### Full CacheDType Enum (vLLM 0.19.2rc1)

`auto, float16, bfloat16, fp8, fp8_e4m3, fp8_e5m2, fp8_inc, fp8_ds_mla, turboquant_k8v4, turboquant_4bit_nc, turboquant_k3v4_nc, turboquant_3bit_nc, int8_per_token_head, fp8_per_token_head, nvfp4`

Of these, only **3** work with DFlash: `auto`, `float16`, `bfloat16`.

### Attention Backend Support Comparison (Standard / Non-Causal)

| Backend | KV Cache DTypes | Non-Causal? |
|---|---|---|
| `flashinfer` | `auto`, `float16`, `bfloat16`, `fp8`, `fp8_e4m3` | ❌ |
| `flash_attn` | `auto`, `float16`, `bfloat16` | ✅ |
| `flex_attention` | `auto`, `float16`, `bfloat16` | ✅ |
| `turboquant_attn` | `turboquant_*` variants | ❌ |

**Bottom line for DFlash:** DFlash uses non-causal. With `--kv-cache-dtype auto`/`float16`/`bfloat16`, FLASH_ATTN is selected. With fp8+, no backend supports the combination → error.

## Notes

- The DFlash draft model is a compressed, fast model designed specifically for speculative decoding with Qwen3.6-27B
- **DFlash crucially requires non-causal attention** — this blocks ALL quantized KV cache options (fp8, turboquant, nvfp4). Only fp16 works.
- `--enable-chunked-prefill` handles long prompts by processing them in chunks, reducing peak VRAM usage
- The DFlash paper (arxiv:2602.06036) describes the diffusion-based speculative decoding approach
- Working config on single RTX 5090 (32GB): `--max-model-len 20000 --kv-cache-dtype auto --enforce-eager`

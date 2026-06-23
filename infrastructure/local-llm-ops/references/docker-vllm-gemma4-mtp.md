# Gemma-4-31B-IT-NVFP4 + MTP Assistant Drafter on RTX 5090

## Model Layout (June 2026)

```
/home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4/
  ├── config.json               # Main model: Gemma4ForConditionalGeneration, NVFP4, 60 layers
  ├── model-00001-of-00004.safetensors  (4 shards, ~31GB total)
  │ ...
  └── docker-compose.yml        # Active compose file

/home/terry/llms/vllms/Gemma-4-31B-IT-MTP-Assistant/
  ├── model.safetensors         # 939MB MTP drafter
  ├── config.json               # gemma4_assistant
  ├── generation_config.json    # is_assistant:true, num_assistant_tokens:6
  ├── tokenizer.json, tokenizer_config.json, README.md
```

## Drafter Config (from generation_config.json)

```json
{
  "is_assistant": true,
  "num_assistant_tokens": 6,
  "num_assistant_tokens_schedule": "constant",
  "bos_token_id": 2,
  "eos_token_id": [1, 106, 50],
  "pad_token_id": 0,
  "temperature": 1.0,
  "top_k": 64,
  "top_p": 0.95
}
```

## Docker Compose

Full compose file at `~/llms/vllms/Gemma-4-31B-IT-NVFP4/docker-compose.yml`.

**Container:** `vllm-gemma4`, port 8082
**Image:** `vllm/vllm-openai:v0.23.0-cu129`

## ⚠️ Critical Finding: Cannot Fit on 32GB RTX 5090

**This model CANNOT run on a 32GB RTX 5090.** Proven empirically via multiple attempts:

### Attempts Made

| Config | gpu-mem-util | max-seqs | ctx | Result |
|--------|-------------|----------|-----|--------|
| Full (MTP, 128K, 4 seq) | 0.90 | 4 | 128K | OOM at EngineCore init |
| Full (MTP, 128K, 4 seq) | 0.95 | 4 | 128K | OOM at EngineCore init |
| Full (MTP, 128K + enforce-eager) | 0.95 | 2 | 128K | OOM at EngineCore init |
| No MTP, 128K + enforce-eager | 0.95 | 2 | 128K | OOM at EngineCore init |
| No MTP, 64K + enforce-eager | 0.95 | 1 | 64K | OOM at EngineCore init |
| No MTP, 32K + enforce-eager | 0.95 | 1 | 32K | OOM at EngineCore init |
| Dummy weights, 128K + enforce-eager | 0.95 | 4 | 128K | OOM at EngineCore init |

### OOM Error Pattern

```
torch.OutOfMemoryError: CUDA out of memory.
Tried to allocate 2.62 GiB.
GPU 0 has a total capacity of 31.36 GiB of which 315.88 MiB is free.
Including non-PyTorch memory, this process has 31.04 GiB memory in use.
Of the allocated memory 30.22 GiB is allocated by PyTorch...
```

**Key numbers:**
- Model parameter allocation: **30.02 GiB** (even with `--load-format dummy` = zero weights!)
- Free after load: **~315-685 MiB**
- Subsequent allocation needed: **2.62 GiB** (for compilation or KV cache)
- Total GPU capacity: **31.36 GiB** (32GB card after driver reservation)

**Why:** Gemma4-31B has 60 transformer layers, hidden_size=5376, 32 attention heads, 16 KV heads, intermediate_size=21504. Even with NVFP4 (4-bit) quantization, the parameter tensors and their meta-structures require ~30 GiB at load time. This is an architecture-level constraint, not a weight-file issue.

### Required Hardware

| GPU | VRAM | Fits? |
|-----|------|-------|
| RTX 5090 | 32GB | ❌ — OOM at init |
| RTX 6000 Ada | 48GB | ✅ — enough headroom |
| A6000 | 48GB | ✅ |
| A100-80GB | 80GB | ✅ — plenty of room |

### What You Could Run Instead on 32GB

- **Qwen3.6-27B-NVFP4-MTP** — Already running on port 8080. Fits with 110K context, MTP, and tool calling
- **Qwen3.6-27B-AWQ-INT4** — ~16GB weights, 128K context possible
- **Gemma-4-27B (if available)** — Smaller dense variant might fit

## OOM Troubleshooting

### Symptom: Unable to Free GPU Memory

After removing the `vllm-gemma4` container, a zombie `VLLM::EngineCore` process may persist:

```bash
# Check for zombie
nvidia-smi | grep VLLM::EngineCore
ps aux | grep VLLM::EngineCore

# Must kill with SIGKILL (SIGTERM may not free GPU memory)
sudo kill -9 <PID>

# Or with the user's kill permission
sudo kill -9 $(pgrep -x 'VLLM::EngineCore')
```

**Root cause:** Docker containers with `ipc: host` can orphan child processes (EngineCore) that persist after `docker rm`. The EngineCore holds CUDA context even after the container is gone.

**Verification:**
```bash
nvidia-smi --query-gpu=memory.used --format=csv,noheader  # Should show ~2 MiB when free
```

### Other Memory-Saving Measures (already tried, insufficient)

- `--enforce-eager` — saves ~1.5 GiB by skipping CUDA graphs
- `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` — reduces fragmentation (helped marginally: 315→685 MiB free)
- `--max-model-len 32768` — doesn't help because OOM happens before KV cache alloc
- `--max-num-seqs 1` — doesn't help because OOM happens before KV cache alloc
- `--load-format dummy` — proves it's architecture, not weights

## Key Lessons

1. **Gemma 4 IT variant uses a SEPARATE assistant model for MTP**, not embedded heads like Qwen3.5/3.6
2. The correct vLLM v0.23.0 speculative config is: `{"method":"gemma4_mtp","num_speculative_tokens":4,"model":"/mtp-draft"}`
   - `gemma4_mtp` is deprecated → use `"mtp"` going forward
   - The `model` key (not `draft_model`) holds the draft model path
   - Without `method`, vLLM defaults to `ngram` — method is REQUIRED
3. MTP draft model is auto-detected as `Gemma4MTPModel` with 4 layers
4. Always verify GPU is free with `nvidia-smi` BEFORE `docker compose up` — `restart: on-failure` with OOM causes infinite crash loops
5. Kill zombie EngineCore processes with `kill -9` after container removal
6. **30 GB model footprint at load time = requires 48GB+ GPU**

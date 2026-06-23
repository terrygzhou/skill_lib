# Docker vLLM — Gemma-4-31B-IT-NVFP4

**Session:** 2026-06-18

## Model Download

```bash
mkdir -p /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4
cd /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4
hf download nvidia/Gemma-4-31B-IT-NVFP4 --local-dir .
```

**Downloaded files:**
- `model-00001-of-00004.safetensors` — ~10GB
- `model-00002-of-00004.safetensors` — ~10GB
- `model-00003-of-00004.safetensors` — ~10GB
- `model-00004-of-00004.safetensors` — ~10GB
- `model.safetensors.index.json` — shard index
- `config.json` — architecture + NVFP4 quant config (modelopt v0.37.0)
- `chat_template.jinja` — 17KB, includes SI + tool call handling
- `tokenizer.json` — 31MB
- `tokenizer_config.json`, `generation_config.json`, `processor_config.json`
- `hf_quant_config.json` — quantization groups + ignore list
- Total: ~33GB

**Source:** https://huggingface.co/nvidia/Gemma-4-31B-IT-NVFP4

## Docker Compose Template

```yaml
services:
  vllm:
    image: vllm/vllm-openai:v0.23.0-cu129
    container_name: vllm-gemma4
    restart: on-failure
    ipc: host
    runtime: nvidia
    ports:
    - 8082:8000
    volumes:
    - /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4:/model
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
    - Gemma-4-31B
    - --language-model-only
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
    - '0.90'
    - --max-num-batched-tokens
    - '4096'
    - --enable-chunked-prefill
    - --enable-auto-tool-choice
    - --tool-call-parser
    - gemma4
```

## Key Config (from model config.json)

| Parameter | Value | Notes |
|---|---|---|
| `architectures` | `Gemma4ForConditionalGeneration` | Custom class — needs `--trust-remote-code` |
| `model_type` | `gemma4` | Hybrid text+vision+audio |
| `num_hidden_layers` | 60 | 5 full attention, 55 sliding attention |
| `hidden_size` | 5376 | |
| `intermediate_size` | 21504 | |
| `num_attention_heads` | 32 | |
| `num_key_value_heads` | 16 | GQA (5:1 ratio) |
| `num_global_key_value_heads` | 4 | Unified KV in global layers |
| `max_position_embeddings` | 262144 | 256K native |
| `sliding_window` | 1024 | Per-layer sliding window size |
| `vocab_size` | 262144 | Tokenizer vocab |
| `kv_cache_scheme` | fp8 float, 8-bit | Built into NVFP4 quant |
| `quant_method` | modelopt | NVIDIA Model Optimizer v0.37.0 |

## ⚠️ MTP Not Available

This model does NOT have `mtp_num_hidden_layers` in its config — speculative decoding is unavailable. The v0.23.0 "Gemma 4 MTP" feature in Model Runner V2 applies to the Unified variant only.

## Launch / Management

```bash
# Start
cd ~/llms/vllms/Gemma-4-31B-IT-NVFP4 && docker compose up -d

# Health check (wait ~2-3 min for cold start)
curl -s http://localhost:8082/health | python3 -m json.tool

# Test
curl -s http://localhost:8082/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"Gemma-4-31B","messages":[{"role":"user","content":"Say hello"}],"max_tokens":50,"temperature":0.1}' \
  | python3 -m json.tool

# Stop + remove
docker stop vllm-gemma4 2>/dev/null; docker rm vllm-gemma4 2>/dev/null
```

## Pitfalls

- **`--trust-remote-code` required** — without it, vLLM rejects `Gemma4ForConditionalGeneration` as unknown architecture
- **`--language-model-only` recommended** — without it, the vision tower loads (~1.5GB extra VRAM) and 16K tokens of KV budget go to encoder cache
- **Port 8082** — deliberately avoids conflict with Qwen3.6 containers on 8080
- **No MTP** — do not set `--speculative-config`; the model has no draft head weights

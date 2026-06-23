---
name: ollama
description: Configure, tune, and manage Ollama for local LLM serving — Modelfiles, environment variables, performance optimization, and integration with Hermes Agent.
version: 1.0.0
author: learning-session
metadata:
  ollama:
    tags: [ollama, modelfile, local-llm, perf-tuning, hermes-integration]
    related_skills: [local-llm-ops, self-hosted-ai-stack]
---

# Ollama

Ollama is the easiest way to run large language models locally. This skill covers configuration, performance tuning, and integration.

## Modelfile

A plain-text file (anywhere, suggest `~/.ollama/modelfiles/` or `~/workspace`) that defines model inference parameters.

### Valid Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `num_ctx` | int | Context window size in tokens |
| `num_gpu` | int | GPU layers to offload (99 = all) |
| `temperature` | float | Sampling temperature |
| `num_predict` | int | Max tokens to generate (-1 = unlimited) |
| `repeat_penalty` | float | Penalty for repetition (e.g. 1.1) |
| `use_mlock` | bool | Lock model in RAM (deprecated but functional) |
| `stop` | string | Stop sequences (multiple allowed) |
| `seed` | int | Random seed for reproducibility |
| `top_k` / `top_p` | int/float | Sampling parameters |
| `mirostat` / `mirostat_tau` / `mirostat_eta` | various | Mirostat sampling |

### NOT valid in Modelfile

| Parameter | Where it belongs |
|-----------|-----------------|
| `threads` | Env var (auto-detected by Ollama) |
| `num_batch` | Some llama.cpp builds, not stable Modelfile |
| `memory_map` | Not a Modelfile param |

### Example

```
FROM qwen3.6:27b

PARAMETER num_ctx 131072
PARAMETER num_gpu 99
PARAMETER temperature 0.8
PARAMETER num_predict -1
PARAMETER repeat_penalty 1.1
PARAMETER use_mlock true
```

### Usage

```bash
ollama create my-custom-model -f ~/.ollama/my-modelfile
ollama run my-custom-model
```

The `-f` flag is a path reference — the Modelfile lives wherever you put it. The model blob is stored in `~/.ollama/models/`.

## Environment Variables (Server-Level)

These configure the Ollama server globally, NOT individual models. Set via systemd override or shell export.

### GPU & Hardware

- **`CUDA_VISIBLE_DEVICES`** — Which NVIDIA GPUs to use (e.g. `0`)
- **`OLLAMA_LLM_LIBRARY`** — Override LLM library (bypass autodetection)

### Performance

- **`OLLAMA_NUM_THREADS`** — CPU thread count for non-GPU layers (e.g. `10`, auto-detected if omitted)
- **`OLLAMA_FLASH_ATTENTION`** — Enable flash attention (bool: `1`/`true`)
- **`OLLAMA_NUM_PARALLEL`** — Max parallel requests (default: `1`). Set to `1` for single-request workloads to reserve all VRAM. Setting higher splits VRAM between slots and degrades per-request throughput.
- **`OLLAMA_KEEP_ALIVE`** — Model unload timer (default: `5m`, `-1` = infinite)
- **`OLLAMA_LOAD_TIMEOUT`** — Load stall timeout (default: `5m`)
- **`OLLAMA_MAX_LOADED_MODELS`** — Max loaded models per GPU (default: `0` = unlimited)
- **`OLLAMA_CONTEXT_LENGTH`** — Default context length (auto-set based on VRAM)
- **`OLLAMA_MAX_QUEUE`** — Max queued requests (default: `512`)
- **`OLLAMA_GPU_OVERHEAD`** — VRAM reserve per GPU (bytes)

### CUDA-Specific

- **`GGML_CUDA_FORCE_MMQ`** — Force matrix multiplication quantization for CUDA
- **`LLAMA_ARG_FIT`** — Auto-fit memory options (default: `on`)
- **`LLAMA_ARG_FIT_TARGET`** — Target free VRAM margin in MiB

### Systemd Override Pattern

```ini
# /etc/systemd/system/ollama.service.d/override.conf
[Service]
Environment="CUDA_VISIBLE_DEVICES=0"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="GGML_CUDA_FORCE_MMQ=1"
```

Apply:
```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
```

**Check active env vars:**
```bash
systemctl show ollama.service -p Environment
```

### Architecture Note

- `/etc/systemd/system/ollama.service` — Base service unit (package-managed)
- `/etc/systemd/system/ollama.service.d/override.conf` — Drop-in override (your customizations survive package updates)
- Drop-in `Environment` entries are **appended** to base — they don't replace

## Installation & Updates

**Install (Linux):** Use the official install script — installs to `/usr/local/bin/ollama` and sets up a systemd service:
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Not snap, not apt — the official script is the only supported method on Pop OS / Ubuntu.

**Check version:**
```bash
ollama --version          # shows client version + warns if newer available
curl -s http://localhost:11434/api/version | python3 -m json.tool  # server version
```

**Update options:**

1. **Self-update on restart** (quickest — Ollama downloads new binary automatically):
   ```bash
   sudo systemctl restart ollama
   ```

2. **Explicit update command:**
   ```bash
   ollama update
   ```

3. **Re-run installer** (guaranteed, same as install):
   ```bash
   curl -fsSL https://ollama.com/install.sh | sh | sudo bash
   ```

**Check latest released version:**
```bash
curl -s https://api.github.com/repos/ollama/ollama/releases/latest | python3 -c "import sys,json; print(json.load(sys.stdin)['tag_name'])"
```

**Pitfalls (updates):**
- `ollama --version` shows a warning like `client version is 0.24.0` even when server is older — this is the **downloaded-but-not-running** newer client, not the active server. Check `/api/version` for the true running version.
- After restart self-update, verify with `systemctl show ollama.service` or check logs: `journalctl -u ollama --no-pager -n 20`.
- Ollama installs the server binary at `/usr/local/bin/ollama` — the CLI may be a symlink or separate binary at `~/.local/bin/ollama`.

## Hermes Agent Integration

Configure Hermes to use Ollama as a custom OpenAI-compatible provider:

```bash
hermes config set model.provider custom
hermes config set model.base_url "http://localhost:11434/v1"
hermes config set model.default your-ollama-model-name
hermes config set model.api_key "dummy"    # Ollama doesn't need auth
```

Ollama's default port is `11434`. The `/v1` path is the OpenAI-compatible endpoint.

Verify models available:
```bash
ollama list
```

## RTX 5090 Optimization (32GB VRAM)

For running 27B models at 128K context on RTX 5090:

**Modelfile:**
```
PARAMETER num_ctx 131072
PARAMETER num_gpu 99
```

**Env vars:**
```
CUDA_VISIBLE_DEVICES=0
OLLAMA_FLASH_ATTENTION=1
OLLAMA_NUM_PARALLEL=1           # Reserve all VRAM for single request
GGML_CUDA_FORCE_MMQ=1
```

## Pitfalls

- **`threads` is NOT a Modelfile parameter** — it's auto-detected. Setting it in a Modelfile causes `Error: unknown parameter 'threads'`. Use env vars or rely on auto-detection.
- **`use_mlock` shows deprecation warning** but still works.
- **Model names with slashes** (e.g. `ollama.com/library/qwen3`) work in `FROM` but the created model name uses the short form.
- **Sudo auth** can fail in piped sessions. Use `printf` + file + `sudo cp` as fallback when heredoc pipes to sudo timeout.

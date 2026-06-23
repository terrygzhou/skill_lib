# Ollama Modelfile + Systemd Setup (2026-06-04)

## Session: Ollama configuration for Qwen3.6:27B on RTX 5090

### Modelfile Created

**Location:** `~/.ollama/qwen3-27b.Modelfile`

```
FROM qwen3.6:27b

PARAMETER num_ctx 131072
PARAMETER num_gpu 99
PARAMETER temperature 0.8
PARAMETER num_predict -1
PARAMETER repeat_penalty 1.1
PARAMETER use_mlock true
```

**Model built:** `qwen3-27b-custom` (17 GB, sha256:7c7b7ade07a7)

### Pitfalls Discovered

1. **`threads` is NOT a valid Modelfile parameter.** Ollama's `envconfig/config.go` does not define it. `ollama create` fails with `Error: unknown parameter 'threads'`. Thread count is auto-detected by Ollama.

2. **`use_mlock` is deprecated.** Build succeeds with warning: `warning: parameter use_mlock is deprecated`. Functional for now.

3. **`GGML_CUDA_FORCE_MMQ`** is NOT in Ollama's envconfig source. It's a ggml/llama.cpp backend flag. Ollama may pass it through silently — verify with `OLLAMA_DEBUG=1`.

### Systemd Override Target

**File:** `/etc/systemd/system/ollama.service.d/override.conf`

**Content to write:**
```ini
[Service]
Environment="CUDA_VISIBLE_DEVICES=0"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="GGML_CUDA_FORCE_MMQ=1"
```

**Apply:**
```bash
# Write override (requires sudo)
echo '[Service]
Environment="CUDA_VISIBLE_DEVICES=0"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="GGML_CUDA_FORCE_MMQ=1"' | sudo tee /etc/systemd/system/ollama.service.d/override.conf

sudo systemctl daemon-reload
sudo systemctl restart ollama
```

**Sudo auth issue:** In this session, `sudo` failed 3× (password incorrect). May need manual terminal execution.

### Two-Layer Config Summary

| Layer | Scope | Example |
|---|---|---|
| **Env vars (systemd)** | All models on the server | `CUDA_VISIBLE_DEVICES=0`, `OLLAMA_FLASH_ATTENTION=1` |
| **Modelfile** | Single model only | `num_ctx`, `num_gpu`, `temperature`, `num_predict`, `repeat_penalty` |

### How to Create a Modelfile (General Pattern)

```bash
# 1. Create Modelfile anywhere
cat > /path/to/Modelfile << 'EOF'
FROM <model-name>
PARAMETER num_ctx <context-size>
PARAMETER num_gpu 99
PARAMETER temperature <temp>
EOF

# 2. Build
ollama create <alias> -f /path/to/Modelfile

# 3. Use
ollama run <alias> "Your prompt"
```

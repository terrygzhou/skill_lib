---
name: local-llm-ops
title: Local LLM Operations — llama.cpp & vLLM
description: Build, deploy, benchmark, and troubleshoot local LLM servers (llama.cpp and Docker vLLM) — GPU memory management, reasoning token tracking, systemd integration, performance tuning, and container orchestration.
tags: [llama.cpp, vLLM, llama-server, inference, GPU-offload, systemd, benchmarking, Docker, memory-optimization, reasoning-tokens, monitoring, prometheus, grafana]
---

# Local LLM Operations

End-to-end operations for local LLM inference: building and running llama.cpp servers, managing Docker-hosted vLLM, benchmarking performance, and troubleshooting GPU/memory issues.

## When to Use

- Deploying a local LLM (llama.cpp or vLLM) on Linux
- Benchmarking model speed, accuracy, or reasoning overhead
- Diagnosing slow responses, empty outputs, or VRAM bottlenecks
- Tuning server flags for throughput vs. latency trade-offs
- Managing Docker vLLM containers (recreate, modify args, inspect config)
- Troubleshooting kswapd0 thrashing, context size caps, or model loading failures
- **Setting up Prometheus/Grafana for vLLM token usage monitoring**

---

## 1. llama.cpp Server

### Build from Source

```bash
cd ~/llama.cpp
mkdir -p build && cd build
cmake .. -DLLAMA_CUDA=ON -DCMAKE_BUILD_TYPE=Release
make -j$(nproc) llama-server
```

For Metal (macOS): `-DLLAMA_METAL=ON`.

### Memory Strategy: GPU-First

Load all layers on GPU and let VRAM overflow naturally to RAM for KV cache:

**✅ Recommended:**
- `--n-gpu-layers 99` — offload all layers to GPU
- Omit `--mlock` — kernel manages memory better on RAM-rich systems
- Omit `--no-mmap` — lazy mmap loading is the default and most efficient

**❌ Anti-pattern (RAM-constrained systems):** `--mlock` + `--no-mmap` together causes kswapd0 thrashing when model + cache approaches available RAM. The kernel can't reclaim pages → kswapd0 spins (9-25% CPU).

**⚠️ However on RAM-rich systems (free RAM > 20GB after model load), `--no-mmap` alone or with `--mlock` can SIGNIFICANTLY REDUCE TTFT (1.8-2.3×)** by eliminating page faults. Verified on RTX 5090 + 60GB RAM + Qwen3.6-27B-Q5 (131K ctx): TTFT dropped from 54s→35s (code) and 94s→50s with kswapd0 at 0% CPU.

**Rule of thumb:** If free RAM after model load > 20GB, `--no-mmap` is beneficial. If < 10GB, omit it.

**⚠️ `--mlock` requires `LimitMEMLOCK=infinity` in systemd.** Without it, `mlock()` fails silently on every tensor (64KB default RLIMIT). If you add `--mlock`, add `LimitMEMLOCK=infinity`. If you don't want to touch ulimits, use `--no-mmap` alone.

**Batch-size tuning:** On RTX 5090 + Qwen3.6-27B, `--batch-size 4096` performs equivalently to `8192` for single-user workloads with lower peak VRAM. Start at 4096.

**KV cache spillover:** llama.cpp automatically spills KV cache to RAM when VRAM fills — no manual flag needed.

### Common Server Flags

| Flag | Effect | Recommendation |
|---|---|---|
| `--n-gpu-layers N` | Offload N transformer layers to GPU | `-1` or `99` (all) |
| `--ctx-size N` | Context window in tokens | 16384-65536 depending on VRAM |
| `--batch-size N` | Parallel prompt processing | 4096-8192 |
| `--ubatch-size N` | Physical GPU micro-batch | 1024-4096 |
| `--threads N` | CPU threads for inference | Match core count |
| `--flash-attn 1` | Flash attention (lower VRAM) | Always `1` |
| `--cache-type-k/v N` | KV cache key/value type | `f16` (default), `q8_0` (2× memory), `q4_0` (minimal) |
| `--mlock` | Lock model in RAM | Only if `LimitMEMLOCK=infinity` |
| `--no-mmap` | Disable mmap loading | Only if free RAM > 20GB |
| `--cont-batching` | Continuous batching | Use for server mode |
| `--slots` | Slot scheduling | Use for concurrent requests |
| `--parallel N` | Max parallel decodes | 1 for single user |
| `--timeout N` | Request timeout (seconds) | 600 for large-context models |
| `--reasoning` | Reasoning mode | `on` (default), `off`, `auto` |

### Systemd Service Setup

```ini
[Unit]
Description=llama.cpp server - {MODEL-NAME}
After=network.target

[Service]
Type=simple
User={USER}
WorkingDirectory=/home/{USER}/llms
LimitMEMLOCK=infinity
ExecStart=/home/{USER}/llama.cpp/build/bin/llama-server \
  --model /home/{USER}/llms/gguf/{MODEL}.gguf \
  --host 0.0.0.0 --port 8080 \
  --ctx-size 65536 --batch-size 4096 --ubatch-size 1024 \
  --n-gpu-layers 99 --threads {NPROC} --flash-attn true \
  --cont-batching --slots --parallel 1 --timeout 600
Restart=on-failure
RestartSec=10
StandardOutput=append:/home/{USER}/llms/logs/llamacpp.log
StandardError=append:/home/{USER}/llms/logs/llamacpp.log

[Install]
WantedBy=multi-user.target
```

Commands:
```bash
sudo systemctl daemon-reload
sudo systemctl restart llamacpp-server
systemctl status llamacpp-server --no-pager -l
tail -f ~/llms/logs/llamacpp.log
```

---

## 2. Docker-Hosted vLLM

### Start / Stop vLLM

Config is at `/home/terry/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml`. Manage via docker compose:

| Task | `vllm-dflash` (AWQ-INT4 + DFlash) | `vllm-lang` (NVFP4 lang-fixer) |
|---|---|---|
| **Compose file** | `~/llms/vllm/Qwen3.6-27B-AWQ-INT4/docker-compose.yml` | `~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml` |
| **Start** | `docker compose -f ~/llms/vllm/Qwen3.6-27B-AWQ-INT4/docker-compose.yml up -d` | `docker compose -f ~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml up -d` |
| **Stop** | `docker stop vllm-dflash 2>/dev/null; docker rm vllm-dflash 2>/dev/null` | `docker stop vllm-lang 2>/dev/null; docker rm vllm-lang 2>/dev/null` |
| **Restart** | Stop + remove, then Start | Stop + remove, then Start |

**Confirmed working (2026-06-05):** Both containers have been verified end-to-end. The `docker compose down && docker compose up -d` pattern reliably swaps between model variants on port 8080.
| **Status** | `docker ps --filter name=vllm-dflash` | `docker ps --filter name=vllm-lang` |
| **Logs** | `docker logs --tail 50 vllm-dflash` | `docker logs --tail 50 vllm-lang` |

### ⚠️ Port Conflict on Restart

When restarting after config changes, the **old container** may still hold port 8080, causing `Bind for 0.0.0.0:8080 failed: port is already allocated`.

**Fix:** Stop AND remove the old container before starting:

### ⚠️ VRAM Constraint — Stop Before Swap

When swapping to a new vLLM container (new image, new flags, or same image with fix), you MUST stop and remove the old one first. GPU VRAM is not released until the container is fully removed:

```bash
docker stop vllm-lang 2>/dev/null    # stops the process → frees VRAM on GPU
docker rm vllm-lang 2>/dev/null      # removes the container record
sleep 2                               # allow GPU to settle
nvidia-smi --query-gpu=memory.used --format=csv,noheader  # verify free
docker compose -f <path> up -d        # start the replacement
```

**Why:** Docker containers hold GPU memory allocations until the container exits. Simply creating a new container with the old one still running leads to OOM on a 32GB card. Always stop → remove → verify VRAM free → start replacement.

### ⚠️ Zombie VLLM::EngineCore Process

After removing a vLLM Docker container, the child `EngineCore` process may persist as a zombie, still holding 31+ GiB of GPU memory:

```bash
# Check for zombie
nvidia-smi | grep VLLM::EngineCore          # still shows memory usage
ps aux | grep VLLM::EngineCore               # PID that can't be found by docker

# Must use SIGKILL — SIGTERM may NOT free GPU memory
sudo kill -9 <PID>
```

**Root cause:** Docker containers with `ipc: host` can orphan the multiprocessing EngineCore child process after `docker rm`. The child survives with its CUDA context intact.

**Verify GPU is truly free:**
```bash
nvidia-smi --query-gpu=memory.used --format=csv,noheader
# Should show ~2 MiB when nothing is running
```

### ⚠️ OOM Patterns — Docker vLLM 27B on 32GB GPU

**The NVFP4 (4-bit) Qwen3.6-27B loads at ~17.91 GiB.** After CUDA graph profiling, KV cache for 110K context, and working memory, only ~1.26 GiB remains free on a 32 GB RTX 5090:

| Request type | Outcome | Reason |
|---|---|---|
| Single-turn chat (< 2K input) | ✅ Works | Minimal prefill memory |
| Chain-of-thought / long context | ⚠️ Risk | Prefill allocates additional VRAM |
| lm-eval ARC/MMLU/HellaSwag | ❌ OOM | Long prompts + fewshot exceed headroom |
| Multiple concurrent requests | ❌ OOM | KV cache × `max_num_seqs` |
| CUDA graph warmup at startup | ⚠️ Borderline | Profiling allocates ~1.5 GiB extra |

- **`Connection reset by peer` = OOM, not network.** vLLM silently crashes when `torch.cuda.alloc()` fails mid-request
- **Infinite restart loop:** Docker's `restart: on-failure` (unlimited retries) keeps trying; each attempt OOMs again
- **Mitigations before load tests:**
  1. Add `--enforce-eager` — skips CUDA graphs, saves ~1.5 GiB, slightly slower decode
  2. Lower `--gpu-memory-utilization` to 0.85 — frees ~2 GiB
  3. Reduce `--max-model-len` to 32K — shrinks KV cache reservation
  4. Switch to AWQ-INT4 variant if available (lower total VRAM)
- **Recovery from crash loop:** `docker stop && docker rm`, verify GPU free with `nvidia-smi`, edit compose file, then restart

### Snapshot Images (Entrypoint Override Pattern)

Some custom vLLM images on this system are snapshots committed with `--entrypoint sleep` and `cmd infinity` (e.g., `vllm-lang-fixer-snapshot:latest`). To run them as a server:

```bash
docker run -d --name vllm-lang --runtime nvidia --ipc host \
  --entrypoint vllm \
  vllm-lang-fixer-snapshot:latest \
  serve /model \
  --served-model-name Qwen3.6-27B \
  ...other flags...
```

The `--entrypoint vllm` override is **required** — the default entrypoint is `sleep`, not `vllm`.

### Inspecting Current Settings

```bash
# Find the vLLM PID in the container
docker exec vllm-lang pgrep -f 'vllm serve' | head -1
# Or check non-default args from compose file
cat ~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml
# Health and version
curl -s http://localhost:8080/health
curl -s http://localhost:8080/version
```

### ⚠️ vLLM Container Silent Crash

The `vllm-lang` container can crash silently (OOM, GPU driver issue, or system restart) without producing visible errors. When Codex, OpenCode, or LiteLLM suddenly fail with connection errors, always verify the container is running as a first step:

```bash
# Quick check
docker ps --filter name=vllm-lang --format "{{.Status}}"

# If empty, restart
cd ~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4 && docker compose up -d

# Wait and verify
sleep 5 && curl -s http://localhost:8080/health
```

The container has `restart: on-failure` but certain OOM conditions cause the Docker daemon to stop trying after repeated failures. Always restart manually after crash and check `docker logs vllm-lang --tail 20` to see the exit reason.

### ⚠️ 27B Model on 32GB GPU — Quantization Required

Qwen3.6-27B in bf16 is ~54GB — cannot fit on RTX 5090 (32GB). **Quantization is mandatory.**

| Variant | Sizing | Result on 32GB RTX 5090 |
|---|---|---|
| Full bf16 | ~54GB | OOM — hangs during weight loading |
| NVFP4 (unsloathed, Docker) | ~27GB | Container crash during model init |
| NVFP4 (unsloathed, bare-metal vLLM) | ~26.4 GB | **OOM** — weights + KV cache + working memory exceed 32GB even at 8192 ctx |
| AWQ-INT4 | ~16GB | Works *only* with flat directory mount (see below) |

**For bare-metal vLLM on 32GB GPU:** unsloth NVFP4 (26.4 GB weights) is too large — KV cache overhead pushes total well past 32GB. Use GGUF UD-Q4_K_XL (~16 GB) via llama.cpp instead. See `references/unsloth-nvfp4-vllm.md` for bare-metal vLLM commands with MTP speculative decoding on 48+ GB GPUs.

**All three variants were tested in June 2026 — only AWQ-INT4 with flat-dir mount succeeds on Docker.**

**The HF cache symlink trap:** Mounting `~/.cache/huggingface/` into Docker WORKS for the HF cache directory listing (models appear present) but fails silently during weight loading because the blob/snapshot symlink layout doesn't resolve inside the container. The model appears stuck (logs show no error, no progress past `parallel_state`). **Always** download to a flat directory for Docker vLLM.

**Recommended vLLM flags for 27B on 32GB:**
```
--gpu-memory-utilization 0.9
--max-model-len 16384        # drop to 8192 if still OOM
--enforce-eager              # skip CUDAGraphs, saves VRAM
--kv-cache-dtype fp8_e4m3    # halve KV cache memory
```

### Acquiring Model Weights

> **CLI migration:** `huggingface-cli download` no longer works (June 2026). Use `hf download` instead.

**Flat directory (no symlinks) — Docker-safe:**

```bash
# Using hf CLI (replaces deprecated huggingface-cli)
mkdir -p ~/llms/vllms/Qwen3.6-27B-int4-AutoRound
cd ~/llms/vllms/Qwen3.6-27B-int4-AutoRound
hf download Lorbus/Qwen3.6-27B-int4-AutoRound --local-dir .
```

**Why flat dir over HF cache:** The HF cache (`~/.cache/huggingface/hub/`) uses a blob-reference layout with symlinks (`snapshots/` → `../../blobs/`). These relative symlinks DO NOT resolve inside Docker containers. Mounting the flat directory is simpler, more reliable, and avoids "missing safetensors" errors at container startup.

**Check before downloading:** Always verify what exists first to avoid re-downloading 20GB+:
```bash
ls ~/workspace/models/                        # flat dirs
ls ~/.cache/huggingface/hub/ | grep -i qwen   # HF cache
```

### Modifying Server Arguments

**Single source of truth:**
```
/home/terry/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml
```

Edit the `command:` block in that file, then restart:
```bash
# Edit to change parameters
nano ~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml

# Then restart — MUST stop + remove old container first to free VRAM
docker stop vllm-lang 2>/dev/null; docker rm vllm-lang 2>/dev/null
sleep 2
docker compose -f ~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml up -d
```

**Do not** use `docker run` manually — the compose file is the single source of truth.

### Image tag — `:cu129` (current, June 2026)

**Current stable: v0.23.0** (replaces v0.22.1). vLLM dropped `cu130` after v0.20.0. All releases v0.20.1+ are `cu129`-only. On RTX 5090 with CUDA 13.0 host driver, `cu129` containers work via backward compatibility.

**v0.23.0 highlights:**
- DeepSeek-V4 matured across backends
- Model Runner V2 expanded to Llama and Mistral dense models
- **Gemma 4 MTP** added to Model Runner V2 — **but only for the Unified variant**, NOT the IT variant
- Rust frontend improvements, streaming `generate` endpoint

```yaml
image: vllm/vllm-openai:v0.23.0-cu129   # latest stable
```

### Gemma 4 MTP — Speculative Decoding via External Draft Model

The Gemma-4-31B IT variant (`Gemma-4-31B-IT-NVFP4`) has NO embedded MTP heads (`mtp_num_hidden_layers: 0`). Google provides a **separate MTP drafter model** for speculative decoding:

- **Drafter repo:** [google/gemma-4-31B-it-assistant](https://huggingface.co/google/gemma-4-31B-it-assistant) (~939MB)
- **Model type:** `gemma4_assistant` (auto-detected by vLLM as `Gemma4MTPModel`)
- **Architecture:** 4 layers, hidden_size=1024, 32 attention heads, 16 KV heads
- **Generation config:** `"is_assistant": true`, `"num_assistant_tokens": 6`
- **Speculative config method (v0.23.0):** `gemma4_mtp` — **deprecated, use `mtp` instead**

**Correct speculative config format (tested on vLLM v0.23.0):**
```json
{"method":"gemma4_mtp","num_speculative_tokens":4,"model":"/mtp-draft"}
```

The `model` key points to the draft model path — this is the correct parameter name, NOT `draft_model`. vLLM v0.23.0 available methods include: `gemma4_mtp`, `mtp`, `ngram`, `draft_model`, `eagle`, `eagle3`, `medusa`, `mlp_speculator`, `deepseek_mtp`, `qwen3_5_mtp`, etc. `gemma4_mtp` emits a deprecation warning — use `mtp` going forward. Without a `method` key vLLM defaults to `ngram` — you MUST specify the method explicitly for gemma4 MTP.

**Download the drafter to a separate directory:**
```bash
mkdir -p /home/terry/llms/vllms/Gemma-4-31B-IT-MTP-Assistant
cd /home/terry/llms/vllms/Gemma-4-31B-IT-MTP-Assistant
hf download google/gemma-4-31B-it-assistant --local-dir .
```

**Mount both models in docker-compose:**
```yaml
volumes:
- /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4:/model
- /home/terry/llms/vllms/Gemma-4-31B-IT-MTP-Assistant:/mtp-draft
```

**Speculative config in command:**
```yaml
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
- '0.85'
- --max-num-batched-tokens
- '4096'
- --enable-chunked-prefill
- --enforce-eager
- --enable-auto-tool-choice
- --tool-call-parser
- gemma4
- --speculative-config
- '{"method":"gemma4_mtp","num_speculative_tokens":4,"model":"/mtp-draft"}'
```

`num_speculative_tokens: 4` matches the drafter's 4 MTP layers. vLLM warns that `>1` runs multiple forward passes on the same MTP layer (lower acceptance rate). If VRAM is tight, reduce to 1.

### ⚠️ NVFP4 31B model variants — VRAM depends on architecture

**Full multimodal variant** (`nvidia/Gemma-4-31B-IT-NVFP4`, `Gemma4ForConditionalGeneration`, ~32.6GB): Does NOT fit on 32GB RTX 5090. Even with `--load-format dummy`, architecture consumes 30.02 GiB at init. Requires 48GB+ GPU. See `references/docker-vllm-gemma4-mtp.md` for full OOM reproduction.

**Text-only turbo variant** (`LilaRest/gemma-4-31B-it-NVFP4-turbo`, `Gemma4ForCausalLM`, ~19.3GB): **Fits on 32GB RTX 5090** at 128K context. Proven with `--gpu-memory-utilization 0.96` — 18.4 GiB weights, 8.52 GiB KV cache, 3.3 GiB free headroom. See `references/docker-vllm-gemma4-turbo.md`.

**KV cache shortfall at 128K on 32GB:** At `--gpu-memory-utilization 0.94`, available KV cache memory (8.05 GiB) is 0.47 GiB short of what 128K context needs (8.52 GiB). Bump to 0.96 to reclaim the gap. Use `--enforce-eager` as alternative if 0.96 is unacceptable — saves ~1.5 GiB from CUDA graphs.

**To verify whether a model has embedded MTP:**
```bash
python3 -c "import json; c=json.load(open('config.json')); print(c.get('text_config',{}).get('mtp_num_hidden_layers', 'NOT FOUND'))"
```
Returns a number → embedded MTP present. Returns `'NOT FOUND'` → no embedded MTP (but a separate assistant drafter may still be available).

### Gemma-4-31B-IT-NVFP4 (Docker vLLM)

**Model path:** `/home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4`
**Compose file:** `~/llms/vllms/Gemma-4-31B-IT-NVFP4/docker-compose.yml`
**Container:** `vllm-gemma4`, port 8082

**Architecture:** Gemma 4 31B, 60 hidden layers, hybrid attention (sliding-window + full), 256K native context. NVFP4 quantized via NVIDIA Model Optimizer v0.37.

**Key config parameters (from config.json):**
- `hidden_size`: 5376, `intermediate_size`: 21504
- `num_attention_heads`: 32, `num_key_value_heads`: 16, `num_global_key_value_heads`: 4
- `layer_types`: Mix of `sliding_attention` (window 1024) and `full_attention` (every 5th layer)
- `quant_algo`: NVFP4, `kv_cache_scheme`: fp8 float (8-bit)
- `max_position_embeddings`: 262144 (256K)

**Recommended launch flags (with MTP assistant drafter):**
```yaml
command:
- /model
- --served-model-name
- Gemma-4-31B
- --language-model-only       # Skip vision encoder (~1.5GB savings)
- --trust-remote-code         # Required for Gemma 4 architecture
- --quantization
- modelopt                    # NVIDIA ModelOpt NVFP4
- --max-model-len
- '131072'                    # 128K context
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
- --speculative-config
- '{"model": "/draft_model", "num_speculative_tokens": 6}'
```

**Volume mounts for MTP:**
```yaml
volumes:
- /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4:/model
- /home/terry/llms/vllms/Gemma-4-31B-IT-NVFP4/gemma-4-31B-it-assistant:/draft_model
```

**Without MTP (text-only, lower VRAM):** Remove `--speculative-config` and the second volume mount for the drafter. Keep all other flags.

**⚠️ `--trust-remote-code` is REQUIRED** — Gemma 4 uses custom architecture classes (`Gemma4ForConditionalGeneration`) that vLLM cannot load without it.

**⚠️ `--language-model-only` strongly recommended** — The multimodal model has a vision tower (27 layers, 1152 hidden) that adds ~1.5GB VRAM and 16K encoder cache tokens. For text-only workloads, skip it.

**Estimated VRAM on RTX 5090 (32GB):**\n- Model weights: ~16GB (NVFP4, single 19.6GB safetensors)\n- 128K FP8 KV cache: ~8-10GB\n- Working memory: ~2-3GB\n- Total: ~26-29GB (with `--language-model-only`)

**Turbo variant (text-only, 19.3GB):** `LilaRest/gemma-4-31B-it-NVFP4-turbo` is a pure `Gemma4ForCausalLM` with no vision tower, weighing 19.3GB vs 32.6GB. Fits on 32GB at 128K context with `--gpu-memory-utilization 0.96`. Uses 18.4 GiB weights + 8.52 GiB KV cache at 128K. See `references/docker-vllm-gemma4-turbo.md`.

See `references/docker-vllm-gemma4-mtp.md` for the full docker-compose template and troubleshooting.

### CVE-2026-22778 — Critical RCE via Video Input (May 2026)

**Severity:** Critical — remote code execution via crafted video/multimedia files.

**Vulnerability:** vLLM's video processing pipeline does not sanitize malicious video inputs. An attacker can send a crafted video to the `/v1/chat/completions` endpoint with a video URL/payload and achieve arbitrary code execution on the server.

**Impact:** Millions of exposed AI servers affected. Especially dangerous if vLLM is publicly accessible or exposed via Tailscale without auth.

**Mitigation:**
1. Update vLLM Docker image: `docker pull vllm/vllm-openai:latest` and recreate container
2. Restrict access behind auth (API key, VPN/Tailscale)
3. Monitor for patch releases addressing the CVE

**References:**
- https://www.ox.security/blog/cve-2026-22778-vllm-rce-vulnerability/
- https://arstechnica.com/information-technology/2026/05/millions-of-ai-agents-imperiled-by-critical-vulnerability-in-open-source-package/

### Startup Overhead After Config Changes

CUDAGraph-related flag changes trigger fresh torch.compile:
- First restart: ~70s compilation + profiling
- Subsequent restarts (cached): ~10-15s
- Cache persists in `/root/.cache/vllm/torch_compile_cache/` inside container

**NVFP4 lang-fixer cold boot timing (RTX 5090, 32GB):**
| Phase | Duration | Notes |
|---|---|---|
| Model weights load (6 shards, 19.18 GiB) | ~10s | Marlin NVFP4 kernel |
| torch.compile (range 1-4096) | ~26s | AOT cached for subsequent runs |
| Profiling/warmup | ~38s | CUDA graph profiling |
| **Total cold start** | **~65s** | Next start ~10-15s (cache hit) |

**DFlash AWQ cold boot:**
| Phase | Duration | Notes |
|---|---|---|
| Model weights load (AWQ-INT4) | ~10s | Marlin dequant kernel |
| Spec decoding init | ~5s | Draft model load |
| Profiling/warmup | ~15s | Non-causal attention init |
| **Total cold start** | **~30s** | 

### Language-Only Mode (No Tool Calling)

When you don't need function/tool calling (e.g., plain chat), remove both `--enable-auto-tool-choice` AND `--tool-call-parser` — they're a required pair, cannot have one without the other.

Full config for both modes in `references/docker-vllm-setup.md`.

### Key vLLM Flags

| Flag | Effect | Default |
|---|---|---|
| `--enforce-eager` | Disables CUDAGraphs (saves VRAM, less throughput) | off |
| `--max-num-seqs` | Max concurrent sequences/requests | 256 |
| `--max-num-batched-tokens` | Max tokens per batch | 5120 |
| `--kv-cache-dtype fp8` | Halves KV cache memory vs FP16 | auto |
| `--gpu-memory-utilization` | Fraction of VRAM to reserve | 0.9 |
| `--dtype` | Compute dtype (`auto`/`half`/`bfloat16`). **AWQ+DFlash requires `bfloat16`** — Marlin dequant kernel produces fp32 with `half`, crashing the DFlash FC layer | auto |
| `cudagraph_mode` | Sub-flag of `--compilation-config`: `--compilation-config.cudagraph_mode none` on Blackwell/SM120 GPUs (RTX 5090) to avoid `cudaErrorStreamCaptureInvalidated` crash on the MTP module during graph capture. Keeps torch.compile enabled but skips graph capture. | `default` (auto) |
| `--enable-auto-tool-choice` | Enable tool/function calling | off (requires `--tool-call-parser`) |
| `--tool-call-parser <name>` | Parser for tool calls (e.g. `qwen3_coder`, `hermes`) | none |
| `--default-chat-template-kwargs` | JSON string of default chat template params, e.g. `{"enable_thinking": false}` | none |

### ⚠️ Deprecated: `qwen3_5_mtp` → `mtp` (v0.22.1)

vLLM v0.22.1 emits a warning: `method 'qwen3_5_mtp' is deprecated and replaced with mtp.` The correct JSON for `--speculative-config` is now:

```
--speculative-config
- '{"method":"mtp","num_speculative_tokens":3}'
```

Both resolve to the same internal execution. Update any old config that still uses `qwen3_5_mtp`.

### vLLM v0.23.0 Speculative Method Enum

All valid `method` values for `--speculative-config` (from pydantic validation):

```
ngram, medusa, mlp_speculator, draft_model, suffix, custom_class, eagle,
eagle3, extract_hidden_states, deepseek_mtp, mimo_mtp, mimo_v2_mtp,
glm4_moe_mtp, glm4_moe_lite_mtp, glm_ocr_mtp, ernie_mtp, nemotron_h_mtp,
exaone_moe_mtp, exaone4_5_mtp, qwen3_next_mtp, qwen3_5_mtp, longcat_flash_mtp,
mtp, pangu_ultra_moe_mtp, step3p5_mtp, hy_v3_mtp, gemma4_mtp, dflash, ngram_gpu
```

Key notes:
- `gemma4_mtp` deprecated in favor of `mtp` but still works
- `model` key specifies the draft model path (for `draft_model`, `eagle`, `gemma4_mtp`, `mtp`)
- `num_speculative_tokens` controls how many draft tokens to propose
- Missing `method` defaults to `ngram` — always specify explicitly

### ⚠️ AutoRound int4 — Auto-Detected by vLLM

No explicit `--quantization` flag needed. vLLM reads `quantization_config.json` (`quant_method: auto-round`, `packing_format: auto_round:auto_gptq`) and handles it automatically. The model card confirms: `vllm serve "Lorbus/Qwen3.6-27B-int4-AutoRound"` — no quantization arg.

Contrast with `modelopt` (NVFP4) which requires `--quantization modelopt`. Verified at v0.22.1: AutoRound model loads at ~17.73 GiB with zero special flags.

### ⚠️ Multimodal Models Use ~1.5 GiB More VRAM

Vision+text models (no `--language-model-only`) need lower GPU memory headroom than text-only:

- `--gpu-memory-utilization 0.88` instead of 0.95. On Blackwell GPUs (RTX 5090) add `--compilation-config.cudagraph_mode none` to avoid MTP crash.
- `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (environment variable)
- Encoder cache takes 16K tokens of KV budget
- Image prefill allocates intermediate tensors (e.g., 272 MiB during vision compile)

First image request after restart can OOM if gpu_memory_utilization is too high. Start at 0.88 and tune up if stable.

### ⚠️ vLLM Open Issues (June 2026, v0.22.1)

| Issue | Status | Impact |
|-------|--------|---|
| **#33089** | **Open** | Multi-turn via `previous_response_id` — in-memory `response_store` is ephemeral across requests. Error: `"Response with id '...' not found."` |
| **#43244** | **Open** (PR #43247 Open) | `previous_response_id` drops `function_call`/`function_call_output` from stored context — tool calls lost on rehydration |
| **PR #44361** | **Open** | Fix for assistant `EasyInputMessageParam` handling — pending merge |
| **PR #41828** | **Merged** (v0.20.0+) | `developer` → `system` role folding — working |

**Bottom line:** Direct `Codex/OpenCode → vLLM` works for **single-turn** only. Multi-turn via `previous_response_id` is broken. The middleware chain (`Middleware :8082 → LiteLLM :4002 → vLLM :8080`) is the **only reliable path** for multi-turn + tool calling until upstream fixes merge.

### DFlash Speculative Decoding

**What it is:** A draft model (`z-lab/Qwen3.6-27B-DFlash`) speculatively generates tokens that the main target model verifies. This can significantly accelerate generation throughput.

**Current compose file:** `/home/terry/llms/vllm/Qwen3.6-27B-AWQ-INT4/docker-compose.yml` (container name: `vllm-dflash`)

**⚠️ KV cache dtype compatibility — CRITICAL for DFlash (non-causal attention):**
DFlash requires `use_non_causal=True`. This creates a hard constraint: **no quantized KV cache works with non-causal attention** because no attention backend supports both simultaneously.

| `--kv-cache-dtype` | Works with DFlash? | Why |
|---|---|---|
| `auto` / `float16` / `bfloat16` | ✅ | FLASH_ATTN backend supports non-causal + unquantized |
| `fp8` / `fp8_e4m3` | ❌ | FLASH_ATTN doesn't support fp8; FLASHINFER doesn't support non-causal |
| `turboquant_*` | ❌ | Blocked by hybrid (attention + Mamba) model architecture |
| `nvfp4`, `per_token_head` | ❌ | No backend supports these + non-causal |

**Error when fp8 is used with non-causal:**
```
ValueError: No valid attention backend found ... use_non_causal=True
Reasons: { FLASH_ATTN: [kv_cache_dtype not supported], FLASHINFER: [non-causal attention not supported], TRITON_ATTN: [non-causal attention not supported], FLEX_ATTENTION: [kv_cache_dtype not supported], TURBOQUANT: [kv_cache_dtype not supported, non-causal attention not supported] }
```

**Error when TurboQuant is used with hybrid model:**
```
NotImplementedError: TurboQuant KV cache is not supported for hybrid (attention + Mamba) models. Boundary layer protection requires uniform attention layers.
```

**OOM fix path (only fp16 available):** If `auto` OOMs at desired context length, you MUST reduce `--max-model-len` — there is no quantized KV cache fallback:
1. Reduce `--max-model-len` until it fits (vLLM estimates max length in the error)
2. Use `--dtype bfloat16` instead of `half` — the AWQ Marlin kernel dequantizes to fp32 with `half`, crashing the DFlash FC layer on AWQ models
3. Optionally increase `--gpu-memory-utilization` to 0.98
4. Optionally reduce `--num-speculative-tokens` from 16 to 8 (draft model also uses KV cache)
4. On single RTX 5090 (32GB) with Qwen3.6-27B-AWQ-INT4, working max-model-len is ~20000 at fp16

**Prerequisites:**
- vLLM nightly build (`vllm/vllm-openai:cu130-nightly` or newer `0.19.2rc1`+) — speculative decoding and FlashInfer backend are nightly-only features
- `--attention-backend flashinfer` requires vLLM build with FlashInfer integration
- Target model (e.g., `Qwen3.6-27B-AWQ-INT4`) + draft DFlash model on HuggingFace
- **HF authentication** — `z-lab/Qwen3.6-27B-DFlash` is a **gated repo**. Login required: `huggingface-cli login --token <token>` or mount HF token into container

**⚠️ CRITICAL: This vLLM version uses `--speculative-config` JSON, NOT individual flags.**

In vLLM `0.19.2rc1`+, speculative decoding is configured via a single `--speculative-config` argument that takes a JSON string. Individual flags like `--speculative-model`, `--num-speculative-tokens`, `--speculative-draft-tensor-parallel-size` are **NOT recognized** — they cause `unrecognized arguments` error.

**Docker launch command (single GPU, docker-compose format):**
```yaml
command:
- /model
- --served-model-name
- Qwen3.6-27B
- --tensor-parallel-size
- '1'
- --gpu-memory-utilization
- '0.95'
- --max-model-len
- '131072'
- --max-num-batched-tokens
- '4096'
- --kv-cache-dtype
- fp8
- --default-chat-template-kwargs
- '{"enable_thinking": false}'
- --attention-backend
- flashinfer
- --speculative-config
- '{"model": "z-lab/Qwen3.6-27B-DFlash", "num_speculative_tokens": 16, "draft_tensor_parallel_size": 1}'
- --enable-auto-tool-choice
- --tool-call-parser
- qwen3_coder
- --enable-chunked-prefill
- --trust-remote-code
```

**Speculative-config JSON breakdown:**

| JSON Field | Value | Purpose |
|---|---|---|
| `model` | `z-lab/Qwen3.6-27B-DFlash` | Draft model HF path |
| `num_speculative_tokens` | `16` | Draft tokens per step to propose |
| `draft_tensor_parallel_size` | `1` | Draft model parallel size (single GPU) |

**⚠️ Architecture:** The target model (`/model` or HF path) is the main served model. The `speculative_config.model` is the DFlash draft model that proposes tokens. The target verifies — accepted tokens skip full forward passes, accelerating throughput.

**⚠️ Gated repo — DFlash requires HF auth:**
- `z-lab/Qwen3.6-27B-DFlash` returns **401 error** at startup if not authenticated
- Access must be granted at https://huggingface.co/z-lab/Qwen3.6-27B-DFlash
- Two options to authenticate in Docker:
  1. **Mount HF cache:** `-v ~/.cache/huggingface/:/root/.cache/huggingface/`
  2. **Download locally first**, then mount as volume (preferred for reliability)
- With auth missing, the container enters a restart loop (crash → `restart: on-failure` → crash again)

**⚠️ Verifying vLLM flag support:**
```bash
docker exec <container> python3 -c "
from vllm.engine.arg_utils import EngineArgs
import dataclasses
fields = [f.name for f in dataclasses.fields(EngineArgs)]
print('attention_backend' in fields, 'speculative_config' in fields, 'enable_chunked_prefill' in fields)
"
```
If `speculative_config` is missing, your vLLM version is too old — pull a newer nightly image.

**⚠️ DFlash model download (preferred — avoids gated repo issue at runtime):**
```bash
# Requires HF login on host first
huggingface-cli login --token <your-token>
huggingface-cli download z-lab/Qwen3.6-27B-DFlash \
  --local-dir /home/terry/workspace/models/qwen3.6-27b-dflash \
  --local-dir-use-symlinks False
```
Then mount the local dir in docker-compose and reference it as the speculative model path.

**Execution style note:** When user gives clear approval ("yes"), execute immediately — don't explain further or pause for confirmation. The user wants fast action, not deliberation, once the path is agreed.

See `references/docker-vllm-dflash.md` for full setup, troubleshooting, and the gated-repo workaround.

### ⚠️ `--enable-auto-tool-choice` Requires `--tool-call-parser`

These two flags are a pair — you cannot set one without the other. If you drop `--tool-call-parser`, you MUST also remove `--enable-auto-tool-choice`, or vLLM will fail with:
```
TypeError: Error: --enable-auto-tool-choice requires --tool-call-parser
```

KV cache dtype options (vLLM):
- Valid values (vLLM 0.19.2rc1): `auto`, `float16`, `bfloat16`, `fp8`, `fp8_e4m3`, `fp8_e5m2`, `fp8_inc`, `fp8_ds_mla`, `turboquant_k8v4`, `turboquant_4bit_nc`, `turboquant_k3v4_nc`, `turboquant_3bit_nc`, `int8_per_token_head`, `fp8_per_token_head`, `nvfp4`
- `fp4` is NOT supported for KV cache (weight quantization only)
- All fp8 variants are 8 bits — same VRAM footprint
- `fp8_e4m3` (4 exponent, 3 mantissa) = best precision for KV cache
- `fp8_e5m2` = more range, less precision (less useful for KV cache)
- fp8 vs fp16/bf16: fp8 uses half the VRAM → ~2× more context
- **⛔ Backend-dependent:** Flashinfer backend (used by DFlash) ONLY supports `auto`, `float16`, `bfloat16`, `fp8`, `fp8_e4m3`. TurboQuant variants and nvfp4 are silently rejected by flashinfer.
- **⛔ FlashAttn backend does NOT support fp8 at all** — only `auto`, `float16`, `bfloat16`.
- **OOM fix:** If `auto` OOMs at desired context length, switch to `fp8` first — simplest fix that preserves full context and doesn't require backend changes.

**KV cache dtype options (llama.cpp, `--cache-type-k/v`):**
- `q4_0` (4 bits) = 4× context vs fp16, 2× vs q8_0 — slight quality loss on very long contexts
- `q8_0` (8 bits) = 2× context vs fp16 — good balance
- `f16` (16 bits) = baseline precision, half the context of q4_0

---

## 3. Model Identification

When the API serves at a generic path and doesn't reveal the model name:

```bash
# Method 1: Check process args
ps aux | grep 'vllm serve'

# Method 2: HF cache (user)
ls -lt ~/.cache/huggingface/hub/ | head -5

# Method 3: HF cache (root, common for Docker)
ls -lt /root/.cache/huggingface/hub/ | head -5

# Method 4: llama.cpp /v1/models endpoint
curl http://localhost:8080/v1/models | python3 -c "import sys,json; [print(m['id']) for m in json.load(sys.stdin)['data']]"
```

**⚠️ Model name must match GGUF filename exactly.** llama.cpp serves using the full `.gguf` filename. Using a shortened alias causes silent failures — `/v1/chat/completions` hangs indefinitely.

---

## 4. Benchmarking

### Diagnostic Probe

Quick ping to verify endpoint is alive:

```bash
curl -s -X POST $BASE_URL/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_KEY" \
  -d '{"model":"$MODEL","messages":[{"role":"user","content":"Respond with exactly: OK"}],"max_tokens":2048,"temperature":0.1}'
```

### Benchmark with llama-bench

Official llama.cpp benchmark tool (no server needed, reproducible results):

```bash
~/llama.cpp/build/bin/llama-bench \
  -m ~/llms/gguf/Qwen3.6-27B-Q5_K_M.gguf \
  -n 256 -p 512 -ngl 99 -t 8 -b 8192 -ub 2048 -fa 1 -r 3
```

**Flag mapping (llama-server → llama-bench):**

| `llama-server` | `llama-bench` | Notes |
|---|---|---|
| `--n-gpu-layers N` | `-ngl N` | Same |
| `--threads N` | `-t N` | Same |
| `--batch-size N` | `-b N` | Same |
| `--ubatch-size N` | `-ub N` | Same |
| `--flash-attn 1` | `-fa 1` | Same |
| `--no-mmap` | `-mmp 0` | **Short form only** (`--mmap=0` fails) |
| `--ctx-size N` | *(not available)* | Uses default 2048 |
| `--reasoning` | *(not available)* | No reasoning mode |

```bash
# With --no-mmap
~/llama.cpp/build/bin/llama-bench -m model.gguf -mmp 0 -r 3
# Output as JSON
~/llama.cpp/build/bin/llama-bench -m model.gguf -o json
```

**Benchmark pitfalls:**
- **Stop systemd service first:** `sudo systemctl stop llamacpp-server` — `Restart=on-failure` will auto-restart and re-occupy GPU
- **VRAM fragmentation:** Kill competing GPU processes; `cudaMalloc` can fail even when `nvidia-smi` shows enough free memory
- **Model too large:** Q5_K_M (18GB) on 32GB GPU may fail if 2GB+ is occupied by other processes

### Benchmark with llama-benchy (API-based, recommended)

**llama-benchy** ([eugr/llama-benchy](https://github.com/eugr/llama-benchy)) is a Python tool that benchmarks **any OpenAI-compatible endpoint** (vLLM, Ollama, etc.) across multiple prompt sizes and generation lengths.

**Install & Run:**
```bash
pip install llama-benchy

llama-benchy \
  --base-url http://localhost:8080/v1 \
  --model Qwen3.6-27B \
  --pp 512 2048 8192 \
  --tg 128 256 512 \
  --concurrency 1 \
  --runs 3 \
  --format md \
  --save-result ~/workspace/vllm-bench-results.md \
  --no-warmup \
  --skip-coherence
```

**Key flags:**
- `--pp` — Prompt processing token sizes to test
- `--tg` — Token generation counts to test
- `--concurrency` — Concurrent request levels (default: 1)
- `--runs` — Repetitions per test (default: 3)
- `--format` — Output format: `md`, `json`, `csv`
- `--save-result` — Save full results to file
- `--no-warmup` — Skip warmup phase
- `--skip-coherence` — Skip coherence validation

**⚠️ Common pitfalls:**
- Tokenizer fallback: If model name isn't on HuggingFace, it falls back to `gpt2` tokenizer. Explicitly set `--tokenizer` if needed
- Save path must exist — use `~/workspace/` or ensure directory exists
- `--no-warmup` is recommended for Docker containers to avoid stale cache hits

### Legacy Benchmark Script (API-based)

```bash
python3 ~/.hermes/skills/mlops/local-llm-ops/scripts/bench_llm.py \
  --url http://100.92.91.108:8080/v1 \
  --model qwen3.6-27b \
  --key notrequired
```

### Quick Throughput Probe (non-streaming)

```python
python3 -c "
import time, json, urllib.request
url = 'http://BASE_URL/v1/chat/completions'
payload = {'model': 'MODEL', 'messages': [{'role': 'user', 'content': 'Count from 1 to 50, one per line.'}], 'max_tokens': 300, 'stream': False, 'temperature': 0}
start = time.time()
with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}), timeout=300) as resp:
    elapsed = time.time() - start
    data = json.loads(resp.read())
    out_tok = data.get('usage', {}).get('completion_tokens', 0)
    print(f'Tokens: {out_tok}, Time: {elapsed:.2f}s, Speed: {out_tok/elapsed:.1f} tok/s')
"
```

### Streaming Benchmark with Reasoning Token Tracking

vLLM reports `completion_tokens_details.reasoning_tokens` — this is the authoritative count. Actual output tokens = `completion_tokens - reasoning_tokens`.

```python
import json, time, urllib.request

def bench(url, model, prompt, max_tokens=4096, api_key=None):
    headers = {"Content-Type": "application/json"}
    if api_key: headers["Authorization"] = f"Bearer {api_key}"
    payload = {"model": model, "messages": [{"role": "user", "content": prompt}],
               "max_tokens": max_tokens, "temperature": 0.1, "stream": False}
    t0 = time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(f"{url}/chat/completions",
        data=json.dumps(payload).encode(), headers=headers), timeout=600) as resp:
        total = time.perf_counter() - t0
        data = json.loads(resp.read())
    usage = data.get("usage", {})
    details = usage.get("completion_tokens_details") or {}
    prompt_tok = usage.get("prompt_tokens", 0)
    out_tok = usage.get("completion_tokens", 0)
    reasoning_tok = details.get("reasoning_tokens", 0)
    content_tok = out_tok - reasoning_tok
    return {"prompt_tok": prompt_tok, "out_tok": out_tok, "reasoning_tok": reasoning_tok,
            "content_tok": content_tok, "total": total, "gen_speed": content_tok / max(total, 0.01)}
```

**⚠️ Field name varies by model/server:** DeepSeek uses `reasoning_content` in streaming deltas, Qwen3.x via vLLM uses `reasoning`. Check both: `delta.get("reasoning_content") or delta.get("reasoning", "")`.

### Benchmark Results Format

```
Test          | Prompt | Reasoning | Output | TTFT   | Total  | Speed      | Finish
──────────────┼────────┼───────────┼────────┼────────┼────────┼────────────┼───────
Logic trap    | 52     | 200       | 805    | 0.06s  | 15.50s | 51.9 tok/s | stop
Code gen      | 81     | 3500      | 4095   | 0.08s  | 78.54s | 52.1 tok/s | stop
```

---

## 5. Reasoning Token Overhead

Models with internal reasoning (Qwen 3.x, DeepSeek) generate massive amounts of reasoning tokens before producing visible output:

- **Qwen3.6 specifically generates 200-1700× more reasoning tokens than output tokens**
- Trivial "2+2" prompt: ~117 reasoning tokens
- Coding prompt: 4,000+ reasoning tokens
- **TTFT is dominated by reasoning, not prompt processing**
- Always set `max_tokens` ≥ 8192 for meaningful outputs
- Generation speed (tok/s after first token) is often misleadingly high — the real bottleneck is reasoning latency

### Disabling Reasoning (Thinking)

**Server-level flag only — per-request API params do NOT override it.**

**llama.cpp:**
```bash
llama-server --model your-model.gguf --reasoning off ...
```

**vLLM:**
```bash
vllm serve ... --default-chat-template-kwargs '{"enable_thinking": false}'
```

**⚠️ These per-request params are IGNORED:**
- `"thinking_enabled": false`
- `"reasoning": {"enabled": false}`
- `"thinking_budget_tokens": 0`
- `"thinking": {"type": "disabled"}`

The server determines `enable_thinking` at slot initialization. You MUST restart with `--reasoning off`.

### Verifying Thinking Is Suppressed

Run these checks after deployment to confirm thinking is truly off:

1. **Reasoning field:** Should be `None` — `msg = resp.choices[0].message; msg.reasoning == None`
2. **No `` tags in content:** `re.findall(r'<think', content) → []`
3. **Even with adversarial system prompt:** A system message saying "Use `` tags for reasoning" is silently ignored when `enable_thinking: false` is set at server level.

**Quick test script:**
```bash
curl -s http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen3.6-27B-AWQ-INT4","messages":[{"role":"system","content":"Use <think> tags"},{"role":"user","content":"Explain TCP vs UDP"}],"temperature":0}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); m=d['choices'][0]['message']; assert m['reasoning'] is None; assert '<think' not in (m['content'] or ''); print('OK: thinking suppressed')"
```

---

## 6. Token Usage Monitoring

vLLM exposes token usage at three levels — pick the one matching your need:

### Per-Request: API `usage` Field

Every `/v1/chat/completions` response includes:
```json
"usage": {"prompt_tokens": 42, "completion_tokens": 128, "total_tokens": 170}
```
Streaming: `usage` arrives on the **final chunk**. See `references/vllm-token-usage-monitoring.md` for detail.

### Real-Time: `/metrics` Endpoint

```bash
curl -s http://localhost:<port>/metrics | grep -E 'vllm:.*tokens'
```

Key counters (cumulative since container start):
- `vllm:prompt_tokens_total` — prefill tokens processed
- `vllm:generation_tokens_total` — generation tokens produced
- `vllm:spec_decode_num_accepted_tokens_total` — speculative tokens accepted
- `vllm:spec_decode_num_draft_tokens_total` — speculative draft tokens

See `references/vllm-token-usage-monitoring.md` for full metric catalog.

### Persistent: Prometheus + Grafana

Deploy from `templates/vllm-prometheus-grafana/`. See `references/vllm-token-usage-monitoring.md` for setup steps and pitfalls.

**Deployment location:** `~/.hermes/prometheus/` (active on this system as of June 2026).

---

## 7. Diagnostics and Troubleshooting

### Chain Debugging — OpenCode → Proxy → vLLM

When OpenCode produces "Non-retryable error (HTTP 400)" or the proxy returns HTTP 500, use the chain debugging checklist:

```bash
# Quick triage — each should return 200
docker ps --filter name=vllm --format "{{.Status}}"             # vLLM container alive?
curl -s -o /dev/null -w "%{http_code}" http://localhost:8082/v1/models  # Proxy alive?
curl -s -o /dev/null -w "%{http_code}" http://localhost:8080/health     # vLLM health?
```

If `docker ps` is empty, check which container should be running:
```bash
docker ps --filter name=vllm-dflash --format "{{.Status}}"
docker ps --filter name=vllm-lang --format "{{.Status}}"
```

**Most common root cause: vLLM Docker container is not running.** The proxy (`:8082`) returns model listings from a hardcoded list even when vLLM is down, but returns 500 on actual completion requests. See `references/chain-debugging-checklist.md` for full diagnostic protocol.

### VRAM Budgeting

```bash
nvidia-smi --query-gpu=name,memory.total,memory.used --format=csv,noheader
```

At 95%+ VRAM utilization, memory bandwidth bottlenecks compute. Estimate:

| Component | Estimate |
|---|---|
| Model weights | GGUF file size (Q5_K_M 27B ≈ 19GB) |
| KV cache (q8_0) | ctx_size × layers × 2 × embd × 1 byte ≈ 5-6GB for 128K ctx |
| KV cache (f16) | Half of q8_0 ≈ 2.5-3GB |
| Working memory | ~3-5GB |

**Fix:** If free VRAM < 2GB, reduce `--ctx-size` or switch KV cache to `f16`. Often doubles prompt-processing speed.

**⚠️ VRAM fragmentation:** Competing GPU processes can fragment free space. `cudaMalloc` for large tensors may fail even when `nvidia-smi` shows enough free memory. Kill competing processes or switch to smaller quant.

### Context Size Capped Below Configured Value

llama.cpp auto-reduces usable context when VRAM is too tight:

1. Switch KV cache: `--cache-type-k q4_0 --cache-type-v q4_0`
2. Reduce `--ctx-size`
3. Drop `--ubatch-size` or `--batch-size`

### mlock Failing Silently

If you see `W warning: failed to mlock <size>-byte buffer`:

**Cause:** `--mlock` set but systemd lacks `LimitMEMLOCK=infinity`.

**Fix:** Add the limit to systemd unit OR remove `--mlock` and use `--no-mmap` alone.

### kswapd0 High CPU (5-15%)

1. Check process flags: `cat /proc/$(pgrep llama-server)/cmdline | tr '\0' ' '`
2. If `--mlock` + `--no-mmap` AND free RAM < 10GB: remove both flags
3. If `--mlock` + `--no-mmap` BUT free RAM > 20GB: kswapd0 is NOT the issue — this combo is beneficial on RAM-rich systems
4. If no memory flags: check for other RAM consumers: `free -h && ps aux --sort=-%mem | head -10`

### Restarting / Killing GPU Process

SIGTERM may leave GPU allocations alive. Use SIGKILL:

```bash
kill -9 $(pgrep llama-server) 2>/dev/null; sleep 5
nvidia-smi --query-gpu=memory.free --format=csv,noheader
```

---

## 8. Performance Tuning

### Low Throughput Despite Powerful GPU

- **`--threads` too low:** Increase to 16-24 if hyperthreading available
- **KV cache type:** Switch `q8_0` to `f16` to reduce VRAM pressure
- **`--ctx-size` too large:** Reduce from 131072 to 65536 or 32768
- **VRAM near full:** At 95%+ utilization, memory bandwidth is the bottleneck

### Before Benchmarking

1. Check VRAM utilization — 95%+ invalidates speed results
2. Stop systemd service if present — `sudo systemctl stop llamacpp-server`
3. Kill competing GPU processes — `nvidia-smi --query-compute-apps=pid,process_name,used_memory`

---

## 9. Reference Benchmarks

**RTX 5090, llama-bench, 99 layers, 8 threads, flash attn, Qwen3.6-27B:**

| Quant | KV Cache | pp512 | tg256 |
|---|---|---|---|
| Q4_K_M | f16 | 3,991 ± 114 tok/s | 73.7 ± 0.01 tok/s |
| Q5_K_M | q4_0 | 3,806 ± 105 tok/s | 64.76 ± 0.01 tok/s |

---

## 10. Using Local LLM with Coding Tools (OpenCode, Codex)

**Core problem:** OpenCode and Codex validate model names against built-in lists. Setting `OPENAI_BASE_URL=http://localhost:8080` alone is NOT enough — the tool rejects `qwen3-235b-a22b` because it doesn't know that name.

### OpenCode Discovery

- OpenCode is a **compiled Go binary** (despite being installed via npm). Not editable source.
- `opencode models openai` shows the hardcoded list (gpt-4o, gpt-5, etc.)
- Config schema supports `provider/` customization but model validation still enforces the built-in list
- `OPENAI_BASE_URL` is respected for routing, but model name is checked server-side

### Workaround: Model Name Proxy

Any OpenAI-compatible proxy that sits between the coding tool and your local LLM, rewriting the model name in the JSON body:

**Approach 1 — Python aiohttp proxy (minimal, recommended):**

```python
# proxy.py — sits on port 8080, forwards to vLLM on 8081
import asyncio, aiohttp, json

MODEL_MAP = {"gpt-4o": "qwen3-235b-a22b"}

async def handle_proxy(reader, writer):
    # Read HTTP request, rewrite model name, forward to local LLM
    # Stream response back
    pass

# OpenCode → localhost:8080 → proxy → localhost:8081 (vLLM)
```

**Approach 2 — LiteLLM Docker proxy (Docker Compose):**

LiteLLM proxy in Docker is the preferred approach for multi-model routing, model name translation, and centralized API gateway.

```yaml
# ~/workspace/litellm/docker-compose.yml
services:
  litellm:
    image: ghcr.io/berriai/litellm:latest-stable
    container_name: litellm
    restart: unless-stopped
    extra_hosts:
      - "host.docker.internal:<HOST_IP>"
    ports:
      - "4002:4000"
    volumes:
      - ./config.yaml:/app/config.yaml
    command: ["--config", "/app/config.yaml"]
```

```yaml
# ~/workspace/litellm/config.yaml
model_list:
  - model_name: "Qwen3.6-27B"
    litellm_params:
      model: "openai/Qwen3.6-27B"
      api_base: "http://host.docker.internal:8080/v1"
      api_key: "dummy-key"
      openai_responses_api: true
```

**⚠️ `openai_responses_api: true` is REQUIRED for OpenCode.**

OpenCode v1.15+ sends requests to `/v1/responses` (Responses API). Without this flag, LiteLLM returns **400 Bad Request** with 213+ validation errors because the Responses API schema (with `input`, `tools`, `parallel_tool_calls`) doesn't match Chat Completions expectations. Set `openai_responses_api: true` on EVERY model entry.

**⚠️ `ProviderModelNotFoundError` in OpenCode:** OpenCode's SDK validates `openai/gpt-4o` against the `/v1/models` endpoint. If the model IS listed (confirmed via `curl /v1/models`), the error is usually transient — ensure `openai_responses_api: true` is set and the container has fully restarted (`docker compose restart`).

**⚠️ Critical: `extra_hosts` is REQUIRED on Linux.** Docker containers on Linux do NOT auto-resolve `host.docker.internal`. Without it, the health check fails with `socket.gaierror: [Errno -2] Name or service not known`. Get your host IP with `hostname -I | awk '{print $1}'` and add it to `extra_hosts`.

**⚠️ Port 4000 may be occupied.** Use an alternative port like 4002. Map it as `"4002:4000"` (container internal port stays 4000).

**⚠️ Middleware silent failures:** Docker-hosted middleware can swallow exceptions. Always use `try/except` with `print(..., file=sys.stderr)` in `handle_responses`. See `references/litellm-responses-middleware.md` for **Error Handling** and **Debugging "No Response"** patterns.

**Management commands:**
```bash
cd ~/workspace/litellm && docker compose up -d          # Start
cd ~/workspace/litellm && docker compose down           # Stop
cd ~/workspace/litellm && docker compose restart        # Restart
docker ps --filter name=litellm                          # Status
```

Then set `OPENAI_BASE_URL=http://localhost:4002/v1` and use model name `gpt-4o`.

### Docker LiteLLM (recommended)

Docker-based LiteLLM is the preferred approach:
- **docker-compose.yml**: Maps host port 4002 to container port 4000, mounts `config.yaml`, sets `extra_hosts` for `host.docker.internal`
- **config.yaml**: Defines `model_list` with aliases (`gpt-4o`, `gpt-5`, etc.) routing to vLLM
- Handles both `/v1/chat/completions` AND `/v1/responses` endpoints
- Container lifecycle managed by Docker (`restart: unless-stopped`)

**Approach 3 — mitmproxy with rewrite script:**

```python
# rewrite.py
def request(flow):
    if flow.request.path == "/v1/chat/completions":
        data = json.loads(flow.request.text)
        data["model"] = "qwen3-235b-a22b"
        flow.request.text = json.dumps(data)
```

### ⚠️ OpenCode v1.15+ Uses `/responses` API — Not `/v1/chat/completions`

**Discovered 2026-06-02**: OpenCode v1.15.13 sends coding requests to **`POST /responses`** (OpenAI's new Responses API), NOT `POST /v1/chat/completions`. vLLM only supports `/v1/chat/completions` — returns **404** for `/responses`.

**Solution: Docker-hosted Responses API Middleware**

The middleware sits between OpenCode and LiteLLM, translating `/v1/responses` ↔ `/v1/chat/completions`. Runs as a Docker container alongside LiteLLM.

**Architecture:**
```
OpenCode → responses-middleware (:8082) → LiteLLM Docker (:4002) → vLLM (:8080)
```

**Dockerfile.middleware** (avoids pip install DNS issues inside containers):
```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir aiohttp
COPY responses_middleware.py /app/responses_middleware.py
CMD ["python", "/app/responses_middleware.py", "--port", "8082", "--upstream", "http://litellm:4000"]
```

**docker-compose.yml** — add the middleware service:
```yaml
  responses-middleware:
    build:
      dockerfile: Dockerfile.middleware
    container_name: responses-middleware
    restart: unless-stopped
    extra_hosts:
      - "host.docker.internal:<HOST_IP>"
    ports:
      - "8082:8082"
    depends_on:
      - litellm
```

**⚠️ Critical translation rules:**

1. **`function_call_output` → `role: tool` + `tool_call_id`** (NOT `role: user` + `name`)
   - Chat Completions expects `role: tool` with a `tool_call_id` that matches the assistant's `tool_calls[].id`
   - The `tool_call_id` must be `call_<original_id>` to link back to the function call

2. **`function_call` → `tool_calls`** — the `id` field must be prefixed with `call_`:
   ```python
   tool_calls.append({
       "id": f"call_{part.get('id', 'fc')}",
       "type": "function",
       "function": {"name": part["name"], "arguments": part.get("arguments", "{}")}
   })
   ```

3. **`tool_result` → `role: tool`** with matching `tool_call_id`

**⚠️ Port cleanup before restart:** Old Python processes or zombie containers can hold port 8082. Always check first:
```bash
ss -tlnp | grep 8082
kill <pid>  # Kill the holding process
docker rm -f <zombie-container>  # Remove stale containers
```

**Working middleware**: `/home/terry/workspace/litellm/responses_middleware.py` — handles full bidirectional translation for single-turn and multi-turn tool workflows.

**Legacy systemd proxy (`~/.venvs/opencode-proxy/proxy.py`) is superseded.** Kill the legacy proxy process after Docker middleware is verified working.

### Decision Framework

1. **Pick** — aiohttp proxy with `/responses` translation. Zero Docker overhead, trivial to maintain.
2. **Alternatives** — LiteLLM Docker (battle-tested but adds container), mitmproxy (slower), nginx+Lua (overkill).
3. **Trade-offs** — Proxy adds ~5-10ms latency vs direct, negligible vs local LLM inference time.
4. **Next step** — Deploy Docker LiteLLM container, test with `curl` against both endpoints, then configure OpenCode with `OPENAI_BASE_URL=http://localhost:4002/v1`.

### Codex (OpenAI Codex CLI)

Same model validation issue as OpenCode. Codex uses the Responses API when `wire_api = "responses"` is set in config.toml.

**Recommended: Connect directly to LiteLLM (no middleware).** LiteLLM v2+ natively translates Responses API to Chat Completions for upstream vLLM.

Config:
```toml
model = "gpt-4o"
model_provider = "litellm"

[model_providers.litellm]
name = "litellm"
base_url = "http://localhost:4002/v1"
wire_api = "responses"
```

**Environment override:** `OPENAI_BASE_URL=http://localhost:4002/v1 codex exec "..."`

**Legacy (with custom middleware):** `base_url = "http://localhost:8082/v1"` routes through the custom responses-middleware Docker container. Only needed if LiteLLM's native translation doesn't support a specific feature.

See `codex/references/litellm-direct-integration.md` for full setup.

**⚠️ "Unexpected message role" error:** vLLM rejects the translated chat request because the middleware's role mapping is incomplete for Codex's specific payload structure. The error originates from vLLM, passed through LiteLLM. **Root cause:** Codex sends `{"role": "developer", ...}` messages. vLLM only accepts `system`, `user`, `assistant`, `tool`. Middleware MUST translate `developer` → `system`. LiteLLM's native bridge (Issue #28694) is still open — does NOT handle `developer` role. See `references/litellm-responses-middleware.md` for:
- Section 0: Input format handling (string vs array)
- Section 0b: Empty tool placeholder filtering (Codex 400 fix)
- Section 0c: Streaming `UnboundLocalError` fix (`payload` init)
- Section 0d: vLLM streaming usage limitation
- Sections 1-3: Translation rules (`function_call_output`, `function_call`, response format)
- Error Handling: `try/except` pattern for silent failures
- Debugging: "No Response" diagnostic chain

**⚠️ Middleware may silently drop Codex requests:** Even with `OPENAI_BASE_URL` pointing to `:8082`, Codex gets `Unexpected message role` from the upstream chain. `ss -tlnp | grep 8082` shows TIME-WAIT connections confirming requests reach the middleware, but file-based logging (`/tmp/middleware.log`) may be empty if the handler crashes before the `log()` call.

**Test:**
```bash
cd ~/workspace && OPENAI_BASE_URL=http://localhost:8082/v1 codex exec --skip-git-repo-check "What is 2+2?"
```

## Pipeline Integration

When running agent pipelines against a local LLM server:

- **LLM call timeout**: Set ≥ 300s for any call that may generate >2000 tokens (Qwen3.6-27B)
- **Code generation**: Never generate a full codebase in one call — chunk file-by-file
- **Sequential execution**: Local LLMs cannot handle concurrent requests — run stages sequentially
- **Check reasoning tokens**: Qwen3.6 generates 200-1700× more reasoning tokens than output — budget accordingly

Load `agent-pipeline-orchestration` skill for detailed pipeline architecture, chunked code generation, and debugging patterns.

## 11. Ollama

### Architecture: Two Configuration Layers

**Server-level (environment variables)** — Configure the Ollama daemon globally. Set via systemd override or shell env vars. Affect ALL models served.

**Model-level (Modelfile)** — Configure inference parameters per-model. Affect only the specific model you build.

### Configuration: Environment Variables (Server-Level)

Source: `ollama/envconfig/config.go` — complete list of supported env vars:

**Network & Server:**
- `OLLAMA_HOST` — Server bind address and port (default: `127.0.0.1:11434`). Accepts `scheme://host:port/path`
- `OLLAMA_ORIGINS` — Comma-separated list of allowed CORS origins
- `OLLAMA_KEEP_ALIVE` — Model unload timeout (default: `5m`). Accepts duration (`5m`, `1h`) or seconds. Negative = infinite (models stay loaded forever)
- `OLLAMA_LOAD_TIMEOUT` — Model load stall timeout (default: `5m`). Zero/negative = infinite
- `OLLAMA_REMOTES` — Allowed remote model hosts (default: `ollama.com`). Comma-separated
- `OLLAMA_AUTH` — Enable client-server authentication (bool)

**Performance & Concurrency:**
- `OLLAMA_NUM_PARALLEL` — Max parallel requests (default: `1`)
- `OLLAMA_MAX_LOADED_MODELS` — Max models loaded per GPU (default: `0` = unlimited)
- `OLLAMA_MAX_QUEUE` — Max queued requests (default: `512`)
- `OLLAMA_MAX_TRANSFER_STREAMS` — Parallel transfer streams for safetensors pulls (default: `4`)
- `OLLAMA_CONTEXT_LENGTH` — Default context length (default: auto based on VRAM — 4k/32k/256k)
- `OLLAMA_SCHED_SPREAD` — Schedule models across all GPUs (bool)
- `OLLAMA_FLASH_ATTENTION` — Enable flash attention optimization (bool)
- `OLLAMA_KV_CACHE_TYPE` — K/V cache quantization (default: f16)
- `OLLAMA_GPU_OVERHEAD` — VRAM to reserve per GPU (bytes)

**GPU & Hardware:**
- `CUDA_VISIBLE_DEVICES` — Which NVIDIA GPUs to use
- `HIP_VISIBLE_DEVICES` — Which AMD GPUs (numeric ID)
- `ROCR_VISIBLE_DEVICES` — Which AMD GPUs (UUID or numeric ID)
- `GGML_VK_VISIBLE_DEVICES` — Which Vulkan devices (numeric ID)
- `GPU_DEVICE_ORDINAL` — AMD GPU selection by numeric ID
- `HSA_OVERRIDE_GFX_VERSION` — Override AMD GPU gfx version
- `OLLAMA_VULKAN` — Enable Vulkan backend (default: true on non-macOS)
- `OLLAMA_IGPU_ENABLE` — Enable integrated GPUs (bool)
- `OLLAMA_LLM_LIBRARY` — Override LLM library (bypass autodetection)
- `GGML_CUDA_FORCE_MMQ` — Force maximum 1 concurrent request to reserve all VRAM for large context. Pinned drivers to high-performance compute path (bool)

**⚠️ `GGML_CUDA_FORCE_MMQ`** is **NOT defined in Ollama's envconfig/config.go** — it's a `ggml`/`llama.cpp` backend flag. Ollama may pass it through to the GGML backend. If the Ollama version doesn't recognize it, the server starts fine (silently ignored). Verify with `OLLAMA_DEBUG=1 ollama serve` to check if the backend picks it up.

**Paths & Storage:**
- `OLLAMA_MODELS` — Models directory path (default: `~/.ollama/models`)
- `OLLAMA_NOPRUNE` — Don't prune unused model blobs on startup (bool)

**Debugging:**
- `OLLAMA_DEBUG` — Debug level: `1` or `true` = DEBUG, `2` = TRACE
- `OLLAMA_DEBUG_LOG_REQUESTS` — Log inference requests to disk for replay (bool)
- `OLLAMA_NOHISTORY` — Disable readline history (bool)
- `OLLAMA_GO_TEMPLATE` — Enable Modelfile TEMPLATE rendering (default: true)

**Cloud & Proxy:**
- `OLLAMA_NO_CLOUD` — Disable cloud features (remote inference, web search). Also configurable via `~/.ollama/server.json` → `disable_ollama_cloud`
- `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` — Standard proxy settings (also lowercase on non-Windows)

### Applying Server-Level Config (systemd)

```bash
sudo systemctl edit ollama.service

# Add to the [Service] section:
[Service]
Environment="CUDA_VISIBLE_DEVICES=0"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_KEEP_ALIVE=-1"
Environment="OLLAMA_HOST=0.0.0.0:11434"
Environment="GGML_CUDA_FORCE_MMQ=1"
```

**⚠️ Override file location:** `/etc/systemd/system/ollama.service.d/override.conf`. Write via `sudo tee` or `sudo systemctl edit`.

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
```

**⚠️ Sudo auth:** On some environments, `sudo tee` or `pkexec` may require password. If `sudo` fails, run the commands manually in a terminal with auth.

**Shell alternative** (for manual starts):
```bash
CUDA_VISIBLE_DEVICES=0 OLLAMA_FLASH_ATTENTION=1 OLLAMA_NUM_PARALLEL=1 ollama serve
```

### Modelfile — Model-Level Configuration

A Modelfile is a plain text file that defines model behavior. Can live **anywhere** — it's just a reference file for `ollama create`.

**Location:** Put it wherever convenient: `~/workspace/`, `~/.ollama/modelfiles/`, or project directory. The `-f` flag points to it.

**Modelfile Syntax:**
```
FROM qwen3:8b
PARAMETER num_ctx 4096
PARAMETER num_gpu 99
PARAMETER temperature 0.7
PARAMETER stop "USER:"
PARAMETER stop "ASSISTANT:"
SYSTEM "You are a concise technical assistant."
TEMPLATE "{{ .System }}\n{{ .Prompt }}\n{{ .Response }}"
```

**Key Modelfile Parameters:**
- `num_ctx` — Context window size (tokens). Don't over-allocate — match actual usage
- `num_gpu` — GPU layers to offload (`99` = all layers). Critical for GPU acceleration
- `temperature` — Sampling temperature (default: 0.8)
- `num_predict` — Max tokens to generate (`-1` = unlimited)
- `repeat_penalty` — Repetition penalty (default: 1.1)
- `stop` — Stop sequences (can specify multiple)
- `use_mlock` — Lock model in RAM (deprecated, but still functional)

**⚠️ Pitfall: `threads` is NOT a valid Modelfile parameter.** Use `OLLAMA_NUM_PARALLEL` env var (server-level) for concurrency control. `PARAMETER threads 8` causes `ollama create` to fail with `Error: unknown parameter 'threads'`.

**⚠️ `use_mlock` is deprecated** — build still succeeds with a warning.

**Building and Running:**
```bash
# Create the Modelfile anywhere
cat > ~/.ollama/modelfiles/qwen3-custom.Modelfile << 'EOF'
FROM qwen3:8b
PARAMETER num_ctx 4096
PARAMETER num_gpu 99
PARAMETER temperature 0.7
SYSTEM "Concise. Technical. Direct."
EOF

# Build the custom model
ollama create my-qwen3 -f ~/.ollama/modelfiles/qwen3-custom.Modelfile

# Run it
ollama run my-qwen3 "Explain KV cache"
```

**⚠️ Modelfile vs Env Vars — What Goes Where:**

| Setting | Layer | Scope |
|---|---|---|
| `CUDA_VISIBLE_DEVICES` | Env var (systemd) | Server — selects GPU |
| `OLLAMA_FLASH_ATTENTION` | Env var (systemd) | Server — global optimization |
| `OLLAMA_NUM_PARALLEL` | Env var (systemd) | Server — concurrency limit |
| `OLLAMA_KEEP_ALIVE` | Env var (systemd) | Server — model unload timeout |
| `OLLAMA_HOST` | Env var (systemd) | Server — bind address |
| `num_ctx` | Modelfile | Model — context window |
| `num_gpu` | Modelfile | Model — GPU offload |
| `temperature` | Modelfile | Model — sampling |
| `stop` | Modelfile | Model — stop sequences |

**Rule:** Env vars configure the **Ollama daemon** (affects all models). Modelfile parameters configure **individual model inference** behavior. They are complementary, not interchangeable.

### Status Check

```bash
systemctl status ollama --no-pager -l
ollama list
```

### Service States

- **systemd service disabled/inactive** is normal — the override at `/etc/systemd/system/ollama.service.d/override.conf` sets `OLLAMA_HOST=0.0.0.0:11434` for remote access.
- When systemd service is dead, start the process directly with the env var:
  ```bash
  OLLAMA_HOST=0.0.0.0:11434 ollama serve
  ```

### Remote Access (OLLAMA_HOST)

| State | Binding | Accessible |
|---|---|---|
| systemd override set (`0.0.0.0:11434`) | All interfaces | Remote clients: `http://<ip>:11434` |
| Direct `ollama serve` (no env var) | `127.0.0.1:11434` | Localhost only |
| Direct `ollama serve` + `OLLAMA_HOST=0.0.0.0:11434` | `*:11434` | Remote clients: `http://<ip>:11434` |

**Verify binding:**
```bash
ss -tlnp | grep 11434
```
Look for `*:11434` (all interfaces) vs `127.0.0.1:11434` (localhost only).

### Enable Auto-Start

```bash
systemctl enable --now ollama
```

This uses the systemd override config with `OLLAMA_HOST=0.0.0.0:11434` automatically.

### Pull Models

```bash
ollama pull qwen3.6:27b
ollama list
```

### 🚨 Model Name = Client Contract

The `name` in `ollama list` **IS** the model ID every client sends in the `"model"` field of API requests. Renaming breaks every client:

| Action | Effect |
|---|---|
| `ollama cp old new` | Both tags point to same blob — no disk change |
| `ollama rm old` | Just deletes the tag; blob stays if referenced |
| Rename + forget clients | **Hermes** returns 404 — `model.default` must match |
| | **LiteLLM** model entries need updating |
| | **OpenCode/Codex** model name in config is stale |

**Safe rename procedure:**
```bash
ollama cp qwen3.6:27b Qwen3.6-27B      # create new tag
# Update ALL client configs FIRST (Hermes, LiteLLM, proxy, curl scripts)
ollama rm qwen3.6:27b                    # only then remove old tag
```

Clients send the exact tag string — no aliasing, no fallback. The tag IS the model ID.

### API Endpoint

Ollama exposes an OpenAI-compatible endpoint at `http://localhost:11434/v1/chat/completions`. Remote access at `http://<ip>:11434/v1/chat/completions` when `OLLAMA_HOST=0.0.0.0:11434`.

## 12. llama-swap — Model Switching Proxy (Removed 2026-06-02)

llama-swap was a multi-model proxy for on-demand hot-swapping. **Fully removed** (container + image purged) from this stack on 2026-06-02. For single-model setups, llama-swap adds an unnecessary Docker hop with ~5-10ms latency and no benefit.

**Current architecture (single-model):**
```
OpenCode → LiteLLM Docker proxy (:4002) → vLLM (:8080)
```

### Legacy aiohttp Proxy (`~/.venvs/opencode-proxy/proxy.py`, port 8082)

The legacy proxy is **confirmed zombie** — process still running but `ss -tnp | grep 8082` shows **zero active connections**. Hermes Agent bypasses it entirely (`config.yaml` → `base_url: http://localhost:8080/v1`, `provider: custom`).

**Kill command:**
```bash
kill $(pgrep -f 'opencode-proxy/proxy.py')
```

**Docker LiteLLM** (port 4002) is the active middleware for OpenCode/Codex — handles model name translation + `/responses` ↔ `/chat/completions` bridging. The legacy proxy on :8082 is a zombie.

**vLLM has four Docker containers** — only one runs at a time (same port 8080):

| Container | Compose File | Use Case | Port |
|---|---|---|---|
| `vllm-dflash` | `~/llms/vllm/Qwen3.6-27B-AWQ-INT4/docker-compose.yml` | AWQ-INT4 + DFlash speculative decoding | 8080 |
| `vllm-lang` | `~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml` | NVFP4 lang-fixer (`--language-model-only`) | 8080 |
| `vllm-mtp` | `~/llms/vllms/Qwen3.6-27B-Text-NVFP4-MTP/docker-compose.yml` | NVFP4 + MTP speculative decoding, 256K context | 8080 |
| `vllm-autoround` | `~/llms/vllms/docker-compose.yml` | AutoRound int4 + MTP, multimodal vision+text | 8080 |
| `vllm-gemma4` | `~/llms/vllms/Gemma-4-31B-IT-NVFP4/docker-compose.yml` | Gemma-4-31B IT NVFP4, 128K context, language-only | 8082 |

All serve model name `Qwen3.6-27B` (except Gemma-4-31B which serves as `Gemma-4-31B`). Swap by stopping the active container, removing it, then starting the replacement. See `references/docker-vllm-mtp.md` for the MTP model's specific configuration (256K context, modelopt quantization, MTP n=3, Blackwell SM120 target) and `references/docker-vllm-gemma4.md` for Gemma-4-31B IT NVFP4 setup.

**Swap procedure (generic):**
```bash
# Stop and remove the currently-running container
docker stop <current-container> 2>/dev/null
docker rm <current-container> 2>/dev/null
sleep 2  # let GPU VRAM settle

# Start the replacement
cd <compose-dir> && docker compose up -d

# Verify
sleep 5 && curl -s http://localhost:8080/health
```

### Tool Calling

**Required flag pair:** `--enable-auto-tool-choice` + `--tool-call-parser qwen3_coder` — these MUST be together. Dropping one without the other causes startup failure.

**Verified behavior on Qwen3.6-27B-AWQ-INT4 (vLLM 0.22.1rc1):**
- Multi-turn chains (3+ tool call rounds) work correctly
- `finish_reason: tool_calls` on tool-call turns, `stop` on final answer
- `content` is `None` on tool-call turns (no leaked reasoning preamble)
- `reasoning` field is `None` when `enable_thinking: false`
- Tool calls correctly extract arguments as JSON strings
- Model does NOT emit thinking tags even when system prompt explicitly requests them

**Tool calling test:**
```bash
# Turn 1 — model should return tool_calls
curl -s http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"Qwen3.6-27B-AWQ-INT4","tools":[{"type":"function","function":{"name":"get_weather","description":"Get temperature","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}],"messages":[{"role":"user","content":"Weather in Melbourne?"}],"temperature":0}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); tc=d['choices'][0]['message']['tool_calls']; assert len(tc)==1; assert tc[0]['function']['name']=='get_weather'; print('OK: tool calling works')"
```

**Current stack architecture:**
```
OpenCode → responses-middleware (:8082) → LiteLLM Docker (:4002) → vLLM (:8080)
```

Codex can connect directly to vLLM's Responses API at `:8080/v1` with `wire_api = "responses"` in config.toml — the PR #41828 `developer`→`system` fold is active in the vllm-lang-fixer-snapshot image.

### When to Re-Install llama-swap

Only if you need 2+ models with per-request hot-swapping:
- `docker pull ghcr.io/mostlygeek/llama-swap:cpu`
- Config: `cmd: "sleep infinity"` + `ttl: 0` + `proxy: host.docker.internal:8080` + `checkEndpoint: none`
- Point proxy's `VLLM_HOST` to llama-swap `:9292` instead of vLLM `:8080`
- `--add-host=host.docker.internal:host-gateway` required on Linux

### llama-swap vs Direct vLLM

| Aspect | Direct vLLM ✅ (default) | llama-swap |
|---|---|---|
| Multiple models | Separate containers | Single endpoint, on-demand loading |
| `/responses` API | No (proxy translates) | No (proxy translates) |
| Overhead | None | ~5-10ms + Docker container |
| Model switching | Manual restart | Automatic per-request |

**Default choice:** Direct vLLM unless you need multi-model hot-swapping.

### ⚠️ Reasoning Model Gotcha (max_tokens)

Qwen3 reasoning models generate a `` block before content. With `max_tokens < 1024`, the model hits `finish: length` before completing the reasoning block, resulting in `content: null` or `content: ""`.

**Fix:** Always use `max_tokens >= 4096` for reasoning models (proxy default is 4096). See `references/opencode-proxy.md` for the reasoning token forwarding fix.

## Supporting Files

- `references/model-vram-estimation.md` — Estimating whether a model fits on GPU VRAM (dense vs MoE, config.json parameter calculation, GGUF file sizes)
- `scripts/bench_llm.py` — Reusable benchmark script (accuracy + speed + reasoning tokens)
- `scripts/debug_middleware_chain.sh` — Diagnostic script for OpenCode → Middleware → LiteLLM chain (env, connections, logs, functional test)
- `references/benchmark-snapshot.md` — RTX 5090 benchmark data with/without `--no-mmap`, Qwen3.6-27B reasoning tracking
- `references/model-profiles.md` — Known local model profiles and benchmark results
- `references/docker-vllm-setup.md` — General overview of both vLLM containers
- `references/docker-vllm-dflash.md` — DFlash speculative decoding setup and troubleshooting
- `references/docker-vllm-gemma4.md` — Gemma-4-31B-IT-NVFP4 setup (modelopt quant, 128K context, no MTP)
- `references/docker-vllm-langfixer.md` — NVFP4 lang-fixer setup (`--language-model-only`)
- `references/lm-eval-with-vllm.md` — Running lm-eval benchmarks against vLLM (v0.4.x CLI flags, reasoning model gotchas)
- `references/vllm-token-usage-monitoring.md` — Token usage tracking via API usage field, /metrics endpoint, and Prometheus/Grafana setup
- `references/unsloth-nvfp4-vllm.md` — Unsloth NVFP4 models (bare-metal vLLM, MTP speculative decoding, 5090 OOM issue)
- `references/opencode-proxy.md` — OpenCode proxy: model name translation + `/responses` → `/v1/chat/completions` API translation for local LLM
- `references/chain-debugging-checklist.md` — Systematic diagnostic protocol for OpenCode → Proxy → vLLM HTTP 400/500 errors
- `templates/vllm-prometheus-grafana/docker-compose.yml` — Docker Compose stack for Prometheus + Grafana vLLM monitoring
- `templates/vllm-prometheus-grafana/prometheus.yml` — Prometheus scrape config for vLLM metrics
- `templates/vllm-prometheus-grafana/vllm-dashboard.json` — Grafana dashboard JSON for vLLM token usage

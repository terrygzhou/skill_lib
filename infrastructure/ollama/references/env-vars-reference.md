# Ollama Environment Variables Reference

Source: https://github.com/ollama/ollama/blob/main/envconfig/config.go

## Network & Server

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_HOST` | `127.0.0.1:11434` | Server IP/port. Format: `scheme://host:port/path` |
| `OLLAMA_ORIGINS` | `localhost,127.0.0.1,0.0.0.0,app://*,file://*,...` | Comma-separated CORS origins |
| `OLLAMA_REMOTES` | `ollama.com` | Allowed hosts for remote models |

## Model Lifecycle

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_KEEP_ALIVE` | `5m` | How long models stay loaded (-1 = infinite, 0 = unload immediately) |
| `OLLAMA_LOAD_TIMEOUT` | `5m` | Stall timeout for model loads (0/negative = infinite) |
| `OLLAMA_NOPRUNE` | false | Don't prune model blobs on startup |

## Performance & Concurrency

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_NUM_PARALLEL` | `1` | Max parallel requests |
| `OLLAMA_MAX_LOADED_MODELS` | `0` (unlimited) | Max models per GPU |
| `OLLAMA_MAX_QUEUE` | `512` | Max queued requests |
| `OLLAMA_MAX_TRANSFER_STREAMS` | `4` | Parallel transfers for safetensors pulls/pushes |
| `OLLAMA_FLASH_ATTENTION` | false | Enable flash attention |
| `OLLAMA_KV_CACHE_TYPE` | `f16` | K/V cache quantization type |
| `OLLAMA_CONTEXT_LENGTH` | auto (4k/32k/256k based on VRAM) | Default context length |
| `OLLAMA_SCHED_SPREAD` | false | Schedule models across all GPUs |
| `OLLAMA_GPU_OVERHEAD` | `0` | VRAM reserve per GPU (bytes) |

## GPU Selection

| Variable | Description |
|----------|-------------|
| `CUDA_VISIBLE_DEVICES` | NVIDIA GPU selection by index |
| `HIP_VISIBLE_DEVICES` | AMD GPU selection by numeric ID |
| `ROCR_VISIBLE_DEVICES` | AMD GPU selection by UUID or numeric ID |
| `GGML_VK_VISIBLE_DEVICES` | Vulkan device selection by numeric ID |
| `GPU_DEVICE_ORDINAL` | AMD GPU selection by numeric ID |
| `HSA_OVERRIDE_GFX_VERSION` | Override AMD GPU gfx version |
| `OLLAMA_VULKAN` | Enable Vulkan backend (default: true on non-macOS) |
| `OLLAMA_IGPU_ENABLE` | Enable integrated GPUs |
| `OLLAMA_LLM_LIBRARY` | Override LLM library (bypass autodetection) |

## CUDA-Specific

| Variable | Default | Description |
|----------|---------|-------------|
| `GGML_CUDA_FORCE_MMQ` | — | Force matrix multiplication quantization |
| `LLAMA_ARG_FIT` | `on` | Auto-fit unset memory options |
| `LLAMA_ARG_FIT_TARGET` | — | Target free VRAM margin per device (MiB) |

## Debugging

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_DEBUG` | info | Log level: `1`=debug, `2`=trace |
| `OLLAMA_DEBUG_LOG_REQUESTS` | false | Log inference request bodies + replay curl |
| `OLLAMA_NOHISTORY` | false | Disable readline history |

## Cloud & Auth

| Variable | Default | Description |
|----------|---------|-------------|
| `OLLAMA_NO_CLOUD` | false | Disable cloud features. Also via `~/.ollama/server.json` → `disable_ollama_cloud` |
| `OLLAMA_AUTH` | false | Enable client-server authentication |

## Other

| Variable | Description |
|----------|-------------|
| `OLLAMA_EDITOR` | Path to editor for interactive prompt editing (Ctrl+G) |
| `OLLAMA_MODELS` | Models path (default: `~/.ollama/models`) |
| `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` | Proxy settings (lowercase variants also supported on non-Windows) |
| `OLLAMA_GO_TEMPLATE` | Enable Modelfile TEMPLATE rendering (default: true) |

## Notes

- All env vars are read from `os.Getenv()` — no config file for most settings
- GPU-specific vars (CUDA, HIP, ROCR, VK, GPU_DEVICE_ORDINAL, HSA) are only registered on non-macOS platforms
- Proxy vars also have lowercase variants (`http_proxy`, `https_proxy`, `no_proxy`) on non-Windows

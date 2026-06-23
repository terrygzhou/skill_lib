# Docker vLLM Setup (Terry's Environment)

This system has **two** vLLM containers that share port 8080 — only one runs at a time.

## Active Containers

| Container | Compose Path | Model | Purpose |
|---|---|---|---|
| `vllm-dflash` | `~/llms/vllm/Qwen3.6-27B-AWQ-INT4/docker-compose.yml` | Qwen3.6-27B-AWQ-INT4 | Speculative decoding with DFlash draft model |
| `vllm-lang` | `~/llms/vllm/Qwen3.6-27B-Uncensored-HauhauCS-Aggressive-NVFP4/docker-compose.yml` | Qwen3.6-27B-Uncensored-NVFP4 | Lang-fixer mode (`--language-model-only`), full 131K context |

Both serve as `Qwen3.6-27B`. Swap by stopping one and starting the other.

## Shared Config

- **Image:** `vllm/vllm-openai:cu130-nightly` (both containers)
- **Port:** host `8080` → container `8000`
- **GPU:** all GPUs, runtime: nvidia
- **IPC:** host
- **Restart:** on-failure
- **Tool calling:** `--enable-auto-tool-choice --tool-call-parser qwen3_coder`
- **Thinking:** disabled (`--default-chat-template-kwargs '{"enable_thinking": false}'`)

## Detailed References

- Lang-fixer NVFP4: `references/docker-vllm-langfixer.md`
- DFlash AWQ-INT4: `references/docker-vllm-dflash.md`

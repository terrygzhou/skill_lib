# Model VRAM Fit Estimation

Determining whether a model fits on available GPU memory before downloading.

## Quick Formula (Dense Models)

```
VRAM ≈ model_weights + KV_cache + working_memory

Model weights:
  BF16: params × 2 bytes
  FP8:  params × 1 byte
  Q4:   params × 0.5 bytes
  Q2:   params × 0.25 bytes

KV cache: ~2-5 GB (depends on context length, layers, hidden_size)
Working memory: ~2-4 GB (torch overhead, CUDA graphs, activations)
```

## MoE Models (CRITICAL — All Params Must Load)

MoE models activate only a fraction of parameters per token, but **ALL parameters must reside in VRAM simultaneously**. You cannot selectively load only active experts.

```
VRAM ≈ ALL_PARAMS × quantization_factor + KV_cache + working_memory
```

Example: GLM-5.1 (501B total, 32B active/tok)
- Q2: 125GB minimum — won't fit on 32GB GPU even though active params are only ~16GB at Q2
- No partial loading trick works — all 256 experts must be resident

## Parameter Estimation from config.json

Fetch `config.json` from HuggingFace and compute total parameters:

```bash
curl -s "https://huggingface.co/{org}/{model}/raw/main/config.json" | python3 -c "
import sys,json
c=json.load(sys.stdin)
h=c.get('hidden_size',0); n=c.get('num_hidden_layers',0)
nh=c.get('num_attention_heads',0); nkv=c.get('num_key_value_heads',nh)
ie=c.get('intermediate_size',0); vocab=c.get('vocab_size',0)
# Dense attention (Q+KV+O) + FFN + embedding
attn = 4*n*h*h
ffn = 2*n*h*ie
emb = vocab*h * (1 if c.get('tie_word_embeddings') else 2)
dense = attn+ffn+emb
# MoE expansion
ne = c.get('n_routed_experts',0)
mie = c.get('moe_intermediate_size',ie)
net = c.get('num_experts_per_tok',0)
if ne > 0:
    # Shared FFN exists alongside experts
    experts = ne*n*2*h*mie
    gating = ne*n*h
    total = dense + experts + gating
    active = dense + net*2*h*mie
    print(f'Total: {total/1e9:.1f}B params | Active: {active/1e9:.1f}B/tok')
    print(f'BF16: {total*2/1e9:.0f}GB | Q4: {total/2/1e9:.0f}GB | Q2: {total/4/1e9:.0f}GB')
else:
    print(f'Total: {dense/1e9:.1f}B | BF16: {dense*2/1e9:.0f}GB | Q4: {dense/2/1e9:.0f}GB')
"
```

**⚠️ MoE config fields vary by architecture:**
- **GLM/MoE:** `n_routed_experts`, `moe_intermediate_size`, `num_experts_per_tok`
- **Mixtral/DeepSeek:** `num_local_experts`, `intermediate_size` (shared by experts)
- **Custom attention:** DSA/LoRA attention (Q/KV low-rank projections) requires parsing `q_lora_rank`, `kv_lora_rank`, `v_head_dim` — standard `4*h*h` formula underestimates
- **first_k_dense_replace:** Some architectures (GLM-5.1) use dense layers for first N layers, MoE for rest

## GGUF File Sizes (Alternative — More Accurate)

If GGUF quantizations exist on HuggingFace, the file size IS the VRAM requirement (plus ~15-25% overhead for KV cache and working memory):

```bash
# Check available GGUF quantizations
curl -s "https://huggingface.co/api/models/{org}/{model}-GGUF" | python3 -c "
import sys,json
m=json.load(sys.stdin)
from collections import defaultdict
groups = defaultdict(int)
for s in m.get('siblings',[]):
    f=s.get('rfilename',''); sz=s.get('size',0) or 0
    if f.endswith('.gguf'):
        q=f.split('/')[0]; groups[q]+=sz
for q,t in sorted(groups.items()):
    print(f'{q}: {t/1024**3:.1f} GB')
"
```

Then check HF cache on disk for already-downloaded quantizations:
```bash
ls -lh ~/.cache/huggingface/hub/*/snapshots/*/{model}*/ | grep -i gguf
```

## Decision Matrix (Single RTX 5090, 32GB VRAM)

| Model Size | Quant | Fits? | Notes |
|---|---|---|---|
| < 8B | Any | ✅ | Comfortable headroom |
| 8-14B | Q4+ | ✅ | Good headroom |
| 14-27B | Q4+ | ✅ | Tight but works (Qwen3-27B-Q4 ~16GB) |
| 27B | Q5-Q8 | ⚠️ | Borderline — reduce ctx or add --enforce-eager |
| 32-40B | Q4 | ✅ | ~20-25GB, limited context |
| 40-70B | Q4 | ❌ | ~25-35GB, OOM with KV cache |
| > 70B | Any | ❌ | Requires multi-GPU or massive quantization |
| MoE 500B+ | Any | ❌ | All experts in VRAM, ~125GB+ at Q2 |

## GGUF vs vLLM — Quantization Compatibility

- **llama.cpp (GGUF):** Full quantization support (Q2 through Q8), automatic KV cache spillover to RAM
- **vLLM (Docker):** Supports `--quantization` for modelopt/NVFP4/AWQ, but GGUF support is limited
- **Docker vLLM on 32GB:** Use `--gpu-memory-utilization 0.9`, `--enforce-eager`, `--max-model-len 16384` for large models

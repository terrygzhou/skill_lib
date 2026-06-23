# Self-Improvement Loop Analysis

**Date:** 2026-06-22
**Scope:** Loop Engineering REFLECT phase and feedback mechanisms

## Finding: The loop is a logging system, not a learning system

REFLECT collects data, proposes changes, and writes them to `guardrails.yaml`. But nothing reads from `guardrails.yaml` at runtime. The improvement is recorded but never applied.

## What Works

### Data collection (comprehensive)
- Each cycle records metrics to `storage/cycles/{cycle_id}.json` via `FeedbackAggregator`
- Metrics also stored in ChromaDB vector store (`feedback/chroma_client.py`)
- Metrics tracked: spec_confidence, uat_pass_rate, latency_ms, test_flakiness_rate, review_revisions, security_findings

### Within-cycle quality gates (functional)
- `graph/edges.py` implements conditional routing with max 2 retries per phase
- Thresholds: spec < 0.9, uat < 0.95, security > 0, revisions > 2

### Meta-agent in REFLECT (exists)
- `reflect.py:86` calls `generate_config_diffs()` with LLM analysis of cycle metrics
- Proposes up to 3 config changes with risk levels
- Human approval gate with dry-run validation
- Changes committed via `git-workflow` skill

### Proof of prior learning
- `guardrails.yaml` lines 39-47 contain settings tagged `(from REFLECT cycle-eee15619)`
- Shows the loop DID run and persist changes at least once

## What Breaks

### Critical: REFLECT writes to `guardrails.yaml`, nothing reads it at runtime

**`graph/edges.py` — Hardcoded thresholds:**
```python
if m.spec_confidence < 0.9:    # Hardcoded, not from guardrails
if m.uat_pass_rate < 0.95:     # Hardcoded, not from guardrails
if m.security_findings > 0:    # Hardcoded, not from guardrails
if m.review_revisions > 2:     # Hardcoded, not from guardrails
```

**`graph/nodes/verify.py` — Hardcoded thresholds:**
```python
if latency_ms > 500:           # Hardcoded, not from guardrails
if flakiness > 0.1:            # Hardcoded, not from guardrails
if metrics.review_revisions > 2:  # Hardcoded, not from guardrails
```

**`config/guardrails.yaml` — Values that nobody reads:**
```yaml
quality_thresholds:
  uat_pass_rate: 0.95
  test_flakiness_rate: 0.1
  max_review_revisions: 2
  max_security_findings: 0
  max_latency_ms: 500
```

These values are written to YAML by REFLECT but never loaded by any node or edge.

### Secondary: ChromaDB patterns only consumed by REFLECT
- DEFINE, PLAN, BUILD never query historical patterns
- The agent cannot learn from past mistakes when generating specs or code

### Tertiary: Prompt templates are immutable
- Fabric-optimized prompts in `define.py` are hardcoded strings
- Even if REFLECT decides interview questions are bad, no mechanism to update them

## Remediation Path (in order of impact)

1. **Make edges.py read thresholds from guardrails.yaml** — Load YAML at graph build time, use values from `quality_thresholds` section. This alone closes the primary learning loop.

2. **Make verify.py read thresholds from guardrails.yaml** — Same pattern for latency/flakiness/revisions gates.

3. **Feed historical patterns into DEFINE** — Query ChromaDB for similar past projects, inject into interview-me context.

4. **Let REFLECT update prompt templates** — Write back to `define.py` or a separate prompt config file.

5. **Let REFLECT reorder or swap skills** — Modify skill invocation lists in each node.

## Verification Checklist

When implementing fixes, verify:
- [ ] `edges.py` imports and reads `config/guardrails.yaml` thresholds
- [ ] `verify.py` imports and reads `config/guardrails.yaml` thresholds
- [ ] REFLECT writes thresholds that edges.py actually uses (same key names)
- [ ] A REFLECT-proposed change in cycle N is visible in cycle N+1's routing decisions
- [ ] ChromaDB query results are injected into DEFINE node context

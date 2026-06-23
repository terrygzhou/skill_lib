# Self-Improvement Loop Fixes (A → B → C)

## Problem

REFLECT phase wrote learned thresholds to `config/guardrails.yaml` but `edges.py` and `verify.py` used hardcoded Python literals. Cycle N+1 never benefited from Cycle N's learnings.

## Fix A — Hot-wire guardrails.yaml

- Created `config/guardrails.py` with `get_threshold(key)` — reads from YAML, falls back to built-in defaults if key missing
- `edges.py` — replaced 5 hardcoded thresholds (`min_spec_confidence`, `max_arch_uncertainty`, `max_security_findings`, `max_review_revisions`, `uat_pass_rate`) with `get_threshold()` calls
- `verify.py` — replaced 3 hardcoded thresholds (`max_latency_ms`, `max_test_flakiness_rate`, `max_review_revisions`) with `get_threshold()` calls
- `guardrails.yaml` — extended with all threshold keys organized by phase

## Fix B — Historical feedback injection

- `state.py` — added `feedback_context: str` field to WorkflowState
- `define.py` — added `_load_feedback_context()` that queries ChromaDB for top-3 similar past cycles; injects as "Historical Lessons" block into interview_me and speckit_specify tasks
- `plan.py` — added `_load_feedback_context()` that queries ChromaDB before writing-plans task
- Graceful degradation: returns `""` if ChromaDB unavailable, never blocks the workflow

## Fix C — Externalize prompt templates

- Created `config/prompt_templates.py` — 3 templates (`interview_me`, `speckit_specify`, `api_and_interface_design`) extracted from `define.py`
- `define.py` — imports templates, uses `.format()` for dynamic parts (spec_path)
- `diff_engine.py` — added `apply_prompt_diff()` so REFLECT can evolve templates between cycles

## Self-Improvement Loop Is Now Closed

```
REFLECT → writes thresholds to guardrails.yaml → edges.py/verify.py read them → next cycle behaves differently
REFLECT → proposes prompt changes → diff_engine applies to prompt_templates.py → next cycle uses improved prompts
ChromaDB stores cycle results → DEFINE/PLAN query before starting → historical lessons injected
```

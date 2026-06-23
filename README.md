# skill_lib

Shared skill library for [Hermes Agent](https://github.com/NousResearch/hermes-agent). Generic, reusable skills organized by capability — not by vendor.

## Structure

```
skill_lib/
├── agents/          → Agent orchestration, pipelines, CrewAI tools
├── backend/         → API design, ORM, FastAPI, WebSocket
├── deployment/      → Docker, webhooks, infra provisioning
├── frontend/        → UI engineering, styling, UX research
├── infrastructure/  → Local LLM, Ollama, Linux management
├── monitoring/      → Metrics, logging, observability
├── performance/     → Optimization, tuning, benchmarking
├── planning/        → Specs, requirements, spike experiments
├── quality/         → Testing, review, security, conformance
└── search/          → Vector search, embeddings, retrieval
```

## How to Use

### Option 1: Clone alongside Hermes

```bash
# Clone the library
gh repo clone terrygzhou/skill_lib

# Symlink into your Hermes skills directory
ln -s ~/skill_lib/skill_lib/* ~/.hermes/skills/
```

### Option 2: Direct import (recommended for shared use)

Add to your `config.yaml`:

```yaml
skills:
  paths:
    - ~/.hermes/skills          # local skills (higher priority)
    - ~/skill_lib/skill_lib     # shared library
```

Hermes will scan both paths, deduplicating by skill name.

### Option 3: Fork and extend

```bash
gh repo fork terrygzhou/skill_lib
cd skill_lib
# Add your own skills under skill_lib/<category>/
git add skill_lib/
git commit -m "Add custom skills"
git push origin main
```

## Adding Skills

1. Create a new directory: `skill_lib/<category>/skill-name/`
2. Write `SKILL.md` with proper YAML frontmatter
3. Follow the [Skill Creator](https://hermes-agent.nousresearch.com/docs) guidelines

### Frontmatter template

```yaml
---
name: skill-name
description: "Use when ... (what it does and when to trigger)"
version: 1.0.0
author: Terry Zhou
license: MIT
metadata:
  hermes:
    tags: [tag1, tag2]
    related_skills: [other-skill]
---

# Title

## Overview
...

## When to Use
...

## Common Pitfalls
...

## Verification Checklist
...
```

## Contributing

1. Fork the repo
2. Add or improve skills under the appropriate category
3. Submit a PR to `terrygzhou/skill_lib`

## License

MIT — use freely in your own Hermes Agent setups.

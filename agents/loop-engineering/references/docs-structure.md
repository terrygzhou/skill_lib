# Loop Engineering Docs Structure

Generated 2026-06-23 using the project-documentation workflow (Fabric optimize → delegate_task orchestrator).

## Location

`docs/` under project root `/home/terry/workspace/projects/loop_engineering/docs/`

## Structure

Mirrors the source folder structure:

```
docs/
├── README.md                    # Index with module summary table
├── main.md                      # Entry point
├── config/
│   ├── guardrails.md           # Quality thresholds loader (dynamic from YAML)
│   ├── loader.md               # Config resolution: env > yaml > defaults
│   └── prompt_templates.md     # Externalized ToT+CoT prompt templates
├── feedback/
│   ├── aggregator.md           # Cycle feedback storage/retrieval
│   ├── chroma_client.md        # ChromaDB semantic search
│   └── diff_engine.md          # Config/prompt diff generation + application
├── frontend/backend/
│   ├── app.md                  # FastAPI server (REST + WebSocket)
│   └── workflow_bridge.md      # LangGraph ↔ UI bridge with HIL
├── graph/
│   ├── edges.md                # Dynamic phase routing from guardrails
│   ├── executor.md             # Shared WorkflowRunner (CLI + Web)
│   ├── main.md                 # Graph construction + node/edge wiring
│   ├── state.md                # Pydantic state + metrics models
│   └── nodes/
│       ├── build.md            # Code generation with review loop
│       ├── define.md           # Interview → spec → API design
│       ├── discover.md         # Context/stack gathering
│       ├── plan.md             # Architecture design + task breakdown
│       ├── reflect.md          # Self-improvement analysis
│       ├── seed_data.md        # Test data generation
│       ├── ship.md             # Packaging + deployment prep
│       └── verify.md           # Testing + quality gates
├── tools/
│   ├── llm.md                  # LLM invocation with skill injection
│   └── loader.md               # Skill registry + trigger-based lookup
```

## Stats

- 24 doc files total (23 source file docs + 1 README index)
- ~1,364 lines of documentation

## Regenerating

When the codebase has changed significantly and docs need refreshing:

1. Load `project-documentation` skill
2. Follow the 5-step workflow (inventory → optimize → delegate → index → verify)
3. Overwrite existing docs/ contents

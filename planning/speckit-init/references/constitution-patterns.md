# Constitution Patterns

## Principle Templates by Project Type

### FastAPI/Python Web App (e.g., GloryEV)
```markdown
### 1. User-First Design
All features MUST prioritize customer journey over technical convenience.
Specs must include user scenarios before implementation details.

### 2. Testable Requirements
Every requirement MUST be verifiable through Given/When/Then scenarios.
Vague language ("fast", "intuitive") is prohibited without measurable criteria.

### 3. Technology Agnostic Specs
Specifications MUST NOT prescribe implementation details (frameworks, languages, libraries).
Planning phase handles technical decisions separately.

### 4. Incremental Delivery
Features MUST be decomposable into independently shippable increments.
Each user story must be testable in isolation.

### 5. Legacy Safety
Changes MUST NOT break existing functionality without explicit migration strategy.
Database changes require alembic migrations with rollback.
```

### CLI/DevOps Tool
```markdown
### 1. Backward Compatibility
CLI interface changes MUST maintain backward compatibility for documented commands.
Deprecation requires 2-release notice period.

### 2. Idempotency
All commands MUST be idempotent — running twice produces same result.

### 3. Exit Code Conventions
0 = success, 1 = user error (bad input), 2 = system error (permission, network)
```

### Data Pipeline / ML
```markdown
### 1. Reproducibility
All transformations MUST be deterministic given same inputs and seed.

### 2. Schema Contract
Input/output schemas MUST be versioned and documented. Breaking changes require migration plan.

### 3. Monitoring First
Every pipeline stage MUST emit metrics (rows processed, error rate, latency).
```

## Version Bumping Rules

| Change Type | Bump |
|-------------|------|
| Remove/redefine principle | MAJOR |
| Add new principle | MINOR |
| Clarify wording, fix typos | PATCH |

## Governance Section Template

```markdown
## Governance

### Amendment Process
1. Propose change via constitution update
2. Review against existing principles for conflicts
3. Increment version (semver: MAJOR for principle removal, MINOR for addition, PATCH for clarification)

### Compliance
All specs, plans, and tasks MUST pass constitution check during planning phase.
Violations are CRITICAL findings in speckit-analyze.
```

# Spec-Kit + Agent-Skills Dual-Layer Architecture

**Reference:** Patterns for integrating Spec-Kit (structural workflow orchestration) with agent-skills (execution reasoning) in multi-agent SDLC pipelines.

---

## Core Integration Pattern

Two complementary frameworks, one pipeline:

- **Spec-Kit (WHAT & WHEN):** Determines which files to create, modify, or validate, and the order of operations. Provides deterministic structural sequencing — spec.md → plan.md → tasks.md → implementation → conformance.
- **Agent-Skills (HOW):** Dictates how each agent reasons, validates, and enforces quality while fulfilling Spec-Kit's file update sequence. Embeds engineering discipline — TDD, 5-axis review, vertical slicing, atomic commits, security gates, anti-rationalization.

**Key principle:** Spec-Kit tells the pipeline *what file to touch next and when*. Agent-Skills tells the agent *how to think while touching that file*.

---

## Phase Mapping

| Spec-Kit Phase | File Updated | Agent-Skill Applied | Pipeline Agent |
|---|---|---|---|
| `/speckit-specify` | `specs/NNN-<feature>/spec.md` | spec-driven-development (parse reqs, validate constraints) | PM Agent |
| `/speckit-clarify` | `spec.md` (update) | spec-driven-development (ambiguity detection, max 5 Qs) | PM Agent |
| `/speckit-checklist` | `checklists/requirements.md` | "unit tests for English" (requirement quality) | PM Agent |
| `/speckit-plan` | `plan.md`, `research.md`, `data-model.md`, `contracts/` | planning-and-task-breakdown (dependency mapping) | Architect Agent |
| `/speckit-tasks` | `tasks.md` | incremental-implementation (vertical slicing) | Planner Agent |
| `/speckit-analyze` | (read-only) | cross-artifact consistency | Consistency Checker |
| `/speckit-implement` | `source/` files | TDD + code-review + git-workflow | Coder Agent |
| `/speckit-conformance` | `tests/test_spec_conformance.py` | spec↔code alignment | QA Agent |

---

## Target Architecture (5 Phases)

```
main.py (sequential orchestrator — Pattern 4: user-driven gates)
│
├── PHASE 1: DEFINE (Speckit: specify → clarify → checklist)
│   ├── PM Agent → writes spec.md, runs checklist
│   └── Gate: [HUMAN APPROVAL] — spec accuracy & scope
│
├── PHASE 2: DESIGN (Speckit: plan → tasks)
│   ├── Architect Agent → writes plan.md, research.md, data-model.md
│   ├── Planner Agent → writes tasks.md (vertical slicing)
│   └── Gate: [HUMAN APPROVAL] — technical design & task breakdown
│
├── PHASE 2.5: VALIDATE (Speckit: analyze)
│   ├── Consistency Checker → read-only report
│   └── Gate: [AUTO] — CRITICAL findings block implementation
│
├── PHASE 3: BUILD (Speckit: implement) — REPEATS per task
│   ├── Coder → TDD cycle (RED→GREEN→REFACTOR)
│   ├── Reviewer → 5-axis review (correctness, readability, architecture, security, performance)
│   └── Gate: [AUTO] — lint → test → commit per task
│
├── PHASE 4: VERIFY (Speckit: conformance + security)
│   ├── QA → conformance tests + E2E browser UAT
│   ├── Security Audit → OWASP Top 10, STRIDE
│   └── Gate: [AUTO] — failures block deploy
│
└── PHASE 5: DELIVER (Industrial Cloud Deployment)
    └── Gate: [HUMAN APPROVAL] — production deploy
```

---

## Industrial Deployment Checklist (Phase 5)

12 sub-components, each with an auto-gate:

| Component | Provider Options | Gate |
|---|---|---|
| **IaC** | Terraform / CloudFormation / Pulumi | `terraform plan` passes |
| **DNS** | Route53 / Cloud DNS / Azure DNS | Propagation health check |
| **CDN** | CloudFront / Cloud CDN / Azure CDN | Cache validation, origin hit ratio |
| **TLS** | ACM / Managed Certs | Cert validity, cipher audit |
| **Load Balancing** | ALB / LB with WAF | Health check, WAF syntax |
| **Auto-scaling** | HPA (K8s) / ASG (EC2) | Load test validates triggers |
| **HA & Failover** | Multi-AZ, RDS Multi-AZ | Failover test passes within RTO |
| **Backup & DR** | RDS PITR, S3 cross-region repl | Restore test passes |
| **Observability** | Prometheus+Grafana, ELK, OpenTelemetry | Dashboard renders, alerts fire |
| **CI/CD** | GitHub Actions / GitLab CI | Pipeline end-to-end in staging |
| **Environments** | Dev (Docker), Staging (mirror), Prod (full) | 12-factor config parity |
| **Deploy** | Blue-green / Canary | 180s health window, auto-rollback |

**Critical thresholds:** RTO <5min, RPO <60s, P0 alert <5min ack, auto-scale bounds min 2 / max 20.

---

## New Agents for Full Pipeline

| Agent | Phase | Purpose |
|---|---|---|
| `planner.py` | Phase 2 | speckit-plan → vertical task slicing |
| `task_generator.py` | Phase 2 | speckit-tasks → dependency-ordered tasks.md |
| `consistency_checker.py` | Phase 2.5 | speckit-analyze → read-only cross-artifact report |
| `infra_architect.py` | Phase 5 | Terraform IaC generation from plan.md |
| `deployer.py` | Phase 5 | Blue-green deploy + auto-rollback |
| `observability.py` | Phase 5 | Metrics, logs, tracing, alerting setup |

---

## Infrastructure Directory (IaC)

```
infra/
├── main.tf         # Provider config (AWS/GCP/Azure via DEPLOY_PROVIDER)
├── variables.tf    # DEPLOY_PROVIDER, ENVIRONMENT, REGION, BUDGET_CAP
├── outputs.tf      # URLs, DNS, health check endpoints
├── backend.tf      # State in S3/GCS with locking
├── vpc.tf          # VPC, subnets, NAT, IGW
├── compute.tf      # ECS/EKS or EC2 ASG
├── database.tf     # RDS Multi-AZ + read replicas
├── network.tf      # ALB, target groups, WAF
├── cdn.tf          # CloudFront distribution
├── tls.tf          # ACM certificates
├── dns.tf          # Route53 records
├── storage.tf      # S3 buckets + lifecycle + cross-region
├── backup.tf       # Automated backups + DR
└── observability.tf # Prometheus, Grafana, CloudWatch, OpenTelemetry
```

---

## Config Variables (all env-var driven)

```python
DEPLOY_PROVIDER  = os.environ.get("DEPLOY_PROVIDER", "aws")    # aws|gcp|azure
DEPLOY_ENV       = os.environ.get("DEPLOY_ENV", "staging")      # dev|staging|production
DEPLOY_REGION    = os.environ.get("DEPLOY_REGION", "ap-southeast-2")
BUDGET_CAP       = float(os.environ.get("BUDGET_CAP", "5000"))   # AUD/month
IAC_PATH         = os.environ.get("IAC_PATH", "./infra")
CI_PROVIDER      = os.environ.get("CI_PROVIDER", "github")       # github|gitlab
```

---

## Shared Infrastructure (all agents depend on)

- `agents/llm_client.py` — single LLM factory (no duplication)
- `agents/parsers.py` — unified JSON extraction (no duplication)
- `agents/state.py` — PipelineState TypedDict with reducers (WIRED)
- `config.py` — env-var driven (no hardcoded paths/keys)
- `.specify/` — Speckit templates, scripts, constitution

---

## Deployment Workflow (Blue-Green)

```
Staging (auto, after merge to main):
  build → deploy → smoke tests → conformance → load test → report

Production (human approval):
  DNS swap to new ALB target group
  180s health check window (healthz, DB, CDN warm, metrics)
  fail → auto-rollback to previous version
  pass → monitor 30 min → normal ops

Rollback:
  DNS swap back (<30s, weighted routing)
  DB: no rollback (forward-compatible migrations)
  State: managed services (RDS, S3), not on instances
```

---

## Risks & Mitigations

| Risk | Mitigation |
|---|---|
| IaC complexity (13+ Terraform files) | Start staging-only. Add prod features incrementally. Validate with `terraform plan` each step. |
| Cloud cost overruns | Hard `BUDGET_CAP`. Billing alarms. Auto-scale max bounds. |
| Provider lock-in | Terraform abstraction — provider-agnostic data sources. |
| Agent can't generate correct IaC in one pass | Incremental generation, validate at each step. |

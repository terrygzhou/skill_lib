#!/usr/bin/env bash
# speckit-init.sh - Bootstrap SpecKit scaffolding in current directory
# Usage: bash init-speckit.sh [--numbering sequential|timestamp] [--principles file.md]

set -euo pipefail

NUMBERING="sequential"
PRINCIPLES_FILE=""

while [[ $# -gt 0 ]]; do
  case $1 in
    --numbering) NUMBERING="$2"; shift 2 ;;
    --principles) PRINCIPLES_FILE="$2"; shift 2 ;;
    *) echo "Unknown: $1"; exit 1 ;;
  esac
done

echo "=== SpecKit Init ==="
echo "Numbering: $NUMBERING"

# Check for existing structure
if [[ -d ".specify" ]]; then
  echo "ERROR: .specify/ already exists."
  exit 1
fi

# Create directories
mkdir -p .specify/{memory,scripts/bash,templates}
mkdir -p specs

# init-options.json
cat > .specify/init-options.json <<EOF
{
  "feature_numbering": "$NUMBERING"
}
EOF

# Default constitution (if no file provided)
DEFAULT_CONSTITUTION="# Project Constitution
version: 1.0.0
ratification_date: $(date +%Y-%m-%d)
last_amended_date: $(date +%Y-%m-%d)

## Principles

### 1. User-First Design
All features MUST prioritize user value over technical convenience.

### 2. Testable Requirements
Every requirement MUST be verifiable through Given/When/Then scenarios.

### 3. Technology Agnostic Specs
Specifications MUST NOT prescribe implementation details.

### 4. Incremental Delivery
Features MUST be decomposable into independently testable increments.

### 5. Legacy Safety
Changes MUST NOT break existing functionality without migration strategy.

## Governance

### Amendment Process
1. Propose change via constitution update
2. Review against existing principles
3. Increment version (semver)

### Compliance
All specs, plans, and tasks MUST pass constitution check."

if [[ -n "$PRINCIPLES_FILE" && -f "$PRINCIPLES_FILE" ]]; then
  cp "$PRINCIPLES_FILE" .specify/memory/constitution.md
  echo "Constitution: copied from $PRINCIPLES_FILE"
else
  echo "$DEFAULT_CONSTITUTION" > .specify/memory/constitution.md
  echo "Constitution: default (edit .specify/memory/constitution.md)"
fi

echo "✓ Created .specify/ with templates and scripts"
echo "✓ Created specs/ directory"
echo ""
echo "Next: git add .specify specs && git commit -m 'feat: add SpecKit scaffolding'"

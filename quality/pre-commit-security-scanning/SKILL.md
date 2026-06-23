---
name: pre-commit-security-scanning
description: Create and configure pre-commit hooks to block personal info, local paths, credentials, and internal infrastructure leaks from being committed to version control.
version: 1.0.0
tags: [git, security, privacy, pre-commit, code-hygiene]
---

# Pre-Commit Security & Privacy Scanning

## When to use

Load when initializing a git repository or setting up project hygiene. Use to prevent personal information, local paths, credentials, and internal infrastructure details from being committed to version control.

## Workflow

### 1. Create `.gitignore` with local-path exclusions

```bash
# Local test scripts (contain personal paths)
test_*.py
test_*.sh
```

### 2. Install pre-commit hook

Place in `.git/hooks/pre-commit`:

```bash
#!/bin/bash
# Pre-commit hook: block personal info and local path leaks
# Checks new content only (ignores removed lines)

PATTERNS='pattern|pattern2'

STAGED=$(git diff --cached --name-only --diff-filter=ACM | grep -E '\.(py|md|yaml|yml|txt|json|toml|sh|cfg|ini)$' || true)
[ -z "$STAGED" ] && exit 0

FOUND=0
for file in $STAGED; do
    MATCH=$(git diff --cached -- "$file" | grep '^+' | grep -v '^+++' | grep -E "$PATTERNS" || true)
    if [ -n "$MATCH" ]; then
        echo "🚫 PRE-COMMIT BLOCKED: Sensitive data in $file"
        echo "$MATCH" | head -10
        FOUND=1
    fi
done

if [ "$FOUND" -eq 1 ]; then
    echo ""
    echo "Commit aborted. Remove personal info or use --no-verify."
    exit 1
fi
exit 0
```

Make executable: `chmod +x .git/hooks/pre-commit`

### 3. Configure sensitive patterns

Customize `$PATTERNS` to match your environment:

```
/home/<username>|<email>|<company>|<project_names>|sk-[a-zA-Z0-9]{20}
```

### 4. Run full audit before first push

```bash
# Scan all tracked files for personal info
grep -rn 'pattern' --include='*.py' --include='*.md' --include='*.yaml' . | grep -v '.git/'
```

## Common Pitfalls

### Pattern regex fails silently
- **Symptom:** Hook runs but doesn't catch known leaks.
- **Root cause:** `grep -E` pattern syntax issues or quoting problems.
- **Fix:** Test the pattern independently first: `echo "test string" | grep -E "pattern"`

### Hardcoded paths in config files
- **Symptom:** `guardrails.yaml` or `config.toml` contains `localhost:8080`.
- **Fix:** Use environment variable substitution: `${LLM_BASE_URL:-http://localhost:8080/v1}`

### Test scripts in git
- **Symptom:** `test_dashboard.py` with hardcoded `/home/user/` paths gets committed.
- **Fix:** Add `test_*.py` to `.gitignore`. Keep test scripts local-only.

## Related Skills
- `docker-compose-deployment`: Container deployment with proper env var handling

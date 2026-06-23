#!/bin/bash
# debug_middleware_chain.sh — Quick diagnostic for the OpenCode → Middleware → LiteLLM → vLLM chain
# Usage: bash debug_middleware_chain.sh <opencode_pid>

PID=${1:-$(pgrep -f 'opencode' | head -1)}

echo "=== Middleware Chain Diagnostic ==="
echo ""

# 1. Check OpenCode env
echo "1. OpenCode environment:"
cat /proc/$PID/environ 2>/dev/null | tr '\0' '\n' | grep OPENAI || echo "  No OPENAI env vars found"
echo ""

# 2. Check network connections
echo "2. Network connections from OpenCode:"
ss -tnp | grep $PID | grep 8082 || echo "  No connections to port 8082"
echo ""

# 3. Middleware health
echo "3. Middleware health:"
HEALTH=$(curl -s http://localhost:8082/v1/health 2>/dev/null)
echo "  $HEALTH"
echo ""

# 4. Middleware logs
echo "4. Middleware logs (last 20 lines):"
docker logs --tail 20 responses-middleware 2>&1 || echo "  Container not found"
echo ""

# 5. LiteLLM logs
echo "5. LiteLLM logs (last 10 lines):"
docker logs --tail 10 litellm 2>&1 || echo "  Container not found"
echo ""

# 6. Quick functional test
echo "6. Functional test (string input):"
curl -s -X POST http://localhost:8082/v1/responses \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer dummy-local-key" \
  -d '{"model":"gpt-4o","input":"What is 2+2?"}' | \
  python3 -c "import sys,json; d=json.load(sys.stdin); print('  Status:', d.get('status','?')); print('  Model:', d.get('model','?'))" 2>/dev/null || echo "  Test failed"
echo ""

echo "=== Done ==="

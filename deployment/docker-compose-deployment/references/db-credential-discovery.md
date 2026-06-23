# DB Credential Discovery

When `docker exec` fails with `password authentication failed`, the running container
has its actual credentials from the compose file / env file — not defaults.

## Steps

1. **Read the env file** — The UAT env (`.env.uat`) holds `POSTGRES_PASSWORD`, `DATABASE_URL`, etc.
2. **Read the compose file** — `docker-compose.uat.yml` env section has `POSTGRES_PASSWORD`, `POSTGRES_USER`
3. **Check container env** — `docker exec <container> env | grep DATABASE` shows what the container sees

## Common Mismatch

- `.env.uat` has `GLORYEV_UAT_PASS_2026`
- Guess/assumption: `gloryev123`
- Container env: `DATABASE_URL=postgresql+asyncpg://gloryev:GLORYEV_UAT_PASS_2026@postgres:5432/gloryev_uat`

**Rule:** Always read the actual env/compose file for credentials. Never guess or use defaults from documentation.

## Quick Check

```bash
# Get actual DB credentials from container
docker exec mvp_output-api-1 env | grep DATABASE_URL

# Or read env file
grep POSTGRES_PASSWORD mvp_output/.env.uat
grep POSTGRES_PASSWORD mvp_output/docker-compose.uat.yml
```

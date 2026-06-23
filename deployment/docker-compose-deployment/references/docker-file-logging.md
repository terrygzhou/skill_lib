# Docker Container File Logging

## Problem

`docker logs` only captures stdout/stderr in a ring buffer. Logs are lost on container recreation, cannot be tailed for specific severity, and grow unbounded.

## Solution: uvicorn `--log-config` + Docker named volume

Configure uvicorn to write rotating log files inside the container, persisted on a named Docker volume.

### 1. Dockerfile — create log directory

```dockerfile
RUN mkdir -p /app/logs
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8020", "--log-config", "app/uvicorn_logging.json"]
```

### 2. Logging config (`uvicorn_logging.json`)

```json
{
    "version": 1,
    "disable_existing_loggers": false,
    "formatters": {
        "default": {
            "format": "%(asctime)s %(levelname)s %(message)s"
        }
    },
    "handlers": {
        "stdout": {
            "class": "logging.StreamHandler",
            "formatter": "default",
            "stream": "ext://sys.stdout"
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "formatter": "default",
            "filename": "/app/logs/admin.log",
            "maxBytes": 10485760,
            "backupCount": 5
        },
        "error_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "formatter": "default",
            "filename": "/app/logs/admin-error.log",
            "maxBytes": 5242880,
            "backupCount": 3,
            "level": "ERROR"
        }
    },
    "loggers": {
        "uvicorn.error": {
            "handlers": ["stdout", "file", "error_file"],
            "level": "INFO",
            "propagate": false
        },
        "uvicorn.access": {
            "handlers": ["stdout", "file"],
            "level": "INFO",
            "propagate": false
        }
    },
    "root": {
        "handlers": ["stdout", "file", "error_file"],
        "level": "INFO"
    }
}
```

**Key settings:**
- `propagate: false` on `uvicorn.error` and `uvicorn.access` — prevents duplicate lines when root also has file handlers
- `RotatingFileHandler` with `maxBytes` and `backupCount` — automatic rotation, bounded disk usage
- `stream: "ext://sys.stdout"` — keeps `docker logs` working alongside file output
- `error_file` at `ERROR` level — separate file for errors only

### 3. docker-compose.yml — persist logs on named volume

```yaml
volumes:
  admin_logs:        # named volume declaration

services:
  admin-api:
    volumes:
      - admin_logs:/app/logs   # mount named volume
```

### 4. Access logs

```bash
# View current logs
docker exec mvp_output-admin-api-1 cat /app/logs/admin.log
docker exec mvp_output-admin-api-1 cat /app/logs/admin-error.log

# Tail in real time
docker exec -i mvp_output-admin-api-1 tail -f /app/logs/admin.log

# Find volume path on host
docker volume inspect mvp_output_admin_logs
```

## Pitfalls

### `structlog.PrintLoggerFactory()` does NOT write to file handlers
`PrintLoggerFactory` writes to stdout only. It ignores any file handlers configured on the Python `logging` module. Use uvicorn's `--log-config` to handle file output at the server level instead.

### `structlog.stdlib.LoggerFactory()` with manual file handlers
If you need structlog events in files, you can use `stdlib.LoggerFactory()` and manually add file handlers to the root logger. But this is error-prone — uvicorn's `--log-config` is simpler and more reliable.

### Triple-duplicated log lines
Setting both `uvicorn` (parent) AND `uvicorn.error` + `uvicorn.access` (children) with the same handlers causes 3x duplication. **Fix:** Only configure `uvicorn.error` and `uvicorn.access`, set `propagate: false`, and let `root` catch everything else.

### `--log-config` path is relative to container working directory
Use the path relative to `WORKDIR` in the Dockerfile (typically `/app`). Verify with:
```bash
docker exec <container> cat /app/app/admin/uvicorn_logging.json
```

## When to use

- Any Dockerized FastAPI service where `docker logs` ring buffer is insufficient
- Debugging production issues where logs were lost during container recreation
- Compliance requirements that mandate log persistence
- Multi-service setups where you need to correlate logs across containers

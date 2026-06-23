# Updating DB Records via Container Scripts

## Problem

Need to update existing DB records (e.g., vehicle `image_url`) without rebuilding seed scripts or running migrations. The container has its own Python environment with the app's models and DB connection.

## Workflow

### 1. Write the update script

```python
import sys
sys.path.insert(0, '/app')
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
import asyncio
from app.config import Settings  # Capital S, not lowercase 'settings'

async def update():
    settings = Settings()
    engine = create_async_engine(settings.database_url)
    async with engine.begin() as conn:
        # UPDATE with bound parameters
        model_image_map = [
            ('Eco', '/static/vehicles/byd-atto-1.jpg'),
            ('Apex', '/static/vehicles/byd-sealion-7.jpg'),
        ]
        for model, img in model_image_map:
            await conn.execute(
                text("UPDATE vehicles SET image_url = :img WHERE model = :model"),
                {"img": img, "model": model}
            )
            print(f'Updated: {model} -> {img}')

        # Verify
        result = await conn.execute(text("SELECT brand, model, image_url FROM vehicles"))
        for row in result.fetchall():
            print(f'  {row[0]} {row[1]} -> {row[2]}')

asyncio.run(update())
```

### 2. Copy to container

```bash
docker cp /host/path/script.py mvp_output-api-1:/app/scripts/script.py
```

### 3. Execute (no `-it` flag — stdin not a terminal)

```bash
docker exec mvp_output-api-1 python3 /app/scripts/script.py
```

## Pitfalls

### Import error: `cannot import name 'settings' from 'app.config'`

- **Fix:** Import `Settings` (class), instantiate: `settings = Settings()`
- The config module exports a Settings **class**, not a lowercase `settings` instance

### UndefinedColumnError on model attributes

- **Cause:** `result.scalars()` returns raw tuples, not ORM objects
- **Fix:** Use `result.fetchall()` for raw tuples, or `result.scalars().all()` for ORM objects

### `cannot attach stdin to a TTY-enabled container`

- **Cause:** `docker exec -it` tries to attach TTY
- **Fix:** Drop `-it` flag entirely: `docker exec mvp_output-api-1 python3 script.py`

### Bind parameter error: `A value is required for bind parameter 'img'`

- **Cause:** SQLAlchemy `text()` needs explicit parameter dict
- **Fix:** `text("UPDATE ... SET image_url = :img WHERE model = :model"), {"img": img, "model": model}`

### Script not found

- **Cause:** Path doesn't exist in container
- **Fix:** Verify with `docker exec mvp_output-api-1 ls /app/scripts/` before running

## When to Use

- Batch updates to existing records
- Quick data fixes that don't warrant seed script changes
- Populating NULL columns with derived values
- Image URL mapping (model name → static file path)

## Alternative: Direct psql

For simple updates, `docker exec` with psql works too:

```bash
docker exec mvp_output-postgres-1 psql -U gloryev -d gloryev -c \
  "UPDATE vehicles SET image_url = '/static/vehicles/byd-atto-1.jpg' WHERE model = 'Eco';"
```

But Python scripts are better for:
- Complex logic (conditional updates, joins, aggregations)
- Verifying results in the same transaction
- Using existing model definitions for column names

## Reference

Related: `references/vehicle-image-loading.md` for downloading images, `references/seed-injection.md` for full seed workflows.
# Feature Removal Checklist (FastAPI + SQLAlchemy + Jinja2 stack)

When removing a feature from the full stack (model → service → router → template → test),
follow this order to avoid orphaned references that cause import errors or runtime crashes.

## Removal Order

1. **Service layer** — Remove imports, methods, and relationship references
2. **Related models** — Remove `relationship()` calls from parent/child models
3. **Model registry** — Remove import and export from `models/__init__.py`
4. **Router** — Remove endpoints, imports, and `@router` registrations (if entire module removed)
5. **Templates** — Remove UI tabs, panels, and JS functions from Jinja2 templates
6. **Test files** — Delete dedicated test files for removed feature
7. **Model file** — Delete the standalone model file last (after all references are removed)
8. **Seed scripts** — Remove seed data creation for the feature's tables

## Verification

After removal:
```bash
# Search for orphaned references
grep -rn "ServiceGallery" mvp_output/app/  # Should return nothing
grep -rn "gallery" mvp_output/app/templates/  # Check for leftover UI refs

# Verify app starts cleanly
docker compose restart api
docker compose logs api --tail=20  # No ImportError or AttributeErrors
```

## Docker-Specific Notes

- Hot-deploy changes with `docker cp` for immediate effect
- Restart container if Python imports changed (routers, services)
- Jinja2 template changes take effect immediately (no restart needed)
- Run `docker cp seed_all.py container:/tmp/` + `docker exec python /tmp/seed_all.py` to re-seed without the removed feature

## Example: Removing "Gallery" from Garage Service

Applied to GloryEV project — removed `ServiceGallery` model:
- Removed import + methods from `garage_service.py` (create, list, delete, bulk)
- Removed `relationship("ServiceGallery", ...)` from `service_record.py`
- Removed import/export from `models/__init__.py`
- Removed gallery tab + panel + `loadGallery()` from `garage.html`
- Removed gallery case from `loadPanel()` switch
- Deleted test files
- Deleted `models/service_gallery.py`
- Re-seeded to ensure no orphaned `service_galleries` rows

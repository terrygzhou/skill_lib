# FastAPI Route Shadowing: Literal vs Parameterized Routes

## Session: June 9, 2026 — GloryEV Customer App

## The Bug
`PUT /api/v1/customers/me` returned `422 Unprocessable Entity` with error `\"Invalid UUID format: me\"`.

## Root Cause
The parameterized route `PUT /{customer_id}` was defined BEFORE the literal route `PUT /me`. FastAPI processes routes in definition order — the parameterized route captured `/me` as a `customer_id` parameter and attempted to parse `\"me\"` as a UUID.

## Fix
```python
# CORRECT ORDER — literal routes first, parameterized routes last

@router.put(\"/me\", summary=\"Update my customer profile\")
async def update_my_customer(
    data: CustomerUpdate,
    customer_id: str = Depends(get_customer_id),
    db: AsyncSession = Depends(get_db),
):
    ...

@router.put(\"/{customer_id}\", summary=\"Update customer profile\")
async def update_customer(
    customer_id: str,
    data: CustomerUpdate,
    current_customer_id: str = Depends(get_customer_id),
    db: AsyncSession = Depends(get_db),
):
    ...
```

## Rule
**Literal routes MUST be defined before parameterized routes** in any FastAPI router. This applies to ALL HTTP methods (GET, POST, PUT, DELETE).

## Examples of common shadowing patterns
- `GET /me` must come before `GET /{id}`
- `POST /create` must come before `POST /{id}`
- `DELETE /all` must come before `DELETE /{id}`
- `GET /body-types` must come before `GET /{vehicle_id}` ✅ (June 2026)
- `GET /drivetrains` must come before `GET /{vehicle_id}` ✅ (June 2026)
- `GET /search` must come before `GET /{vehicle_id}` ✅ (June 2026)

## Second Incident: Vehicle Routes (June 13, 2026)

`GET /api/v1/vehicles/body-types` and `GET /api/v1/vehicles/drivetrains` both returned **500 Internal Server Error** with `\"Invalid UUID format: body-types\"`.

The router had:
```python
@router.get(\"/{vehicle_id}\")  # Defined FIRST — captures ALL paths
async def get_vehicle(vehicle_id: str, ...):
    vehicle = await vehicle_service.get_vehicle(vehicle_id, db)
```

When requesting `/body-types`, FastAPI matched it against `/{vehicle_id}`, parsed `\"body-types\"` as the parameter, and the service tried `uuid.UUID(\"body-types\")` → **ValueError**.

**Fix:** Added the literal routes BEFORE the parameterized route:
```python
@router.get(\"/brands\", response_model=List[str])
async def list_brands(db: AsyncSession = Depends(get_db)): ...

@router.get(\"/body-types\", response_model=List[str])
async def list_body_types(db: AsyncSession = Depends(get_db)): ...

@router.get(\"/drivetrains\", response_model=List[str])
async def list_drivetrains(db: AsyncSession = Depends(get_db)): ...

@router.get(\"/search\", response_model=List[VehicleList])
async def search(query: str, ...): ...

# Parameterized route LAST
@router.get(\"/{vehicle_id}\", response_model=VehicleResponse)
async def get_vehicle(vehicle_id: str, ...): ...
```

## Diagnostic
If you see `Invalid UUID format: <string>` or `MissingGreenlet` errors on an endpoint that seems to exist, check the route ordering. The string is being captured by a `/{id}` parameterized route instead of its own literal handler.

## Verification
```bash
curl -s http://localhost:8010/api/v1/vehicles/body-types
# Expected: [\"Hatchback\",\"Other\",\"SUV\",\"Sedan\"]

curl -s http://localhost:8010/api/v1/vehicles/drivetrains
# Expected: [\"fwd\",\"rwd\",\"awd\"]

curl -s \"http://localhost:8010/api/v1/vehicles/search?query=seal\"
# Expected: JSON array of matching vehicles
```

## Third Incident: Document Routes (June 16, 2026)

`POST /api/v1/documents/upload` returned **404** and `GET /api/v1/documents/download/{id}` returned **404** — both were being captured by `GET /{doc_id}`.

**Root cause:** The parameterized `/{doc_id}` route was defined before the literal `/upload` and `/download/{doc_id}` routes. Even though `/upload` is a POST and `/{doc_id}` is a GET, the `/download/{doc_id}` route (GET) was shadowed by `/{doc_id}` (GET) since they share the same HTTP method.

**Fix — Group routes by priority: static endpoints first, then parameterized:**
```python
# CORRECT ORDER — static routes first (regardless of method), parameterized last

@router.post(\"/upload\", response_model=DocumentResponse)
async def upload_document_file(...): ...

@router.get(\"/download/{doc_id}\")
async def download_document(doc_id: str, ...): ...

# Parameterized routes LAST — these capture anything not matched above
@router.get(\"/\", response_model=dict)
async def list_documents(...): ...

@router.get(\"/{doc_id}\", response_model=DocumentResponse)
async def get_document(doc_id: str, ...): ...

@router.delete(\"/{doc_id}\")
async def delete_document(doc_id: str, ...): ...
```

**Rule extension:** Even when HTTP methods differ (POST vs GET), define literal routes before parameterized ones for clarity and to prevent accidental shadowing when method signatures change.

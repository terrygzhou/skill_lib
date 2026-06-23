# Owned Entities Dropdown — Select from Customer's Owned Resources with Identifiers

## Trigger
User needs to select from their owned resources (vehicles, devices, accounts) where each item needs a human-readable identifier (plate number, serial number, etc.) displayed alongside entity details.

## Context
Built for Glory EV — garage service booking where the user selects their owned vehicle units. The VehicleUnit model has a `customer_id` FK for ownership and a `plate_num` field for display. The dropdown needed to show `[GLR-001] BYD Aura 2026` instead of just `BYD Aura`.

## Pattern

### 1. Schema — Include both entity's own fields AND parent entity's display fields

```python
class OwnedVehicleUnit(BaseModel):
    id: uuid.UUID
    vin: str
    plate_num: str | None = None
    vehicle_id: uuid.UUID
    brand: str | None = None
    model: str | None = None
    year: int | None = None
    status: str | None = None
    model_config = {"from_attributes": True}
```

**Key principle:** The response must include enough context for the UI to display a meaningful label without requiring a second API call.

### 2. Service — Join owned records with parent entity for display fields

```python
async def get_owned_vehicle_units(customer_id: str, db: AsyncSession) -> list[dict]:
    from app.models import VehicleUnit
    query = select(VehicleUnit).where(
        VehicleUnit.customer_id == uuid.UUID(customer_id)
    ).order_by(VehicleUnit.plate_num)
    result = await db.execute(query)
    units = result.scalars().all()

    units_with_vehicle = []
    for unit in units:
        unit_dict = {
            "id": str(unit.id),
            "vin": unit.vin,
            "plate_num": unit.plate_num,
            "vehicle_id": str(unit.vehicle_id),
            "status": unit.status.value if unit.status else None,
        }
        vehicle = await db.get(Vehicle, unit.vehicle_id)
        if vehicle:
            unit_dict["brand"] = vehicle.brand
            unit_dict["model"] = vehicle.model
            unit_dict["year"] = vehicle.year
        units_with_vehicle.append(unit_dict)
    return units_with_vehicle
```

**Alternative for small N:** Use a single `joinedload` instead of N+1:
```python
stmt = (
    select(VehicleUnit, Vehicle)
    .join(Vehicle, VehicleUnit.vehicle_id == Vehicle.id)
    .where(VehicleUnit.customer_id == uuid.UUID(customer_id))
)
```

### 3. Router — Authenticated endpoint scoped to current customer

```python
@router.get("/my-vehicles/", response_model=list[OwnedVehicleUnit])
async def get_my_vehicles(
    request: Request,
    customer_id: str = Depends(get_customer_id),
    db: AsyncSession = Depends(get_db),
):
    return await service.get_owned_vehicle_units(customer_id, db)
```

### 4. Frontend — Format display with identifier + entity info

```js
function populateVehicleSelect(selectId) {
    const sel = document.getElementById(selectId);
    if (!sel) return;
    sel.innerHTML = '<option value="">Select vehicle...</option>';
    _vehicles.forEach(v => {
        const opt = document.createElement('option');
        opt.value = v.vehicle_id;  // Use the vehicle_id, not the unit_id
        const plate = v.plate_num ? `[${v.plate_num}]` : '[VIN: ' + v.vin.slice(0, 6) + '...]';
        opt.textContent = `${plate} ${v.brand || '?'} ${v.model || '?'} ${v.year || '?'}`;
        sel.appendChild(opt);
    });
}
```

## Display Format
- **Primary:** `[PLATE] Brand Model Year` — e.g., `[GLR-001] BYD Aura 2026`
- **Fallback:** `[VIN: xxxx...]` when plate is NULL
- **Placeholder:** `?` for any NULL display field

## Why This Pattern
- User's owned entities ≠ catalog entities — they're a subset with ownership linkage
- The `vehicle_id` (parent entity) is what the booking form needs, not the `unit_id`
- Plate numbers are the primary human identifier — VIN is too long and abstract
- NULL plate numbers are common (unregistered vehicles) — always have a fallback

## Variations
- **Serial numbers** — `[S/N: ABC123] Model X 2025`
- **Account numbers** — `[ACC-001] Checking Account`
- **Device MAC addresses** — `[MAC: XX:XX:XX] Router v2`
- **Any resource** where the user owns multiple instances and needs disambiguation
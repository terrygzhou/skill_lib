## Vehicle Unit Ownership Pattern

### Problem
`Vehicle` was a catalog model (type/spec). No way to track physical units (VIN, plate) or scoping services to a specific physical car. Initial approach used M:N `CustomerVehicle` join table.

### User Correction
Rejected `UniqueConstraint(customer_id, vehicle_id)` — "a customer can't own two units of the same model?" → User pointed out customers CAN own two identical models (e.g., two BYD Han). The constraint was arbitrary.

### Solution
Created `VehicleUnit` as a standalone entity representing a specific physical car:
- `vehicle_id → vehicles.id` (which catalog model)
- `customer_id → customers.id` (nullable, set on delivery)
- `vin` (unique), `registration_number` (unique)
- `status` enum lifecycle: allocated → in_production → in_transit → delivered → returned
- `order_id` (originating order)
- `purchase_price`, `delivered_at`, `notes`

### Propagation
Added `vehicle_unit_id` FK to:
- `ServiceRecord`, `ServiceBooking`, `Invoice`, `ServiceFeedback`, `ServiceReminder`
- Updated `Vehicle.units`, `Customer.vehicle_units`, `Order.vehicle_units` reverse relationships

### Key Relationship Graph
```
Customer (1) ── owns ── (M) VehicleUnit ── is_model ── (1) Vehicle
                          │
                          └── created_from: Order (1)
                          │
                          └── has: ServiceRecord (M)
                          │
                          └── has: ServiceBooking (M)
                          │
                          └── has: Invoice (M)
                          │
                          └── has: ServiceReminder (M)
                          │
                          └── has: ServiceFeedback (M)
```

### Lesson
- Never impose arbitrary constraints that don't hold in reality
- User wants complete relationship diagrams, not partial snippets
- Always verify bulk patches with `ast.parse()`
- Catalog model ≠ physical unit. Keep them separate entities.

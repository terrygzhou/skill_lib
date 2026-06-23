# BYO (Bring Your Own) Vehicle Pattern

## Context

Customer brings an existing vehicle into the system for service/maintenance, without having purchased it through the platform. The vehicle is still a `VehicleUnit` (physical unit) but follows a different lifecycle.

## `USED` Status

```python
class VehicleUnitStatus(str, Enum):
    ALLOCATED = "allocated"      # order placed, unit allocated
    IN_PRODUCTION = "in_production"  # manufacturing
    IN_TRANSIT = "in_transit"  # shipping to customer
    DELIVERED = "delivered"     # handed to customer
    RETURNED = "returned"       # customer returned unit
    USED = "used"             # BYO — existing vehicle for service
```

## Field State Comparison

| Field | Purchased (delivered) | BYO (used) |
|-------|----------------------|-----------|
| `customer_id` | Set on delivery | Set on registration |
| `order_id` | Linked to purchase order | `NULL` |
| `registration_number` | Assigned at registration | Customer provides |
| `purchase_price` | Set from order | `NULL` |
| `delivered_at` | Set on handover | `NULL` |
| `status` | `delivered` | `used` |

## Why `USED` instead of separate table?

`VehicleUnit` already has the shape needed:
- Identity: VIN, registration
- Ownership: `customer_id`
- Lifecycle: `status` enum
- Service linkage: `vehicle_unit_id` on all service tables

A separate "BYO vehicle" table would be redundant. The `USED` status cleanly partitions the lifecycle.

## Query Pattern

```python
# Get all vehicles owned by customer (both purchased and BYO)
stmt = select(VehicleUnit).where(
    VehicleUnit.customer_id == customer_id,
    VehicleUnit.status != VehicleUnitStatus.RETURNED,
)

# Filter to purchased only
stmt.where(VehicleUnit.order_id.isnot(None))

# Filter to BYO only
stmt.where(VehicleUnit.order_id.is_(None))
```

## Alembic Migration Pattern

For bulk FK propagation across 6+ tables, use a single migration with:

```python
# Create table first
op.create_table("vehicle_units", ...)

# Then add FKs to existing tables
op.add_column("orders", sa.Column("vehicle_unit_id", ...))
op.add_column("service_bookings", sa.Column("vehicle_unit_id", ...))
# ... etc
```

Each table gets indexed FK column with `nullable=True` for backward compatibility.

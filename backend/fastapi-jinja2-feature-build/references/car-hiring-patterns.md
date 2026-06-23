# Car Hiring Feature Patterns

Built for GloryEV CustomerApp — EV subscription/hiring service.

## Data Model
- `Hiring`: core entity linking customer, vehicle_unit, plan, payment
- `HiringPlan`: pricing tiers (trial, short, medium, long)
- `VehicleUnit.plate_num`: AU plate identifier, nullable until registered
- `Customer.vehicle_units`: ownership via `customer_id` FK
- Payment: `hiring_id` nullable FK for hiring-specific payments (separate from orders)

## Flow
1. Browse hireable vehicles (`/hire`)
2. Select vehicle → view plans → fill application (`/hire/{id}`)
3. Submit → returns `payment_id` → redirect to `/payment/{payment_id}`
4. Payment complete → redirect to `/`
5. Hiring status: `pending` → `approved` (on payment) / `declined`

## API Endpoints
- `GET /api/v1/hire/vehicles/` — hireable vehicles (delivered/used/returned)
- `GET /api/v1/hire/plans/` — available plans
- `POST /api/v1/hire/` — create hiring (returns payment_id)
- `GET /api/v1/hire/my-hirings/` — user's hirings
- `GET /api/v1/payments/hiring/{id}` — hiring payment detail
- `POST /api/v1/payments/hiring/{id}/complete` — complete hiring payment

## Pricing Logic
- `duration_weeks = (end_date - start_date).total_seconds() / 86400 / 7`
- `discounted_rate = weekly_rate * (1 - membership_discount / 100)`
- `total_payable = rental_cost + upfront_fee + deposit`
- Insurance excess held separately (not charged upfront)

## Membership Discounts
- Bronze: 0%, Silver: 5%, Gold: 10%, Platinum: 15%, Diamond: 20%

## Australian Plate Conventions
- VIC: `ABC 123` format
- Fleet: `GLR ###` branded prefix
- BYO: `BYO ###` customer-owned
- In-production/in-transit: no plate yet (null)

# carbar.com.au — Car Subscription Reference (2026-06)

## URL Patterns

| Page | Pattern | Example |
|------|---------|---------|
| Browse | `/cars/subscribe` | `/cars/subscribe` |
| Browse (brand) | `/cars/subscribe/{brand}` | `/cars/subscribe/toyota` |
| Detail | `/cars/subscribe/{brand}/{model}/{slug}-{id}` | `/cars/subscribe/mitsubishi/outlander/2025-suv-cb-157450` |
| EV info | `/electric-vehicles` | (marketing, not browse) |

## Extracted Data Model

### Listing Card Fields
- Tags: Recently added / Brand new / Sale / EOFY Sale
- Image (primary)
- Year + Make + Model (e.g., "2025 MITSUBISHI OUTLANDER")
- Transmission (Automatic)
- Body type (SUV)
- Fuel type (Petrol / Electric)
- State badge (VIC / NSW / QLD)
- Price: `$270 per week`

### Filters
- EV only toggle
- Location (state/city)
- Price range (From / To)
- Make and Model (cascading)
- New or Used (checkbox + count)
- Body type (Cab Chassis, Coupe, Fastback, Hatchback, Sedan, SUV, etc.)
- Features (Apple CarPlay, Cruise Control, Keyless Entry, Leather Seats, Parking Assist)

### Detail Page
- Image gallery (8 images, thumbnails)
- Breadcrumb: Home → Cars → Subscribe → {Model}
- Badges: Recently added, Brand new, EOFY Sale
- State location badge (VIC)
- Vehicle header: Year + Make + Model + Transmission + Body + Fuel
- **Pricing**: `$270 per week` + `$1,706 Upfront Fee` + `Total min. cost $2,786`
- **Inclusions**: Insurance, rego, roadside, servicing
- **Plan selector**: Standard subscription (flexible, 2wk notice) / Min-term 12mo (+ 1mo free)
- **Delivery date**: "Get it by 29 Jun 26"
- **CTA**: "Subscribe now"
- **At a glance**: Year, Transmission, Seats, Drive type, Fuel type, Engine, Body type, Colour, ANCAP rating
- **Features**: Interior / Exterior / Entertainment / Performance / Comfort / Safety / Other (expandable)
- **Cross-sell**: "Sell your car to subscribe" section
- **Reviews**: Customer testimonials with names and dates

### Pricing Structure
| Component | Detail |
|-----------|--------|
| Weekly rate | Base price per week (varies by vehicle) |
| Upfront fee | 4 weeks advance payment |
| Minimum term | 12 months for discounted rate (+ 1 month free) |
| Standard plan | Flexible, stop/swap with 2 weeks notice |
| Inclusions | Insurance, rego, roadside, servicing |
| Exclusions | Tolls, fuel/charging, infringements |

## Navigation Structure
- Personal: Car subscription, EV subscription, Trade in, Long term rental, Lease, Rent-to-own
- Business: Novated lease, Novated subscription, Fleet subscription, Employee benefits
- Support: FAQs, roadside assistance, accident management

## Key UX Pattern: Subscribe Now Flow
1. Browse → filter → select vehicle
2. Detail → choose plan → click "Subscribe now"
3. (Behind sign-in) Application → personal details → terms → submit
4. Approval → vehicle assignment → pickup/delivery

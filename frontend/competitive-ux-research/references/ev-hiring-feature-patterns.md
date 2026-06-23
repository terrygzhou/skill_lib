# EV Car Hiring — Feature Design Patterns (from carbar.com.au analysis, 2026-06)

## Membership Discount Integration

carbar does NOT tie subscription pricing to customer loyalty tiers. This is a Glory EV differentiator.

Pattern: store per-tier discount rates on the plan template, snapshot tier at application time.

```python
# On HiringPlan
discount_bronze: Numeric(4,2) (default=0.00)   # 0%
discount_silver: Numeric(4,2) (default=5.00)   # 5%
discount_gold: Numeric(4,2) (default=10.00)    # 10%
discount_platinum: Numeric(4,2) (default=15.00) # 15%
discount_diamond: Numeric(4,2) (default=20.00) # 20%
```

**Why store per-plan, not global lookup:** Plans can have different discount ceilings (e.g., fleet plans cap at 10%). Per-tier fields on the plan give flexibility.

**Snapshot at application:** Store `membership_tier` and `membership_discount_pct` on the Hiring record. Future tier changes don't affect existing hirings.

## ID Verification (AU compliance)

carbar does ID check post-subscription (manual). Glory EV requires pre-payment verification.

```python
class HiringDocument:
    document_type: Enum[drivers_license, medicare_card, passport]
    document_number: String(100)
    issuing_country: String(10)  # "AU"
    status: Enum[pending, verified, rejected]
    file_url: String(500)  # photo upload
    verified_at: DateTime (nullable)
```

**Key:** Primary ID (driver's licence) is mandatory. Secondary ID (medicare OR passport) is required for identity verification. If licence already exists on customer profile, auto-populate with "Use this" confirmation.

## Payment Flow

carbar requires sign-up → manual review → payment. Glory EV: inline payment during application.

```python
class HiringPayment:
    method: Enum[credit_card, bank_transfer]
    status: Enum[pending, authorized, paid, refunded, partially_refunded, failed]
    # Card
    card_last4: String(4), card_type: String(20)  # Visa/Mastercard
    # Bank
    bsb: String(6), account_number: String(9)
```

**AU payment patterns:** Bank transfer preferred for large deposits (direct debit). Credit card for instant authorization. Total payable = discounted rental + upfront fee + deposit.

## T&C Declaration

```python
# On Hiring
tc_accepted: Boolean (default=False)
tc_version: String(50)  # "HRT-2026-01"
tc_accepted_at: DateTime (nullable)
```

**6 required checkboxes before submission:**
1. Valid driver's licence
2. Over 21 years of age
3. No disqualifying conditions
4. Insurance excess acknowledged ($2,500 per claim)
5. Hiring T&C accepted (versioned)
6. Deposit refundable within 5 business days

## Insurance

carbar includes insurance in weekly rate. Glory EV: ALWAYS included, but excess disclosed upfront.

```python
# On HiringPlan
includes_insurance: Boolean (default=True, never False)
insurance_excess: Numeric(10,2) (default=2500.00)
```

## Rental Order Summary Fields

The printable order summary must include ALL of:
- Order ID (e.g., HR-2026-0042)
- Vehicle selected (year, make, model, color, registration)
- Membership tier + discount applied
- Subscription plan (name, period, base rate, discounted rate)
- Pickup address + date + time preference
- Insurance cover type + excess fee
- Amount charged on delivery (charger rental, toll pass)
- Total payable today (rental cost + upfront fee + security deposit)
- Payment method (card last-4 or bank BSB)
- ID verified (licence number + secondary ID)
- T&C version + acceptance date
- Declaration status (electronically signed)
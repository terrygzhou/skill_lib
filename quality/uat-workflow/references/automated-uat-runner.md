# Automated UAT Runner Pattern

## Overview

Complements browser-based UAT with a Python test runner that validates API endpoints, data integrity, and HTTP responses. Generates both human-readable and machine-readable reports for CI/CD integration.

## Location

`/home/terry/workspace/projects/GloryEV_CustomerApp/uat_runner.py`

## Test Coverage

| # | Test Category | Method | Details |
|---|---------------|----------|---------|
| 1 | Homepage | HTTP GET | Verify landing page renders |
| 2 | API Health | HTTP GET | Auth endpoint responsive |
| 3 | Authentication | POST /auth/login | Login + token validation |
| 4 | Vehicle Browse | HTTP GET /browse | 12 vehicles with filters |
| 5 | Vehicle Detail | HTTP GET /vehicle/{id} | Specs, gallery rendering |
| 6 | Customer Profile | GET /api/v1/customers/me | Profile data accessible |
| 7 | Orders | HTTP GET /orders | Order history page |
| 8 | Customer Care | HTTP GET /care | Support hub with tabs |
| 9 | FAQs API | GET /api/v1/care/faqs | 10 FAQs available |
| 10 | Cases API | GET /api/v1/care/cases | Support cases endpoint |
| 11 | Enquiries API | GET /api/v1/care/enquiries | Enquiries endpoint |
| 12 | Orders API | GET /api/v1/orders/ | Ownership scoping works |
| 13 | Bookings | HTTP GET /bookings | Booking management |
| 14 | Membership | HTTP GET /membership | Dashboard accessible |
| 15 | Database Integrity | Docker exec | Record counts validated |
| 16 | Static Assets | Filesystem | 12 vehicle images |
| 17 | Navigation | HTTP GET | All 7 nav links |
| 18 | Error Handling | HTTP GET /nonexistent | 404 for unknown routes |
| 19 | Docker Health | Docker inspect | Container health status |
| 20 | Payment Flow | POST /api/v1/payments/ | Payment creation |
| 21 | Image Gallery | HTTP GET static files | Static image serving |
| 22 | Configurator | GET /vehicles/{id}/configurations | Configuration options |

## Key Learnings

### Payment Schema
- Payment methods use Pydantic enum: `stripe`, `bank_transfer`, `other`
- Invalid values like `credit_card` trigger 422 errors
- Always check `PaymentCreate.model_json_schema()` to verify enum values

### Static Asset Paths
- Case-sensitive: `byd-atto-1.jpg` works, `BYD-Vantage-01.jpg` does not
- Paths are served via `/static/vehicles/` mount
- Verify with: `curl -s -o /dev/null -w "%{http_code}" http://localhost:8010/static/vehicles/byd-atto-1.jpg`

### HTTP Response Parsing
- Use `curl -s -D -` to capture headers separately
- Parse HTTP status code from first line of response
- Fallback: `requests` library for JSON API tests

## Report Output

```
============================================================
GLORY EV CUSTOMER APP - UAT TEST REPORT
============================================================
Date:       2026-06-10 15:23:21
Environment: Docker UAT (mvp_output)
Total:      22
Passed:     21 (95%)
Failed:     0
Warnings:   1
============================================================
```

JSON output (`uat_report.json`) includes:
- Full result array with status, details, timestamps
- Machine-parseable for CI/CD pipelines
- Summary object with pass/fail/warning counts

## Usage

```bash
# Run from project root
python3 uat_runner.py

# Output files
cat uat_report.txt   # Human-readable
cat uat_report.json  # Machine-readable
```

## Pitfalls

1. **Seed data must be injected before running** — `seed_all.py` creates test users and business entities
2. **Payment schema mismatches** — Always verify enum values against `PaymentCreate` schema
3. **Static asset casing** — Use lowercase filenames matching actual filesystem
4. **Container health** — Wait for "healthy" status before testing
5. **Transient failures** — Image gallery test may timeout on first attempt (retry pattern)

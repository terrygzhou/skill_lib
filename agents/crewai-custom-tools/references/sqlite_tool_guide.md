# SQLite Tool — Table Schemas & Agent Usage

## Table: tests
| Column | Type | Default |
|--------|------|---------|
| id | INTEGER PK | AUTOINCREMENT |
| name | TEXT | |
| status | TEXT | 'PENDING' |
| module | TEXT | |
| duration_ms | INTEGER | 0 |
| agent | TEXT | |
| phase | INTEGER | |
| details | TEXT | '' |
| timestamp | TEXT | datetime('now') |

**Agent C** inserts unit tests. **Agent E** updates status on execution.

## Table: benchmarks
| Column | Type | Default |
|--------|------|---------|
| id | INTEGER PK | AUTOINCREMENT |
| test_name | TEXT | |
| metric | TEXT | |
| value | REAL | |
| unit | TEXT | |
| threshold | REAL | |
| passed | BOOLEAN | |
| agent | TEXT | |
| phase | INTEGER | |
| timestamp | TEXT | datetime('now') |

**Agent E** inserts after performance testing.

## Table: signoffs
| Column | Type | Default |
|--------|------|---------|
| id | INTEGER PK | AUTOINCREMENT |
| agent | TEXT | |
| phase | INTEGER | |
| decision | TEXT | 'PENDING' (APPROVED / REJECTED / CONDITIONAL) |
| comments | TEXT | '' |
| timestamp | TEXT | datetime('now') |

**Any agent** inserts when reviewing another agent's output.

## Table: crs (Change Requests)
| Column | Type | Default |
|--------|------|---------|
| id | INTEGER PK | AUTOINCREMENT |
| cr_number | TEXT | |
| title | TEXT | |
| severity | TEXT | 'medium' |
| assignee | TEXT | |
| module | TEXT | |
| description | TEXT | '' |
| status | TEXT | 'OPEN' (OPEN/IN_PROGRESS/FIXED/VERIFIED/CLOSED) |
| timestamp | TEXT | datetime('now') |

**Agent B or C** inserts on bug discovery. **Agent E** updates status.

## Table: audit_log
| Column | Type | Default |
|--------|------|---------|
| id | INTEGER PK | AUTOINCREMENT |
| event_type | TEXT | |
| agent | TEXT | |
| phase | INTEGER | |
| details | TEXT | '' |
| timestamp | TEXT | datetime('now') |

**Any agent** inserts for phase transitions, approvals, merges.

## Operations
- `init` — creates all tables, returns list of tables
- `insert` — requires `table` + `record` (JSON string), returns inserted ID
- `query` — requires `table`, optional `where_clause`, returns rows
- `update` — requires `table` + `record` (JSON string, only changed fields) + `where_clause`
- `count` — requires `table`, returns count

# Iterative Spec Refinement

When a user asks to add/modify a user story, FR, or section in an already-created spec.

## Workflow

1. **Read the full spec** — `read_file` on `specs/NNN-<feature>/spec.md`
2. **Identify insertion point** — add new US near related stories, grouped by priority
3. **Add the new user story** with proper `### US{N}: [Priority Px] Title` heading format
4. **Renumber subsequent US** — every US after the insertion point increments by 1 (US5→US6, US6→US7, etc.)
5. **Add matching FRs** — use sub-letters (FR-007a, FR-007b) when extending an existing FR's domain; increment number for a new domain
6. **Update Out of Scope** — if adding write/mutate capability to a "view-only" spec, carve out the exception
7. **Update checklist** — bump story count, FR count, and notes
8. **Verify** — read the final spec and confirm no duplicate US numbers or stale references

## Pitfalls

- **Duplicate US numbers** — most common error. After inserting US5, all subsequent labels must shift (old US5→US6, etc.). Double-check with `grep "^### US" spec.md | sort -t' ' -k2 -n`.
- **Out of scope drift** — if adding mutations to a view-only spec, explicitly update the "Out of Scope" section to carve out the exception (e.g., "except updating vehicle unit delivery status").
- **Checklist staleness** — story count and FR count in the checklist must match the final spec. Notes section should reflect scope changes.
- **Enum values** — always verify enum values from the live database, never from memory. Run:
  ```sql
  SELECT enumlabel FROM pg_enum e
    JOIN pg_type t ON t.oid = e.enumtypid
    WHERE t.typname = '<enum_type>'
    ORDER BY e.enumsortorder;
  ```

## Example

User: "add a user story: as an admin I want to update vehicle delivery status"

Applied:
- Inserted US5 (P1) between existing US4 and US5
- Renumbered: old US5→US6, US6→US7, … US12→US13 (total 13)
- Added FR-007a (stock summary), FR-007b (status update with validation), FR-007c (customer assignment)
- Updated Out of Scope: "except updating vehicle unit delivery status and customer assignment"
- Updated checklist: "13 user stories", "19 FRs", noted scope exception

## Related

- `speckit-specify` — initial spec creation
- `speckit-clarify` — for underspecified areas

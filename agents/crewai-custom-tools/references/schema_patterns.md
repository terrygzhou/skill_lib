# JSON Schema Patterns for Pipeline Artifacts

## PRD Schema (`prd.json`)
- Required: `title`, `user_stories`, `non_functional_requirements`, `priority`
- User stories: `id`, `title`, `acceptance_criteria[]`, `priority` (P0-P3)
- Non-functional: `category`, `requirement`, `metric`

## Tech Specs Schema (`tech_specs.json`)
- Required: `data_models`, `api_contracts`, `technology_choices`
- Data models: `name`, `fields[]` (name, type, required, description)
- API contracts: `endpoint`, `method`, `request_schema`, `response_schema`, `description`
- Tech choices: `category`, `technology`, `version`, `rationale`, `alternatives[]`

## UX Flows Schema (`ux_flows.json`)
- Required: `flows[]`
- Each flow: `name`, `steps[]` (step_number, action, ui_component, data_binding, validation, navigation)

## Acceptance Criteria Schema (`acceptance_criteria.json`)
- Required: `criteria[]`
- Each criterion: `id`, `description`, `test_type`, `test_case`, `expected_result`, `priority`

## Extending Schemas
Copy any schema, update `title`, `required` fields, and `properties`. Place in `crews/schemas/`. The validator auto-discovers `.json` files on init.

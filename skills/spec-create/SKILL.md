---
name: spec-create
description: Create a feature specification with requirements and acceptance criteria. Use when the user wants to define what a feature should do — write a spec, capture requirements, or describe acceptance criteria — before planning or implementing. Drives the spec-coding MCP server's spec_create / spec_add_requirement / spec_update tools.
---

# Spec Creation

This skill creates a structured feature specification and captures its requirements with acceptance criteria. It uses the `spec-coding` MCP server.

## Prerequisites

Point the server at the right project (only if not already done in the session):

- `spec_set_project(path)` or `spec_init(path)`, or set `SPECS_DIR`.

## Steps

### 1. Create the feature

```
spec_create(feature_id="001-user-auth", title="User Authentication",
            description="Secure login/logout with session management",
            tech_stack=["Python","FastAPI","JWT"], constraints=["GDPR","2FA"])
```

- `feature_id` must be unique — the call **fails if it already exists**. Pick a stable, sortable ID.
- Valid `tech_stack` / `constraints` are free-form string lists.

### 2. Add requirements

Each requirement needs an `id`, `title`, `description`, and at least one acceptance criterion.

```
spec_add_requirement(feature_id="001-user-auth", req_id="REQ-001", title="Login",
            description="Users log in with email + password",
            priority="high", category="functional",
            acceptance_criteria=["Invalid credentials show an error","Session persists 24h"])
```

- `priority` ∈ low / medium / high / critical
- `category` ∈ functional / non-functional
- Add one requirement per distinct piece of behavior. Aim for testable acceptance criteria.

### 3. (Optional) Refine

```
spec_update(feature_id="001-user-auth", description="Updated description")
```

`spec_update` only accepts these fields: `title`, `description`, `tech_stack`, `constraints`. Status is managed via `spec_set_status`, not here.

## How to use this skill

1. Read the feature from the user's request (or context).
2. Propose a `feature_id` and the requirement breakdown; confirm with the user if it's ambiguous.
3. Create the feature, then add each requirement.
4. Summarize the resulting spec back to the user and suggest moving to the `spec-plan` skill.

## Reference

Full tool reference: [README.md](../../README.md).
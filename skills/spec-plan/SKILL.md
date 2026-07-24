---
name: spec-plan
description: Generate an implementation plan for a feature — overview, architecture, components, and risks. Use when the user has a spec and wants to plan how to build it, design the architecture, or identify risks before writing tasks. Drives the spec-coding MCP server's spec_plan / spec_get_plan tools.
---

# Spec Planning

This skill takes an existing feature specification and produces an implementation plan. It uses the `spec-coding` MCP server.

## Prerequisites

- A feature must already exist (use the `spec-create` skill first, or `spec_get` to confirm).
- The project must be targeted (`spec_set_project` / `spec_init` / `SPECS_DIR`).

## Steps

### 1. (Optional) Read the spec

```
spec_get(feature_id="001-user-auth")
```

Confirm the requirements before planning, so the plan actually addresses them.

### 2. Create the plan

```
spec_plan(feature_id="001-user-auth",
          overview="JWT auth via FastAPI with short-lived tokens",
          architecture="Gateway -> Auth Service -> User DB",
          components=[
            {"name":"Auth Service","purpose":"validate credentials, issue tokens","files":["auth/service.py"]},
            {"name":"Session Manager","purpose":"track active sessions","files":["auth/session.py"]}
          ],
          risks=[
            {"risk":"Token theft","likelihood":"Medium","impact":"High","mitigation":"Short-lived tokens + refresh rotation"}
          ])
```

- `components[].files` should be the actual paths you expect to create — they become the anchor for tasks later.
- `risks` should call out likelihood (Low/Medium/High) and impact (Low/Medium/High) plus a concrete mitigation.

### 3. (Optional) Retrieve later

```
spec_get_plan(feature_id="001-user-auth")
```

## Re-planning

`spec_plan` **replaces** the existing plan if one exists. Use this deliberately when the design changes; otherwise you'll discard the prior plan.

## How to use this skill

1. Read the spec's requirements (from the user or `spec_get`).
2. Sketch overview / architecture / components / risks; confirm the risky assumptions with the user.
3. Call `spec_plan`.
4. Summarize and suggest moving to the `spec-tasks` skill to break the plan into tasks.

## Reference

Full tool reference: [README.md](../../README.md).
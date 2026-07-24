---
name: spec-workflow
description: Run a spec-driven coding workflow for a feature — Spec, Plan, Tasks, Review, Complete. Use when the user wants to design or plan a feature before implementing it, asks for "spec-driven development", or wants to break work into structured specs and tasks. Bundles the spec-coding MCP server's spec_* tools.
---

# Spec-Driven Coding Workflow

This skill orchestrates the `spec-coding` MCP server tools to take a feature from idea to archived completion. The tools persist everything as JSON under a `specs/` directory in the current project.

## Target the project (once per project)

If the server isn't already pointed at the right project, set it explicitly:

- `spec_set_project(path)` → point at a project's `specs/` directory (created if missing), **or**
- `spec_init(path)` → initialize the structure (optionally with `path`), **or**
- set the `SPECS_DIR` env var before launching.

If unsure, call `spec_init` first; if a `specs/` dir already exists it's a no-op that re-creates templates.

## The five stages

### 1. Create the specification — `spec_create`
Create the feature, then add requirements with acceptance criteria.

```
spec_create(feature_id="001-user-auth", title="User Authentication",
            description="Secure login/logout with session management",
            tech_stack=["Python","FastAPI","JWT"], constraints=["GDPR","2FA"])
spec_add_requirement(feature_id="001-user-auth", req_id="REQ-001", title="Login",
            description="Users log in with email + password", priority="high",
            category="functional",
            acceptance_criteria=["Invalid credentials show an error","Session persists 24h"])
```
`spec_create` **fails if the ID already exists** — use `spec_update` to modify, or `spec_delete` (draft/planning only) to remove first. `priority` ∈ low/medium/high/critical; `category` ∈ functional/non-functional.

### 2. Plan the implementation — `spec_plan`
```
spec_plan(feature_id="001-user-auth", overview="JWT auth via FastAPI",
          architecture="Gateway -> Auth Service -> User DB",
          components=[{"name":"Auth Service","purpose":"auth logic","files":["auth/service.py"]}],
          risks=[{"risk":"Token theft","likelihood":"Medium","impact":"High","mitigation":"Short-lived tokens + refresh"}])
```

### 3. Break into tasks — `spec_tasks`
```
spec_tasks(feature_id="001-user-auth", tasks=[
  {"id":"TASK-001","title":"Create auth module","dependencies":[]},
  {"id":"TASK-002","title":"Implement login endpoint","dependencies":["TASK-001"]},
])
```
If tasks already exist with progress (in_progress/completed/blocked), this is **refused** unless you pass `overwrite=True`. Progress for matching task IDs is preserved even when replacing.

### 4. Track progress — `spec_update_task`
```
spec_update_task(feature_id="001-user-auth", task_id="TASK-001", status="in_progress")
spec_update_task(feature_id="001-user-auth", task_id="TASK-001", status="completed")
```
`status` ∈ pending/in_progress/completed/blocked. When all tasks complete, the feature auto-moves to `review` status.

### 5. Review and complete — `spec_review` then `spec_complete`
```
spec_review(feature_id="001-user-auth", approved=true,
            feedback=["Clean implementation"], issues=[], recommendations=["Add rate limiting"])
spec_complete(feature_id="001-user-auth")
```
`spec_review` records the review and sets status to `review` but does **not** archive. `spec_complete` moves the feature into `specs/completed/`.

## How to use this skill

1. Ask the user for the feature they want to build (or read it from context).
2. Run the stages in order. After each tool call, read its output back to the user concisely.
3. Use `spec_list` / `spec_current` / `spec_get` to orient if the user is resuming work.
4. Don't skip stages, but you can re-run a later stage (e.g. re-plan with `spec_plan`, which replaces the plan).

## Reference

For the complete tool list and parameter details, see the project [README.md](../../README.md).

## Output formats

Every tool accepts a `format` argument: `"toon"` (default, ~50% fewer tokens) or `"json"`. Use `"json"` when you need to parse the output programmatically.
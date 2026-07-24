---
name: spec-review
description: Review a finished feature and archive it as complete. Use when the user wants to review completed work, capture approval/feedback/issues, or mark a feature done and archive it. Drives the spec-coding MCP server's spec_review / spec_get_review / spec_complete tools.
---

# Spec Review & Completion

This skill reviews a feature whose tasks are done and then archives it as complete. It uses the `spec-coding` MCP server.

## Prerequisites

- The feature's tasks are all `completed` (status auto-advances to `review`); otherwise set it manually with `spec_set_status` (any status except `completed`).
- The project is targeted (`spec_set_project` / `spec_init` / `SPECS_DIR`).

## Steps

### 1. (Optional) Gather context

```
spec_get(feature_id="001-user-auth")
spec_get_tasks(feature_id="001-user-auth")
spec_get_plan(feature_id="001-user-auth")
```

Read what was specified, planned, and done before reviewing.

### 2. Record the review

```
spec_review(feature_id="001-user-auth", approved=true,
            feedback=["Clean implementation","Good test coverage"],
            issues=[],
            recommendations=["Add rate limiting before public release"])
```

- `approved` is a boolean.
- `spec_review` sets the feature status to `review` but **does not archive** — it records the review for later retrieval via `spec_get_review`.

### 3. Archive as complete

```
spec_complete(feature_id="001-user-auth")
```

This moves the feature directory into `specs/completed/`. Once archived, treat the feature as historical — `spec_complete` is the only intended way to reach `completed` (do **not** use `spec_set_status` with `completed`).

## How to use this skill

1. Confirm all tasks are complete (`spec_get_tasks`).
2. Summarize the work vs. the spec/plan; surface any issues or gaps.
3. Get the user's approval decision and any feedback/recommendations.
4. Call `spec_review`, then `spec_complete`.
5. Summarize what was archived and the recommendation follow-ups.

## Reference

Full tool reference: [README.md](../../README.md).
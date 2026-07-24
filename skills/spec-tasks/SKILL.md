---
name: spec-tasks
description: Break a feature plan into a task list and track task progress to completion. Use when the user wants to turn a plan into actionable tasks, start/finish tasks, or track what's left to do. Drives the spec-coding MCP server's spec_tasks / spec_update_task / spec_get_tasks / spec_add_task tools.
---

# Spec Tasks

This skill turns an implementation plan into a tracked task list and drives tasks through to completion. It uses the `spec-coding` MCP server.

## Prerequisites

- A feature with a plan exists (see `spec-create` then `spec-plan`).
- The project is targeted (`spec_set_project` / `spec_init` / `SPECS_DIR`).

## Steps

### 1. Create the task list

```
spec_tasks(feature_id="001-user-auth", tasks=[
  {"id":"TASK-001","title":"Create auth module","dependencies":[]},
  {"id":"TASK-002","title":"Implement login endpoint","dependencies":["TASK-001"]},
  {"id":"TASK-003","title":"Add session management","dependencies":["TASK-001"]}
])
```

**Progress guard:** if tasks already exist and any are in_progress / completed / blocked, the call is **refused** unless you pass `overwrite=True`. Even with `overwrite=True`, progress for matching task IDs is preserved — only new/changed tasks reset. This prevents accidentally wiping tracked work.

### 2. Track progress

```
spec_update_task(feature_id="001-user-auth", task_id="TASK-001", status="in_progress")
spec_update_task(feature_id="001-user-auth", task_id="TASK-001", status="completed")
```

- `status` ∈ pending / in_progress / completed / blocked
- When **all** tasks are `completed`, the feature auto-advances to `review` status.

### 3. Inspect

```
spec_get_tasks(feature_id="001-user-auth")
```

### 4. Add tasks later

```
spec_add_task(feature_id="001-user-auth", task_id="TASK-004", title="Add rate limiting", dependencies=["TASK-002"])
```

Use this for tasks discovered mid-implementation rather than rebuilding the whole list.

## How to use this skill

1. Read the plan's components (from `spec_get_plan` or the user).
2. Propose one task per unit of work; order by dependencies. Confirm with the user if the breakdown is ambiguous.
3. Create the list, then update task statuses as work proceeds.
4. When all tasks complete, suggest the `spec-review` skill.

## Reference

Full tool reference: [README.md](../../README.md).
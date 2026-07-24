"""MCP Server for spec-driven coding - FastMCP implementation."""

import json
import os
from pathlib import Path
from typing import Annotated
from fastmcp import FastMCP

from .storage import (
    SpecStorage,
    SETTABLE_FEATURE_STATUSES,
    VALID_FEATURE_STATUSES,
)
from .compression import encode_compact, estimate_token_savings

# Initialize FastMCP server
mcp = FastMCP("spec-coding-mcp")

# --- Project targeting ----------------------------------------------------
# The specs directory is resolved from (highest precedence first):
#   1. a path set at runtime via spec_set_project / spec_init(path=...)
#   2. the SPECS_DIR environment variable
#   3. "specs" (relative to the server's working directory)
_specs_dir: str = os.environ.get("SPECS_DIR", "specs")


def get_specs_dir() -> str:
    """Return the currently active specs directory."""
    return _specs_dir


def set_specs_dir(path: str) -> str:
    """Set the specs directory for the rest of this session. Resolves to an
    absolute path so subsequent calls don't depend on the server's CWD."""
    global _specs_dir
    _specs_dir = str(Path(path).expanduser().resolve())
    return _specs_dir


def get_storage() -> SpecStorage:
    """Return a storage instance bound to the current specs directory.

    SpecStorage holds only paths (no cached state), so a fresh instance per call
    is cheap and picks up any spec_set_project change immediately — avoiding the
    stale-singleton problem where the first call locked the path forever.
    """
    return SpecStorage(get_specs_dir())


# Output-format helper. Tools pass the format string straight through; this is
# the single place that decides TOON vs JSON, so behavior can't drift per-tool.
Format = Annotated[str, "Output format: 'toon' (compressed, ~50% fewer tokens) or 'json' (standard JSON)"]


def format_output(data: dict, fmt: str = "toon") -> str:
    """Format tool output. 'json' returns indented JSON; anything else returns
    compressed TOON. Keeping the switch in one place prevents per-tool drift."""
    if fmt == "json":
        return json.dumps(data, indent=2)
    return encode_compact(data)


# ============================================================================
# PROJECT TOOLS
# ============================================================================

@mcp.tool
def spec_set_project(
    path: Annotated[str, "Path to the project's specs directory (will be created if missing)"],
    format: Format = "toon"
) -> str:
    """Set the project directory this server operates on.

    By default the server writes to ./specs (or $SPECS_DIR). Use this to point
    it at a specific repo's specs directory from within a session. The path is
    resolved to an absolute path and used for all subsequent calls.
    """
    resolved = set_specs_dir(path)
    store = get_storage()
    if not store.base_path.exists():
        store.init_structure()
    return format_output({
        "success": True,
        "specs_dir": resolved,
        "message": f"Now operating on specs in {resolved}",
    }, format)


@mcp.tool
def spec_init(
    project_name: Annotated[str, "Name of the project"] = "",
    description: Annotated[str, "Brief description of the project"] = "",
    path: Annotated[str, "Optional path for the specs directory; switches the active project"] = "",
    format: Format = "toon"
) -> str:
    """Initialize a new spec-driven coding project. Creates the specs directory structure with templates.

    Pass `path` to target a specific project directory (created if missing);
    otherwise initializes the current project's specs directory.

    Output uses TOON format by default for 30-60% token reduction.
    """
    if path:
        set_specs_dir(path)
    store = get_storage()
    result = store.init_structure()

    if project_name:
        project_file = store.base_path / "project.json"
        if project_file.exists():
            data = json.loads(project_file.read_text(encoding="utf-8"))
            data["name"] = project_name
            data["description"] = description
            project_file.write_text(json.dumps(data, indent=2))

    return format_output({
        "success": True,
        "message": "Spec-driven coding project initialized",
        "specs_dir": str(store.base_path),
        "structure": result,
    }, format)


@mcp.tool
def spec_list(
    format: Format = "toon"
) -> str:
    """List all features in the project, showing their status and progress.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    features = store.list_features()
    return format_output({
        "success": True,
        "count": len(features),
        "features": features
    }, format)


@mcp.tool
def spec_current(
    format: Format = "toon"
) -> str:
    """Get the currently active feature (most recently updated).

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    feature = store.get_current_feature()

    if feature is None:
        return format_output({
            "success": False,
            "error": "No active features found"
        }, format)

    return format_output({
        "success": True,
        "feature": feature
    }, format)


# ============================================================================
# FEATURE MANAGEMENT TOOLS
# ============================================================================

@mcp.tool
def spec_create(
    feature_id: Annotated[str, "Unique identifier for the feature (e.g., '001-user-auth', '002-dashboard')"],
    title: Annotated[str, "Clear, concise title for the feature"],
    description: Annotated[str, "Detailed description of what the feature should accomplish"],
    tech_stack: Annotated[list[str], "Technologies to use for this feature"] = None,
    constraints: Annotated[list[str], "Technical or business constraints"] = None,
    format: Format = "toon"
) -> str:
    """Create a new feature specification. This is the starting point for spec-driven development.

    Fails if a feature with this ID already exists (use spec_update to modify, or
    spec_delete to remove a draft/planning feature first).

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.create_feature(
        feature_id=feature_id,
        title=title,
        description=description,
        tech_stack=tech_stack or [],
        constraints=constraints or []
    )
    if result.get("success"):
        result["message"] = f"Feature '{feature_id}' created"
    return format_output(result, format)


@mcp.tool
def spec_get(
    feature_id: Annotated[str, "ID of the feature to retrieve"],
    format: Format = "toon"
) -> str:
    """Get complete details of a feature including spec, plan, tasks, and review.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return format_output({
            "success": False,
            "error": f"Feature '{feature_id}' not found"
        }, format)

    return format_output({
        "success": True,
        "feature": feature
    }, format)


@mcp.tool
def spec_update(
    feature_id: Annotated[str, "ID of the feature to update"],
    updates: Annotated[dict, "Fields to update. Allowed: title, description, tech_stack, constraints (status is set via spec_set_status)"],
    format: Format = "toon"
) -> str:
    """Update allowed fields in a feature specification.

    Only title, description, tech_stack, and constraints may be changed here;
    other keys are ignored to prevent corrupting id/created_at/status. Use
    spec_set_status to change status.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    success = store.update_spec(feature_id, updates)
    return format_output({
        "success": success,
        "message": f"Feature '{feature_id}' updated" if success else "Update failed (feature not found)"
    }, format)


@mcp.tool
def spec_delete(
    feature_id: Annotated[str, "ID of the feature to delete"],
    format: Format = "toon"
) -> str:
    """Delete a feature (only allowed for draft/planning status).

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.delete_feature(feature_id)
    return format_output(result, format)


# ============================================================================
# REQUIREMENT TOOLS
# ============================================================================

@mcp.tool
def spec_add_requirement(
    feature_id: Annotated[str, "ID of the feature"],
    req_id: Annotated[str, "Requirement ID (e.g., 'REQ-001')"],
    title: Annotated[str, "Title of the requirement"],
    description: Annotated[str, "Detailed requirement description"],
    priority: Annotated[str, "Priority level: 'low', 'medium', 'high', or 'critical'"] = "medium",
    category: Annotated[str, "Requirement category: 'functional' or 'non-functional'"] = "functional",
    acceptance_criteria: Annotated[list[str], "List of acceptance criteria"] = None,
    format: Format = "toon"
) -> str:
    """Add a requirement to a feature specification with acceptance criteria.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.add_requirement(
        feature_id=feature_id,
        req_id=req_id,
        title=title,
        description=description,
        priority=priority,
        category=category,
        acceptance_criteria=acceptance_criteria or []
    )
    return format_output(result, format)


@mcp.tool
def spec_update_requirement(
    feature_id: Annotated[str, "ID of the feature"],
    req_id: Annotated[str, "ID of the requirement to update"],
    updates: Annotated[dict, "Fields to update (title, description, priority, category)"],
    format: Format = "toon"
) -> str:
    """Update a specific requirement in a feature.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.update_requirement(
        feature_id=feature_id,
        req_id=req_id,
        updates=updates
    )
    return format_output(result, format)


# ============================================================================
# PLANNING TOOLS
# ============================================================================

@mcp.tool
def spec_plan(
    feature_id: Annotated[str, "ID of the feature"],
    overview: Annotated[str, "High-level overview of the implementation approach"],
    architecture: Annotated[str, "Architecture description or diagram"] = "",
    components: Annotated[list[dict], "List of components to implement"] = None,
    dependencies: Annotated[list[str], "External dependencies needed"] = None,
    risks: Annotated[list[dict], "Risks and mitigations"] = None,
    estimated_effort: Annotated[str, "Estimated effort (e.g., '2 days', '1 week')"] = "",
    format: Format = "toon"
) -> str:
    """Create an implementation plan for a feature with architecture and components.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.create_plan(
        feature_id=feature_id,
        overview=overview,
        architecture=architecture,
        components=components or [],
        dependencies=dependencies or [],
        risks=risks or [],
        estimated_effort=estimated_effort
    )
    return format_output(result, format)


@mcp.tool
def spec_get_plan(
    feature_id: Annotated[str, "ID of the feature"],
    format: Format = "toon"
) -> str:
    """Get the implementation plan for a feature.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    plan = store.get_plan(feature_id)

    if plan is None:
        return format_output({
            "success": False,
            "error": f"No plan found for feature '{feature_id}'"
        }, format)

    return format_output({
        "success": True,
        "plan": plan
    }, format)


# ============================================================================
# TASK TOOLS
# ============================================================================

@mcp.tool
def spec_tasks(
    feature_id: Annotated[str, "ID of the feature"],
    tasks: Annotated[list[dict], "List of tasks to create"],
    overwrite: Annotated[bool, "If tasks already exist with progress, must be True to replace them (otherwise refused to prevent data loss)"] = False,
    format: Format = "toon"
) -> str:
    """Create a task list for implementing a feature. Breaks down the plan into actionable tasks.

    If tasks already exist and some are in_progress/completed/blocked, this is
    refused unless overwrite=True (to avoid discarding progress). Existing task
    progress for matching task IDs is preserved even when replacing.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.create_tasks(
        feature_id=feature_id,
        tasks=tasks,
        overwrite=overwrite,
    )
    return format_output(result, format)


@mcp.tool
def spec_get_tasks(
    feature_id: Annotated[str, "ID of the feature"],
    format: Format = "toon"
) -> str:
    """Get all tasks for a feature with their current status.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    tasks = store.get_tasks(feature_id)

    if tasks is None:
        return format_output({
            "success": False,
            "error": f"No tasks found for feature '{feature_id}'"
        }, format)

    return format_output({
        "success": True,
        "tasks": tasks
    }, format)


@mcp.tool
def spec_update_task(
    feature_id: Annotated[str, "ID of the feature"],
    task_id: Annotated[str, "ID of the task to update"],
    status: Annotated[str, "New status: 'pending', 'in_progress', 'completed', or 'blocked'"],
    notes: Annotated[str, "Optional notes to add"] = None,
    format: Format = "toon"
) -> str:
    """Update a task's status (pending, in_progress, completed, blocked).

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.update_task_status(
        feature_id=feature_id,
        task_id=task_id,
        status=status,
        notes=notes
    )
    return format_output(result, format)


@mcp.tool
def spec_add_task(
    feature_id: Annotated[str, "ID of the feature"],
    title: Annotated[str, "Task title"],
    description: Annotated[str, "What needs to be done"] = "",
    dependencies: Annotated[list[str], "IDs of prerequisite tasks"] = None,
    notes: Annotated[str, "Additional notes"] = "",
    format: Format = "toon"
) -> str:
    """Add a new task to a feature.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.add_task(
        feature_id=feature_id,
        title=title,
        description=description,
        dependencies=dependencies or [],
        notes=notes
    )
    return format_output(result, format)


# ============================================================================
# REVIEW TOOLS
# ============================================================================

@mcp.tool
def spec_review(
    feature_id: Annotated[str, "ID of the feature"],
    approved: Annotated[bool, "Whether the implementation is approved"],
    feedback: Annotated[list[str], "General feedback"] = None,
    issues: Annotated[list[str], "Issues found during review"] = None,
    recommendations: Annotated[list[str], "Recommendations for improvement"] = None,
    format: Format = "toon"
) -> str:
    """Create a review for a completed feature with approval status.

    Recording an approved review sets the feature status to 'review' but does
    NOT archive it; call spec_complete to move it to completed.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.create_review(
        feature_id=feature_id,
        approved=approved,
        feedback=feedback or [],
        issues=issues or [],
        recommendations=recommendations or []
    )
    return format_output(result, format)


@mcp.tool
def spec_get_review(
    feature_id: Annotated[str, "ID of the feature"],
    format: Format = "toon"
) -> str:
    """Get the review for a feature.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    review = store.get_review(feature_id)

    if review is None:
        return format_output({
            "success": False,
            "error": f"No review found for feature '{feature_id}'"
        }, format)

    return format_output({
        "success": True,
        "review": review
    }, format)


# ============================================================================
# STATUS TOOLS
# ============================================================================

@mcp.tool
def spec_set_status(
    feature_id: Annotated[str, "ID of the feature"],
    status: Annotated[str, "New status: 'draft', 'planning', 'ready', 'in_progress', or 'review' (use spec_complete for 'completed')"],
    format: Format = "toon"
) -> str:
    """Set the status of a feature (draft, planning, ready, in_progress, review).

    'completed' is not allowed here — use spec_complete to archive a feature.

    Output uses TOON format by default for 30-60% token reduction.
    """
    if status not in SETTABLE_FEATURE_STATUSES:
        return format_output({
            "success": False,
            "error": f"Invalid status {status!r}; valid: {sorted(SETTABLE_FEATURE_STATUSES)} "
                     f"(use spec_complete to complete a feature)"
        }, format)

    store = get_storage()
    success = store.update_spec_status(feature_id, status)
    return format_output({
        "success": success,
        "message": f"Feature status set to '{status}'" if success else "Status update failed (feature not found)"
    }, format)


@mcp.tool
def spec_complete(
    feature_id: Annotated[str, "ID of the feature"],
    format: Format = "toon"
) -> str:
    """Mark a feature as complete and move it to completed.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.complete_feature(feature_id)
    return format_output(result, format)


# ============================================================================
# IMPORT/EXPORT TOOLS
# ============================================================================

@mcp.tool
def spec_export(
    feature_id: Annotated[str, "ID of the feature to export"]
) -> str:
    """Export a feature as JSON for sharing or backup. Always returns JSON format for portability."""
    store = get_storage()
    exported = store.export_feature(feature_id)

    if exported is None:
        return json.dumps({
            "success": False,
            "error": f"Feature '{feature_id}' not found"
        }, indent=2)

    return exported


@mcp.tool
def spec_import(
    feature_data: Annotated[str, "JSON string of the feature data to import"],
    overwrite: Annotated[bool, "If a feature with this ID already exists, must be True to replace it"] = False,
    format: Format = "toon"
) -> str:
    """Import a feature from JSON.

    Fails if a feature with the same ID already exists unless overwrite=True.

    Output uses TOON format by default for 30-60% token reduction.
    """
    store = get_storage()
    result = store.import_feature(feature_data, overwrite=overwrite)
    return format_output(result, format)


# ============================================================================
# TOKEN ANALYSIS TOOL
# ============================================================================

@mcp.tool
def spec_analyze(
    feature_id: Annotated[str, "ID of the feature to analyze"]
) -> str:
    """Analyze token savings between TOON and JSON formats for a feature.

    Note: token counts are estimated using a ~4 chars/token heuristic, not a real
    tokenizer; treat them as indicative, not exact.
    """
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return json.dumps({
            "success": False,
            "error": f"Feature '{feature_id}' not found"
        }, indent=2)

    json_str = json.dumps(feature, indent=2)
    toon_str = encode_compact(feature)
    savings = estimate_token_savings(json_str, toon_str)

    return json.dumps({
        "success": True,
        "feature_id": feature_id,
        "json_chars": savings["json_chars"],
        "toon_chars": savings["toon_chars"],
        "char_savings": savings["char_savings"],
        "estimated_json_tokens": savings["estimated_json_tokens"],
        "estimated_toon_tokens": savings["estimated_toon_tokens"],
        "token_savings": savings["token_savings"],
        "percent_reduction": savings["percent_reduction"],
        "note": "Token counts estimated via ~4 chars/token heuristic (not a real tokenizer). "
                "TOON reduces character count substantially; real tokenizer savings vary."
    }, indent=2)


# ============================================================================
# RESOURCES
# Resources return standard JSON (they are structured data, not chat output),
# so they intentionally do not use the TOON compression used by tools.
# ============================================================================

@mcp.resource("spec://features/{feature_id}/spec")
def get_feature_spec(feature_id: str) -> str:
    """Get the specification for a feature (JSON)."""
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return json.dumps({"error": f"Feature '{feature_id}' not found"}, indent=2)

    return json.dumps(feature.get("spec", {}), indent=2)


@mcp.resource("spec://features/{feature_id}/plan")
def get_feature_plan(feature_id: str) -> str:
    """Get the implementation plan for a feature (JSON)."""
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return json.dumps({"error": f"Feature '{feature_id}' not found"}, indent=2)

    return json.dumps(feature.get("plan", {}), indent=2)


@mcp.resource("spec://features/{feature_id}/tasks")
def get_feature_tasks(feature_id: str) -> str:
    """Get the task list for a feature (JSON)."""
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return json.dumps({"error": f"Feature '{feature_id}' not found"}, indent=2)

    return json.dumps(feature.get("tasks", {}), indent=2)


# ============================================================================
# PROMPTS
# ============================================================================

@mcp.prompt
def spec_workflow_start() -> str:
    """Start a new spec-driven development workflow. Use this to define a new feature with requirements."""
    store = get_storage()

    if not store.base_path.exists():
        return """# Spec-Driven Development Workflow

This MCP server provides tools for structured, specification-driven development.

## Getting Started

1. **Target the right project** (optional): `spec_set_project(path)` to point at your repo's specs directory, or set the `SPECS_DIR` env var.
2. **Initialize the project**: `spec_init`
3. **Create a feature specification**: `spec_create` (feature_id, title, description)
4. **Add requirements**: `spec_add_requirement` for each requirement with acceptance criteria
5. **Create implementation plan**: `spec_plan` (architecture, components, risks)
6. **Break into tasks**: `spec_tasks` (refused if it would discard progress; pass overwrite=True to replace)
7. **Track progress**: `spec_update_task` (pending → in_progress → completed/blocked)
8. **Review and complete**: `spec_review` then `spec_complete` to archive

## Available Tools

| Tool | Purpose |
|------|---------|
| spec_set_project | Point the server at a project's specs directory |
| spec_init | Initialize project structure |
| spec_list | List all features |
| spec_current | Get most recently updated feature |
| spec_create | Create new feature spec (fails if ID exists) |
| spec_get | Get feature details |
| spec_update | Update feature fields (title/description/tech_stack/constraints) |
| spec_add_requirement | Add requirement with criteria |
| spec_plan | Create implementation plan |
| spec_tasks | Create task list (guards against wiping progress) |
| spec_update_task | Update task status |
| spec_review | Create review (status → review) |
| spec_complete | Archive completed feature |

Start by targeting a project and creating your first feature specification.
"""

    return """# Spec-Driven Development Workflow

Project is initialized. Ready to create specifications.

## Next Steps

1. Create a feature specification using `spec_create`
2. Add requirements using `spec_add_requirement`
3. Plan the implementation using `spec_plan`
4. Break into tasks using `spec_tasks`
5. Track progress and complete

Current features: Use `spec_list` to see all features.
"""


@mcp.prompt
def spec_create_from_idea(idea: str) -> str:
    """Create a complete feature specification from a high-level idea or description."""
    return f"""# Creating Feature Specification from Idea

## Original Idea
{idea}

## Instructions

Based on the idea above, help create a complete feature specification:

1. **Generate a feature_id**: Create a unique, descriptive ID (e.g., "001-user-auth", "002-dashboard")

2. **Create the specification**:
   ```
   Use spec_create with:
   - feature_id: [generated ID]
   - title: [concise title extracted from idea]
   - description: [detailed description expanding the idea]
   - tech_stack: [suggested technologies]
   - constraints: [any constraints or limitations]
   ```

3. **Add requirements**:
   For each distinct requirement, use `spec_add_requirement` with:
   - req_id: REQ-001, REQ-002, etc.
   - title: Clear requirement name
   - description: Detailed explanation
   - priority: low/medium/high/critical
   - category: functional/non-functional
   - acceptance_criteria: Testable criteria

4. **Ensure completeness**:
   - All user stories are captured
   - Edge cases are considered
   - Non-functional requirements (performance, security) included
   - Dependencies identified

Proceed to create the specification now.
"""


@mcp.prompt
def spec_plan_feature(feature_id: str) -> str:
    """Generate an implementation plan for a feature based on its requirements."""
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return f"Feature '{feature_id}' not found. Use spec_create first."

    spec = feature.get("spec", {})
    return f"""# Implementation Planning

## Feature: {spec.get('title', feature_id)}

### Current Requirements
{json.dumps(spec.get('requirements', []), indent=2)}

### Planning Instructions

Create a comprehensive implementation plan using `spec_plan`:

1. **Architecture Overview**:
   - Define the overall approach
   - Identify key patterns and principles
   - Consider scalability and maintainability

2. **Components to Build**:
   For each component specify:
   - name: Component identifier
   - purpose: What it does
   - files: Files to create/modify
   - dependencies: Other components or external libs

3. **Dependencies**:
   - External packages needed
   - Internal dependencies
   - Infrastructure requirements

4. **Risks & Mitigations**:
   Identify potential risks with:
   - risk: Description
   - likelihood: Low/Medium/High
   - impact: Low/Medium/High
   - mitigation: How to address it

5. **Effort Estimation**:
   - Provide realistic time estimate
   - Consider complexity and unknowns

Use `spec_plan` to save the plan, then proceed to task breakdown.
"""


@mcp.prompt
def spec_breakdown_tasks(feature_id: str) -> str:
    """Break down a feature plan into actionable implementation tasks."""
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return f"Feature '{feature_id}' not found."

    plan = feature.get("plan", {})
    spec = feature.get("spec", {})

    return f"""# Task Breakdown

## Feature: {spec.get('title', feature_id)}

### Plan Overview
{plan.get('overview', 'No plan yet')}

### Components to Implement
{json.dumps(plan.get('components', []), indent=2)}

### Task Creation Instructions

Break down the implementation into actionable tasks using `spec_tasks`:

1. **Order tasks logically**:
   - Start with foundational work
   - Progress through components
   - End with testing and integration

2. **For each task, specify**:
   - id: TASK-001, TASK-002, etc.
   - title: Clear, action-oriented title
   - description: What needs to be done
   - dependencies: Prerequisite task IDs
   - notes: Implementation hints

3. **Task granularity**:
   - Each task should be completable in one session
   - Clear acceptance criteria
   - Measurable progress

4. **Example task structure**:
   ```json
   {{
     "id": "TASK-001",
     "title": "Set up project structure",
     "description": "Initialize directories and base configuration",
     "dependencies": [],
     "notes": "Follow existing patterns"
   }}
   ```

Note: if tasks already exist with progress, `spec_tasks` will refuse unless you
pass `overwrite=True`. Existing progress for matching task IDs is preserved.

Create tasks now using `spec_tasks`, then use `spec_update_task` to track progress.
"""


@mcp.prompt
def spec_review_checklist(feature_id: str) -> str:
    """Generate a review checklist for evaluating implementation quality."""
    store = get_storage()
    feature = store.get_feature(feature_id)

    if feature is None:
        return f"Feature '{feature_id}' not found."

    spec = feature.get("spec", {})
    tasks_data = feature.get("tasks", {})
    tasks = tasks_data.get("tasks", [])

    return f"""# Review Checklist

## Feature: {spec.get('title', feature_id)}

### Task Completion Status
{json.dumps(tasks_data.get('summary', {{}}), indent=2)}

### Requirements Check
{json.dumps(spec.get('requirements', []), indent=2)}

### Review Instructions

Perform a thorough review before completing the feature:

1. **Requirements Verification**:
   - All requirements implemented?
   - Acceptance criteria met?
   - Edge cases handled?

2. **Code Quality**:
   - Clean, readable code?
   - Proper error handling?
   - Security considerations addressed?

3. **Testing**:
   - Unit tests written?
   - Integration tests passing?
   - Manual testing completed?

4. **Documentation**:
   - Code comments where needed?
   - API documentation updated?
   - README updated?

5. **Performance**:
   - No obvious bottlenecks?
   - Resources used efficiently?

Use `spec_review` to record the review outcome (this sets status to 'review' but
does NOT archive), then `spec_complete` to archive the feature if approved:
```
spec_review(
  feature_id="{feature_id}",
  approved=true/false,
  feedback=["..."],
  issues=["..."],
  recommendations=["..."]
)
```
"""


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Entry point for the server."""
    mcp.run()


if __name__ == "__main__":
    main()
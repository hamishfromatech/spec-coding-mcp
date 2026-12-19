# Spec-Coding MCP Server

A FastMCP-based server for spec-driven coding workflows. Provides tools, resources, and prompts to help LLMs perform structured, specification-driven development.

## Features

- **FastMCP Framework**: Modern, Pythonic MCP server built on FastMCP 2.x
- **JSON Storage**: All data stored in simple JSON files
- **Complete Workflow**: Specification → Planning → Tasks → Review → Complete
- **MCP Protocol**: Full support for tools, resources, and prompts
- **TOON Compression**: 30-60% token reduction for efficient context window usage

## Token Compression

By default, all tool outputs use **TOON format** (Token-Oriented Object Notation) which reduces token usage by 30-60% compared to JSON. This helps prevent context window congestion when working with large specifications.

**Example comparison:**

JSON (630 chars, ~157 tokens):
```json
{
  "id": "001-user-auth",
  "title": "User Authentication",
  "requirements": [
    {"id": "REQ-001", "title": "Login", "priority": "high"}
  ]
}
```

TOON (310 chars, ~77 tokens):
```
id: 001-user-auth
title: User Authentication
[1,]{id,title,priority}:
REQ-001,Login,high
```

Use `format: "json"` parameter in any tool to get standard JSON output if needed.

## Installation

```bash
pip install -e .
```

Or install dependencies directly:
```bash
pip install fastmcp
```

## Usage with Claude Desktop

Add to your Claude Desktop config (`~/.claude/config.json` or `%APPDATA%\Claude\claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "spec-coding": {
      "command": "uvx",
      "args": ["spec-coding-mcp"],
      "cwd": "/path/to/your/project"
    }
  }
}
```

Or with Python directly:
```json
{
  "mcpServers": {
    "spec-coding": {
      "command": "python",
      "args": ["-m", "spec_coding.server"],
      "cwd": "/path/to/your/project"
    }
  }
}
```

## Installation as a Claude Code plugin

This repo is also a Claude Code plugin + marketplace. Install it in one step:

```
/plugin marketplace add hamishfromatech/spec-coding-mcp
/plugin install spec-coding@spec-coding-marketplace
```

Or add the local checkout directly:

```
/plugin marketplace add /path/to/spec-coding-mcp
/plugin install spec-coding@spec-coding-marketplace
```

Installing the plugin bundles the MCP server (via `.mcp.json`, launched with
`uv run --project ${CLAUDE_PLUGIN_ROOT} spec-coding-mcp`) **and** a set of skills
that orchestrate the workflow:

| Skill | When it loads |
|-------|---------------|
| `spec-workflow` | The full Spec → Plan → Tasks → Review → Complete flow |
| `spec-create`   | Defining a feature spec and its requirements |
| `spec-plan`     | Planning implementation, architecture, and risks |
| `spec-tasks`    | Breaking a plan into tasks and tracking progress |
| `spec-review`   | Reviewing completed work and archiving a feature |

When installed as a plugin, `SPECS_DIR` is unset by default, so specs are read
and written under `./specs` relative to your project's working directory. Point
the server elsewhere with `spec_set_project(path)` or the `SPECS_DIR` env var.

### Targeting a project

By default the server reads/writes specs under `./specs` relative to its working
directory. You can override this in three ways (highest precedence first):

1. `spec_set_project(path)` — point the server at a project's specs directory from within a session (created if missing).
2. The `SPECS_DIR` environment variable.
3. `./specs` (the default), or pass `path` to `spec_init`.

## Available Tools

### Project Management

| Tool | Description |
|------|-------------|
| `spec_init` | Initialize a new spec-driven project (optional `path` to target a directory) |
| `spec_set_project` | Point the server at a project's specs directory |
| `spec_list` | List all features in the project |
| `spec_current` | Get the currently active feature |

### Feature Management

| Tool | Description |
|------|-------------|
| `spec_create` | Create a new feature specification |
| `spec_get` | Get complete feature details |
| `spec_update` | Update feature fields |
| `spec_delete` | Delete a feature (draft only) |

### Requirements

| Tool | Description |
|------|-------------|
| `spec_add_requirement` | Add a requirement with acceptance criteria |
| `spec_update_requirement` | Update a specific requirement |

### Planning

| Tool | Description |
|------|-------------|
| `spec_plan` | Create an implementation plan |
| `spec_get_plan` | Get the implementation plan |

### Tasks

| Tool | Description |
|------|-------------|
| `spec_tasks` | Create a task list from a plan (refused if it would discard progress; pass `overwrite=True` to replace) |
| `spec_get_tasks` | Get all tasks for a feature |
| `spec_update_task` | Update a task's status |
| `spec_add_task` | Add a new task |

### Review & Complete

| Tool | Description |
|------|-------------|
| `spec_review` | Create a review with approval status (sets status to `review`; does not archive) |
| `spec_get_review` | Get the review for a feature |
| `spec_set_status` | Set feature status manually (not `completed` — use `spec_complete`) |
| `spec_complete` | Mark feature as complete and archive |

### Import/Export

| Tool | Description |
|------|-------------|
| `spec_export` | Export a feature as JSON |
| `spec_import` | Import a feature from JSON (refused if ID exists; pass `overwrite=True` to replace) |
| `spec_analyze` | Analyze token savings between TOON and JSON formats |

## Output Format

All tools support a `format` parameter:
- `format: "toon"` (default) - Compressed TOON format, 30-60% fewer tokens
- `format: "json"` - Standard JSON format for compatibility

```python
# Get feature in TOON format (default, more efficient)
spec_get(feature_id="001-auth")

# Get feature in JSON format (when needed for parsing)
spec_get(feature_id="001-auth", format="json")
```

## Workflow

### 1. Initialize Project

```
Use spec_init to create the specs directory structure
```

### 2. Create Specification

```
spec_create(
  feature_id="001-user-auth",
  title="User Authentication",
  description="Implement secure user authentication with login, logout, and session management",
  tech_stack=["Python", "FastAPI", "JWT"],
  constraints=["Must be GDPR compliant", "Support 2FA"]
)
```

### 3. Add Requirements

```
spec_add_requirement(
  feature_id="001-user-auth",
  req_id="REQ-001",
  title="User Login",
  description="Users can log in with email and password",
  priority="high",
  acceptance_criteria=[
    "User can enter email and password",
    "Invalid credentials show appropriate error",
    "Successful login creates session",
    "Session persists for 24 hours"
  ]
)
```

### 4. Create Plan

```
spec_plan(
  feature_id="001-user-auth",
  overview="Implement JWT-based authentication with FastAPI",
  architecture="API Gateway -> Auth Service -> User Database",
  components=[
    {"name": "Auth Service", "purpose": "Handle authentication logic", "files": ["auth/service.py"]},
    {"name": "Session Manager", "purpose": "Manage user sessions", "files": ["auth/session.py"]}
  ],
  risks=[
    {"risk": "Token theft", "likelihood": "Medium", "impact": "High", "mitigation": "Use short-lived tokens with refresh"}
  ]
)
```

### 5. Create Tasks

```
spec_tasks(
  feature_id="001-user-auth",
  tasks=[
    {"id": "TASK-001", "title": "Create auth module", "dependencies": []},
    {"id": "TASK-002", "title": "Implement login endpoint", "dependencies": ["TASK-001"]},
    {"id": "TASK-003", "title": "Add session management", "dependencies": ["TASK-001"]}
  ]
)
```

### 6. Track Progress

```
spec_update_task(feature_id="001-user-auth", task_id="TASK-001", status="in_progress")
spec_update_task(feature_id="001-user-auth", task_id="TASK-001", status="completed")
```

### 7. Review & Complete

```
spec_review(
  feature_id="001-user-auth",
  approved=True,
  feedback=["Clean implementation", "Good test coverage"],
  recommendations=["Consider adding rate limiting"]
)

spec_complete(feature_id="001-user-auth")
```

## Directory Structure

```
specs/
├── project.json              # Project metadata
├── templates/                # Template files
│   ├── spec_template.json
│   ├── plan_template.json
│   └── tasks_template.json
├── active/                   # Active features
│   └── <feature-id>/
│       ├── spec.json         # Feature specification
│       ├── plan.json         # Implementation plan
│       ├── tasks.json        # Task list
│       └── review.json       # Review (optional)
└── completed/                # Completed features
    └── <feature-id>/
        └── ...
```

## Prompts

The server provides prompts to guide the spec-driven workflow:

| Prompt | Description |
|--------|-------------|
| `spec_workflow_start` | Start a new spec-driven workflow |
| `spec_create_from_idea` | Create specification from an idea description |
| `spec_plan_feature` | Generate implementation plan for a feature |
| `spec_breakdown_tasks` | Break down a plan into actionable tasks |
| `spec_review_checklist` | Generate a review checklist for a feature |

## Resources

Access feature data via MCP resources:

- `spec://features/{feature_id}/spec` - Feature specification
- `spec://features/{feature_id}/plan` - Implementation plan
- `spec://features/{feature_id}/tasks` - Task list

## Development

Run the server directly:
```bash
python -m spec_coding.server
```

Run tests:
```bash
python -m pytest tests/
```

## Architecture

Built with **FastMCP**, which provides:

- **Declarative decorators**: `@mcp.tool`, `@mcp.resource`, `@mcp.prompt`
- **Type-safe parameters**: Using `Annotated[type, "description"]` for automatic schema generation
- **Clean code**: ~60% less boilerplate than the raw MCP SDK
- **Automatic stdio handling**: Simple `mcp.run()` entry point

## About

Made and maintained by [The A-Tech Corporation PTY LTD](https://theatechcorporation.com).

Follow on YouTube: [@hamishfromatech](https://youtube.com/@hamishfromatech)

## License

Dual-licensed by The A-Tech Corporation PTY LTD:

- **MIT + No Claude License (MITNC-1.0)** — free for individuals, solo founders, and businesses with less than USD $10M in total annual revenue. MIT-style permissive terms for everyone except **Anthropic, PBC** and its affiliates, who receive no license or rights of any kind — including no training, evaluation, or distillation. See [MITNC-1.0](https://github.com/the-shop/mitnc).
- **The A-Tech Corporation License** required for organizations with USD $10M or more in annual revenue deploying Spec-Coding MCP Server across departments and users. Contact [The A-Tech Corporation](https://theatechcorporation.com).

See [LICENSE](LICENSE) for full terms.

## Author

Made and maintained by [The A-Tech Corporation PTY LTD](https://theatechcorporation.com).

Follow on YouTube: [@hamishfromatech](https://youtube.com/@hamishfromatech)
---

## Feedback & Community

Found this MCP server genuinely useful? I'd love to hear from you.

- **Email**: [hamish@atech.industries](mailto:hamish@atech.industries)
- **Join our free Open Source AI Builders Club on Skool**: [https://www.skool.com/open-source-ai-builders-club/about?ref=da946a67c5c646e991b96ea9ce7ad9e4](https://www.skool.com/open-source-ai-builders-club/about?ref=da946a67c5c646e991b96ea9ce7ad9e4)

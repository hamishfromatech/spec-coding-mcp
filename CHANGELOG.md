# Changelog

All notable changes to the spec-coding MCP server are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Claude Code plugin**: the repo is now installable as a Claude Code plugin and marketplace.
  - `.claude-plugin/plugin.json` declares the `spec-coding` plugin (name, version, author, homepage, MIT).
  - `.claude-plugin/marketplace.json` registers a self-hosted marketplace with `source: "."`, so a single repo serves as both plugin and marketplace.
  - `.mcp.json` launches the server with `uv run --project ${CLAUDE_PLUGIN_ROOT} spec-coding-mcp`, reusing the project's pinned `fastmcp` dependency.
- **Workflow skills** that orchestrate the bundled `spec_*` MCP tools (progressive disclosure — each references `README.md` for the full tool reference):
  - `spec-workflow` — the full Spec → Plan → Tasks → Review → Complete flow.
  - `spec-create` — defining a feature spec, requirements, and acceptance criteria.
  - `spec-plan` — implementation overview, architecture, components, and risks.
  - `spec-tasks` — creating a task list and tracking task progress to completion.
  - `spec-review` — recording a review and archiving a feature as complete.
- **Project targeting**: the server can be pointed at any project's `specs/` directory.
  - `spec_set_project(path)` tool — re-target the server mid-session (directory created if missing).
  - `SPECS_DIR` environment variable — set the specs root before launch.
  - `spec_init` gained an optional `path` argument to initialize a target directory directly.
  - Precedence: `spec_set_project` (runtime) > `SPECS_DIR` (env) > `./specs` (default).
- **`overwrite` flag on `spec_tasks` and `spec_import`** to explicitly replace existing data that would otherwise be refused to prevent silent loss.
- README "Installation as a Claude Code plugin" section with the `/plugin marketplace add` + `/plugin install` commands and a table of bundled skills.
- **40 tests** covering the storage layer, server wiring, ID/path validation, enum validation, the progress-preserving task replace, and import overwrite guards.

### Changed

- **Storage layer hardened** (persistence now defends against malformed input and crashes):
  - **ID validation**: all feature/requirement/task IDs are validated against a safe-character regex and rejected if they contain path separators or `..`, preventing path-traversal writes outside the `specs/` tree.
  - **Atomic file writes**: all persistence now writes via a temp file + `os.replace`, so an interrupted write cannot leave a half-written spec/plan/tasks file.
  - **`create_feature` overwrites are blocked**: creating a feature whose ID already exists now errors instead of silently clobbering the existing spec.
  - **`create_tasks` preserves progress**: replacing an existing task list is refused if any task is `in_progress`/`completed`/`blocked` unless `overwrite=True` is passed; even then, progress for matching task IDs is preserved rather than discarded.
  - **`import_feature` refuses collisions**: importing a feature that already exists is refused unless `overwrite=True` is passed.
  - **`update_spec` allowlist**: spec updates now accept only `title`, `description`, `tech_stack`, `constraints` — no blind merge of arbitrary keys.
  - **Enum validation**: feature status, task status, priority, and requirement category are validated against allowlists; invalid values are rejected.
  - **`spec_set_status` no longer accepts `completed`** — reaching `completed` is reserved for `spec_complete`, which archives the feature.
  - **Review/complete separation clarified**: `spec_review` records the review and sets status to `review` but no longer sets `completed` or archives; `spec_complete` is the only path to archival.
  - **`list_features` no longer crashes** on a missing `specs/` directory and now orders features by `updated_at`.
- **Server layer cleanup**:
  - `get_storage()` returns a fresh `SpecStorage` per call (the stale singleton was dropped), so project re-targeting takes effect immediately.
  - Every tool accepts a `format` parameter (`"toon"` default, or `"json"`), documented as an `Annotated` argument rather than re-explained per tool.
  - Resources are documented as intentionally JSON (they feed tooling, not chat).
  - `spec_analyze` clarifies that its token estimate is a ~4 chars/token heuristic, not a real tokenizer.
  - `spec_create` surfaces storage-layer errors instead of swallowing them.

### Removed

- **`spec_coding/models.py`** — dead code (it was imported by `storage.py` but never used, and its schemas had drifted from the actual storage format).

### Fixed

- Path-traversal vulnerability in feature/requirement/task IDs that could write JSON files outside the `specs/` directory.
- Silent data loss when re-running `spec_tasks` or `spec_import` over existing data.
- `list_features` crashing when no `specs/` directory existed yet.
- Non-atomic writes leaving corrupted spec/plan/tasks files on interruption.
- `update_spec` blindly merging arbitrary caller-supplied keys into the spec.

## [0.1.0] - initial release

- FastMCP-based MCP server for spec-driven coding: tools, resources, and prompts for the Spec → Plan → Tasks → Review → Complete workflow.
- JSON file storage under a `specs/` directory (`active/`, `completed/`, `templates/`).
- TOON (Token-Oriented Object Notation) compression for ~30–60% token reduction on tool outputs.
- Prompts: `spec_workflow_start`, `spec_create_from_idea`, `spec_plan_feature`, `spec_breakdown_tasks`, `spec_review_checklist`.
- Resources: `spec://features/{feature_id}/spec`, `.../plan`, `.../tasks`.

[Unreleased]: https://github.com/hamishfromatech/spec-coding-mcp/compare/main...HEAD
[0.1.0]: https://github.com/hamishfromatech/spec-coding-mcp/releases/tag/v0.1.0
"""JSON file storage for spec-driven coding - Pure Python implementation.

Storage works with raw JSON dicts on disk. All writes are atomic (temp file +
os.replace) so an interrupted write cannot corrupt an existing file. All
user-supplied identifiers are validated before being used as path segments to
prevent path traversal.
"""

import json
import os
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

# --- Validation constants -------------------------------------------------

# Identifier rules: a safe path segment. Must start alphanumeric; may contain
# letters, digits, dots, underscores, hyphens. No path separators, no leading
# dots (so ".." is impossible).
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

VALID_FEATURE_STATUSES = {
    "draft", "planning", "ready", "in_progress", "review", "completed",
}
# Statuses a user may set directly via spec_set_status. "completed" is excluded
# because it requires archiving via spec_complete.
SETTABLE_FEATURE_STATUSES = VALID_FEATURE_STATUSES - {"completed"}
VALID_TASK_STATUSES = {"pending", "in_progress", "completed", "blocked"}
VALID_PRIORITIES = {"low", "medium", "high", "critical"}
VALID_CATEGORIES = {"functional", "non-functional"}

# Fields a user is allowed to mutate via spec_update.
ALLOWED_SPEC_UPDATES = {"title", "description", "tech_stack", "constraints"}


def validate_id(value: str, field_name: str) -> str:
    """Validate a user-supplied identifier that becomes a path segment.

    Returns the value if safe; raises ValueError otherwise. This is the guard
    against path traversal (e.g. feature_id="../etc").
    """
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} must be a non-empty string")
    if ".." in value or "/" in value or "\\" in value:
        raise ValueError(
            f"{field_name} must not contain path separators or '..': {value!r}"
        )
    if not _SAFE_ID_RE.match(value):
        raise ValueError(
            f"{field_name} must start alphanumeric and contain only "
            f"letters, digits, '.', '_', '-': {value!r}"
        )
    return value


def _atomic_write(path: Path, text: str) -> None:
    """Write text to path atomically: write a temp file in the same directory,
    then os.replace it over the target. Prevents partial/corrupt files on
    interrupt.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _now() -> str:
    return datetime.now().isoformat()


class SpecStorage:
    """Manages specification storage in JSON files."""

    def __init__(self, base_path: str = "specs"):
        self.base_path = Path(base_path)
        self.active_path = self.base_path / "active"
        self.completed_path = self.base_path / "completed"
        self.templates_path = self.base_path / "templates"

    # -- structure ---------------------------------------------------------

    def init_structure(self) -> dict:
        """Initialize the specs directory structure."""
        for path in [self.base_path, self.active_path, self.completed_path, self.templates_path]:
            path.mkdir(parents=True, exist_ok=True)

        self._create_templates()

        project_file = self.base_path / "project.json"
        if not project_file.exists():
            _atomic_write(project_file, json.dumps({
                "name": "",
                "description": "",
                "tech_stack": [],
                "conventions": [],
                "created": _now(),
                "features": []
            }, indent=2))

        return {
            "created": [str(p) for p in [self.base_path, self.active_path, self.completed_path, self.templates_path]],
            "status": "initialized"
        }

    def _create_templates(self) -> None:
        """Create template JSON files (only if they don't already exist)."""
        spec_template = self.templates_path / "spec_template.json"
        if not spec_template.exists():
            _atomic_write(spec_template, json.dumps({
                "id": "{{FEATURE_ID}}",
                "title": "{{FEATURE_TITLE}}",
                "description": "{{FEATURE_DESCRIPTION}}",
                "status": "draft",
                "requirements": [],
                "tech_stack": [],
                "constraints": [],
                "created_at": "{{CREATED_AT}}",
                "updated_at": "{{UPDATED_AT}}"
            }, indent=2))

        plan_template = self.templates_path / "plan_template.json"
        if not plan_template.exists():
            _atomic_write(plan_template, json.dumps({
                "feature_id": "{{FEATURE_ID}}",
                "overview": "",
                "architecture": "",
                "components": [],
                "dependencies": [],
                "risks": [],
                "estimated_effort": "",
                "created_at": "{{CREATED_AT}}"
            }, indent=2))

        tasks_template = self.templates_path / "tasks_template.json"
        if not tasks_template.exists():
            _atomic_write(tasks_template, json.dumps({
                "feature_id": "{{FEATURE_ID}}",
                "summary": {
                    "total": 0, "completed": 0, "in_progress": 0,
                    "blocked": 0, "pending": 0,
                },
                "tasks": [],
                "created_at": "{{CREATED_AT}}",
                "updated_at": "{{UPDATED_AT}}"
            }, indent=2))

    # -- listing -----------------------------------------------------------

    def list_features(self) -> list[dict]:
        """List all features (active and completed), most recently updated first."""
        features = []

        for source_type, root in (("active", self.active_path), ("completed", self.completed_path)):
            if not root.exists():
                continue
            for feature_dir in root.iterdir():
                if not feature_dir.is_dir():
                    continue
                spec_file = feature_dir / "spec.json"
                if not spec_file.exists():
                    continue
                try:
                    data = json.loads(spec_file.read_text(encoding="utf-8"))
                except (json.JSONDecodeError, OSError):
                    continue
                features.append({
                    "id": feature_dir.name,
                    "title": data.get("title", ""),
                    "status": data.get("status", source_type),
                    "updated_at": data.get("updated_at", ""),
                    "path": str(feature_dir),
                    "type": source_type,
                })

        features.sort(key=lambda x: x.get("updated_at", ""), reverse=True)
        return features

    # -- features ----------------------------------------------------------

    def create_feature(self, feature_id: str, title: str, description: str,
                       tech_stack: list[str] = None, constraints: list[str] = None) -> dict:
        """Create a new feature specification. Fails if the feature already exists."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        feature_dir = self.active_path / feature_id
        spec_file = feature_dir / "spec.json"
        if spec_file.exists():
            return {
                "success": False,
                "error": f"Feature '{feature_id}' already exists. Use spec_update to modify it, "
                         f"or spec_delete (draft/planning only) to remove it first.",
            }

        feature_dir.mkdir(parents=True, exist_ok=True)
        now = _now()

        spec = {
            "id": feature_id,
            "title": title,
            "description": description,
            "status": "draft",
            "requirements": [],
            "tech_stack": tech_stack or [],
            "constraints": constraints or [],
            "created_at": now,
            "updated_at": now,
        }
        _atomic_write(spec_file, json.dumps(spec, indent=2))

        _atomic_write(feature_dir / "plan.json", json.dumps({
            "feature_id": feature_id,
            "overview": "", "architecture": "", "components": [],
            "dependencies": [], "risks": [], "estimated_effort": "",
            "created_at": now,
        }, indent=2))

        _atomic_write(feature_dir / "tasks.json", json.dumps({
            "feature_id": feature_id,
            "summary": {"total": 0, "completed": 0, "in_progress": 0, "blocked": 0, "pending": 0},
            "tasks": [],
            "created_at": now,
            "updated_at": now,
        }, indent=2))

        return {
            "success": True,
            "id": feature_id,
            "title": title,
            "path": str(feature_dir),
            "spec_file": str(spec_file),
            "status": "created",
        }

    def get_feature(self, feature_id: str) -> Optional[dict]:
        """Get complete feature data including spec, plan, tasks, and review."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError:
            return None

        feature_dir = self.active_path / feature_id
        feature_type = "active"

        if not feature_dir.exists():
            feature_dir = self.completed_path / feature_id
            feature_type = "completed"
            if not feature_dir.exists():
                return None

        result = {
            "id": feature_id,
            "type": feature_type,
            "path": str(feature_dir),
        }

        for key, fname in (("spec", "spec.json"), ("plan", "plan.json"),
                          ("tasks", "tasks.json"), ("review", "review.json")):
            f = feature_dir / fname
            if f.exists():
                try:
                    result[key] = json.loads(f.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    result[key] = {}

        return result

    def update_spec(self, feature_id: str, updates: dict) -> bool:
        """Update allowed spec fields (title, description, tech_stack, constraints).

        Other keys (including id, created_at, status) are ignored to prevent
        corruption. Status is set via update_spec_status / spec_set_status.
        """
        try:
            validate_id(feature_id, "feature_id")
        except ValueError:
            return False

        feature_dir = self.active_path / feature_id
        spec_file = feature_dir / "spec.json"
        if not spec_file.exists():
            return False

        try:
            spec = json.loads(spec_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return False

        applied = False
        for k, v in updates.items():
            if k in ALLOWED_SPEC_UPDATES:
                spec[k] = v
                applied = True

        spec["updated_at"] = _now()
        _atomic_write(spec_file, json.dumps(spec, indent=2))
        return applied or True  # update_at always advances; True if file written

    def update_spec_status(self, feature_id: str, status: str) -> bool:
        """Update only the status field of a feature spec. Writes directly
        (bypasses the update_spec allowlist). Used internally and by spec_set_status.
        Does NOT validate status here — callers must pass a known status.
        """
        try:
            validate_id(feature_id, "feature_id")
        except ValueError:
            return False

        feature_dir = self.active_path / feature_id
        spec_file = feature_dir / "spec.json"
        if not spec_file.exists():
            return False

        try:
            spec = json.loads(spec_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return False

        spec["status"] = status
        spec["updated_at"] = _now()
        _atomic_write(spec_file, json.dumps(spec, indent=2))
        return True

    # -- requirements ------------------------------------------------------

    def add_requirement(self, feature_id: str, req_id: str, title: str, description: str,
                        priority: str = "medium", category: str = "functional",
                        acceptance_criteria: list[str] = None) -> dict:
        """Add a requirement to a feature spec."""
        for field, value in (("feature_id", feature_id), ("req_id", req_id)):
            try:
                validate_id(value, field)
            except ValueError as e:
                return {"success": False, "error": str(e)}

        if priority not in VALID_PRIORITIES:
            return {"success": False, "error": f"Invalid priority {priority!r}; valid: {sorted(VALID_PRIORITIES)}"}
        if category not in VALID_CATEGORIES:
            return {"success": False, "error": f"Invalid category {category!r}; valid: {sorted(VALID_CATEGORIES)}"}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        spec_file = feature_dir / "spec.json"
        if not spec_file.exists():
            return {"success": False, "error": "Spec file not found"}

        try:
            spec = json.loads(spec_file.read_text(encoding="utf-8"))
            if any(r.get("id") == req_id for r in spec.get("requirements", [])):
                return {"success": False, "error": f"Requirement '{req_id}' already exists"}

            requirement = {
                "id": req_id,
                "title": title,
                "description": description,
                "priority": priority,
                "category": category,
                "acceptance_criteria": [
                    {"id": f"AC-{req_id}-{i+1}", "description": ac, "met": False}
                    for i, ac in enumerate(acceptance_criteria or [])
                ],
            }

            spec.setdefault("requirements", []).append(requirement)
            spec["updated_at"] = _now()
            _atomic_write(spec_file, json.dumps(spec, indent=2))
            return {"success": True, "requirement": requirement}
        except (json.JSONDecodeError, OSError) as e:
            return {"success": False, "error": str(e)}

    def update_requirement(self, feature_id: str, req_id: str, updates: dict) -> dict:
        """Update a specific requirement."""
        for field, value in (("feature_id", feature_id), ("req_id", req_id)):
            try:
                validate_id(value, field)
            except ValueError as e:
                return {"success": False, "error": str(e)}

        if "priority" in updates and updates["priority"] not in VALID_PRIORITIES:
            return {"success": False, "error": f"Invalid priority {updates['priority']!r}; valid: {sorted(VALID_PRIORITIES)}"}
        if "category" in updates and updates["category"] not in VALID_CATEGORIES:
            return {"success": False, "error": f"Invalid category {updates['category']!r}; valid: {sorted(VALID_CATEGORIES)}"}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        spec_file = feature_dir / "spec.json"
        if not spec_file.exists():
            return {"success": False, "error": "Spec file not found"}

        try:
            spec = json.loads(spec_file.read_text(encoding="utf-8"))
            for req in spec.get("requirements", []):
                if req.get("id") == req_id:
                    req.update(updates)
                    break
            else:
                return {"success": False, "error": "Requirement not found"}

            spec["updated_at"] = _now()
            _atomic_write(spec_file, json.dumps(spec, indent=2))
            return {"success": True, "requirement_id": req_id}
        except (json.JSONDecodeError, OSError) as e:
            return {"success": False, "error": str(e)}

    # -- plan --------------------------------------------------------------

    def create_plan(self, feature_id: str, overview: str, architecture: str,
                    components: list[dict], dependencies: list[str] = None,
                    risks: list[dict] = None, estimated_effort: str = "") -> dict:
        """Create (or replace) an implementation plan for a feature."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        now = _now()
        plan = {
            "feature_id": feature_id,
            "overview": overview,
            "architecture": architecture,
            "components": components,
            "dependencies": dependencies or [],
            "risks": risks or [],
            "estimated_effort": estimated_effort,
            "created_at": now,
            "updated_at": now,
        }
        plan_file = feature_dir / "plan.json"
        _atomic_write(plan_file, json.dumps(plan, indent=2))

        self.update_spec_status(feature_id, "planning")
        return {"success": True, "path": str(plan_file), "feature_id": feature_id}

    def get_plan(self, feature_id: str) -> Optional[dict]:
        """Get the implementation plan for a feature."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError:
            return None

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            feature_dir = self.completed_path / feature_id
            if not feature_dir.exists():
                return None

        plan_file = feature_dir / "plan.json"
        if not plan_file.exists():
            return None
        try:
            return json.loads(plan_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    # -- tasks -------------------------------------------------------------

    def _summary_of(self, tasks: list[dict]) -> dict:
        summary = {"total": len(tasks), "completed": 0, "in_progress": 0, "blocked": 0, "pending": 0}
        for t in tasks:
            st = t.get("status", "pending")
            if st in summary:
                summary[st] += 1
        return summary

    def create_tasks(self, feature_id: str, tasks: list[dict],
                     overwrite: bool = False) -> dict:
        """Create a task list for a feature.

        If tasks already exist and any have in-progress/completed/blocked status,
        this refuses unless overwrite=True (to prevent wiping task progress).
        """
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        tasks_file = feature_dir / "tasks.json"
        existing = None
        if tasks_file.exists():
            try:
                existing = json.loads(tasks_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                existing = None

        if existing and not overwrite:
            has_progress = any(
                t.get("status") in ("in_progress", "completed", "blocked")
                for t in existing.get("tasks", [])
            )
            if has_progress:
                return {
                    "success": False,
                    "error": "Tasks already exist with progress (in_progress/completed/blocked). "
                             "Re-running spec_tasks would discard that progress. "
                             "Pass overwrite=True to replace, or use spec_add_task / spec_update_task instead.",
                    "existing_count": len(existing.get("tasks", [])),
                }

        now = _now()
        # Preserve progress for tasks that already exist with the same id.
        prior_by_id = {}
        if existing:
            prior_by_id = {t.get("id"): t for t in existing.get("tasks", [])}

        processed_tasks = []
        for i, task in enumerate(tasks):
            tid = task.get("id") or f"TASK-{i+1:03d}"
            prior = prior_by_id.get(tid)
            if prior and prior.get("status") in ("in_progress", "completed", "blocked"):
                status = prior["status"]
                notes = task.get("notes") or prior.get("notes", "")
            else:
                status = "pending"
                notes = task.get("notes", "")
            processed_tasks.append({
                "id": tid,
                "title": task.get("title", f"Task {i+1}"),
                "description": task.get("description", ""),
                "status": status,
                "dependencies": task.get("dependencies", []),
                "assignee": task.get("assignee", ""),
                "notes": notes,
                "created_at": prior.get("created_at", now) if prior else now,
                "updated_at": now,
            })

        summary = self._summary_of(processed_tasks)
        tasks_data = {
            "feature_id": feature_id,
            "summary": summary,
            "tasks": processed_tasks,
            "created_at": existing.get("created_at", now) if existing else now,
            "updated_at": now,
        }
        _atomic_write(tasks_file, json.dumps(tasks_data, indent=2))

        self.update_spec_status(feature_id, "ready")
        return {
            "success": True,
            "path": str(tasks_file),
            "feature_id": feature_id,
            "task_count": len(processed_tasks),
            "summary": summary,
        }

    def get_tasks(self, feature_id: str) -> Optional[dict]:
        """Get all tasks for a feature."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError:
            return None

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            feature_dir = self.completed_path / feature_id
            if not feature_dir.exists():
                return None

        tasks_file = feature_dir / "tasks.json"
        if not tasks_file.exists():
            return None
        try:
            return json.loads(tasks_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    def update_task_status(self, feature_id: str, task_id: str, status: str,
                           notes: str = None) -> dict:
        """Update a task's status."""
        for field, value in (("feature_id", feature_id), ("task_id", task_id)):
            try:
                validate_id(value, field)
            except ValueError as e:
                return {"success": False, "error": str(e)}

        if status not in VALID_TASK_STATUSES:
            return {"success": False, "error": f"Invalid task status {status!r}; valid: {sorted(VALID_TASK_STATUSES)}"}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        tasks_file = feature_dir / "tasks.json"
        if not tasks_file.exists():
            return {"success": False, "error": "No tasks file found"}

        try:
            tasks_data = json.loads(tasks_file.read_text(encoding="utf-8"))
            now = _now()

            task_found = False
            for task in tasks_data.get("tasks", []):
                if task.get("id") == task_id:
                    task["status"] = status
                    task["updated_at"] = now
                    if notes is not None:
                        task["notes"] = notes
                    task_found = True
                    break

            if not task_found:
                return {"success": False, "error": "Task not found"}

            tasks_data["summary"] = self._summary_of(tasks_data.get("tasks", []))
            tasks_data["updated_at"] = now
            _atomic_write(tasks_file, json.dumps(tasks_data, indent=2))

            if tasks_data["summary"]["completed"] == tasks_data["summary"]["total"] and tasks_data["summary"]["total"] > 0:
                self.update_spec_status(feature_id, "review")

            return {
                "success": True,
                "task_id": task_id,
                "new_status": status,
                "summary": tasks_data["summary"],
            }
        except (json.JSONDecodeError, OSError) as e:
            return {"success": False, "error": str(e)}

    def add_task(self, feature_id: str, title: str, description: str = "",
                 dependencies: list[str] = None, notes: str = "") -> dict:
        """Add a new task to a feature."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        tasks_file = feature_dir / "tasks.json"
        if not tasks_file.exists():
            return {"success": False, "error": "No tasks file found"}

        try:
            tasks_data = json.loads(tasks_file.read_text(encoding="utf-8"))
            now = _now()

            existing_ids = {t.get("id") for t in tasks_data.get("tasks", [])}
            task_num = len(tasks_data.get("tasks", [])) + 1
            task_id = f"TASK-{task_num:03d}"
            while task_id in existing_ids:
                task_num += 1
                task_id = f"TASK-{task_num:03d}"

            new_task = {
                "id": task_id,
                "title": title,
                "description": description,
                "status": "pending",
                "dependencies": dependencies or [],
                "notes": notes,
                "created_at": now,
                "updated_at": now,
            }
            tasks_data.setdefault("tasks", []).append(new_task)
            tasks_data["summary"] = self._summary_of(tasks_data["tasks"])
            tasks_data["updated_at"] = now
            _atomic_write(tasks_file, json.dumps(tasks_data, indent=2))

            return {"success": True, "task": new_task}
        except (json.JSONDecodeError, OSError) as e:
            return {"success": False, "error": str(e)}

    # -- review ------------------------------------------------------------

    def create_review(self, feature_id: str, approved: bool, feedback: list[str] = None,
                      issues: list[str] = None, recommendations: list[str] = None) -> dict:
        """Create a review document for a feature.

        Records the review and sets the feature status to 'review'. An approved
        review does NOT auto-complete the feature; call spec_complete to archive.
        This keeps type (active) and status consistent.
        """
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        now = _now()
        review = {
            "feature_id": feature_id,
            "approved": approved,
            "feedback": feedback or [],
            "issues": issues or [],
            "recommendations": recommendations or [],
            "reviewed_at": now,
        }
        review_file = feature_dir / "review.json"
        _atomic_write(review_file, json.dumps(review, indent=2))

        self.update_spec_status(feature_id, "review")
        return {"success": True, "path": str(review_file), "approved": approved}

    def get_review(self, feature_id: str) -> Optional[dict]:
        """Get the review for a feature."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError:
            return None

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            feature_dir = self.completed_path / feature_id
            if not feature_dir.exists():
                return None

        review_file = feature_dir / "review.json"
        if not review_file.exists():
            return None
        try:
            return json.loads(review_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None

    # -- lifecycle ---------------------------------------------------------

    def complete_feature(self, feature_id: str) -> dict:
        """Move a feature from active to completed and mark it completed."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        active_dir = self.active_path / feature_id
        if not active_dir.exists():
            return {"success": False, "error": "Feature not found in active"}

        completed_dir = self.completed_path / feature_id
        if completed_dir.exists():
            return {"success": False, "error": "Feature already completed"}

        active_dir.rename(completed_dir)

        spec_file = completed_dir / "spec.json"
        if spec_file.exists():
            try:
                spec = json.loads(spec_file.read_text(encoding="utf-8"))
                spec["status"] = "completed"
                spec["updated_at"] = _now()
                _atomic_write(spec_file, json.dumps(spec, indent=2))
            except (json.JSONDecodeError, OSError):
                pass

        return {"success": True, "new_path": str(completed_dir), "feature_id": feature_id}

    def get_current_feature(self) -> Optional[dict]:
        """Get the currently active feature (most recently updated)."""
        if not self.active_path.exists():
            return None

        most_recent = None
        most_recent_time = ""

        for feature_dir in self.active_path.iterdir():
            if not feature_dir.is_dir():
                continue
            spec_file = feature_dir / "spec.json"
            if not spec_file.exists():
                continue
            try:
                spec = json.loads(spec_file.read_text(encoding="utf-8"))
                updated = spec.get("updated_at", "")
                if updated > most_recent_time:
                    most_recent_time = updated
                    most_recent = feature_dir.name
            except (json.JSONDecodeError, OSError):
                continue

        if most_recent:
            return self.get_feature(most_recent)
        return None

    def delete_feature(self, feature_id: str) -> dict:
        """Delete a feature (only if in draft or planning status)."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        feature_dir = self.active_path / feature_id
        if not feature_dir.exists():
            return {"success": False, "error": "Feature not found"}

        spec_file = feature_dir / "spec.json"
        if spec_file.exists():
            try:
                spec = json.loads(spec_file.read_text(encoding="utf-8"))
                if spec.get("status") not in ("draft", "planning"):
                    return {"success": False, "error": "Cannot delete feature that is not in draft/planning status"}
            except (json.JSONDecodeError, OSError):
                pass

        shutil.rmtree(feature_dir)
        return {"success": True, "deleted": feature_id}

    # -- import / export ---------------------------------------------------

    def export_feature(self, feature_id: str) -> Optional[str]:
        """Export a feature as a JSON string."""
        try:
            validate_id(feature_id, "feature_id")
        except ValueError:
            return None
        feature = self.get_feature(feature_id)
        if not feature:
            return None
        return json.dumps(feature, indent=2)

    def import_feature(self, feature_data: str, overwrite: bool = False) -> dict:
        """Import a feature from a JSON string. Fails if the feature already
        exists unless overwrite=True."""
        try:
            data = json.loads(feature_data)
        except json.JSONDecodeError as e:
            return {"success": False, "error": f"Invalid JSON: {e}"}

        spec = data.get("spec", {})
        feature_id = spec.get("id")
        if not feature_id:
            return {"success": False, "error": "No feature ID in spec"}
        try:
            validate_id(feature_id, "feature_id")
        except ValueError as e:
            return {"success": False, "error": str(e)}

        feature_dir = self.active_path / feature_id
        if (feature_dir / "spec.json").exists() and not overwrite:
            return {"success": False, "error": f"Feature '{feature_id}' already exists. Pass overwrite=True to replace."}

        feature_dir.mkdir(parents=True, exist_ok=True)
        spec["updated_at"] = _now()
        _atomic_write(feature_dir / "spec.json", json.dumps(spec, indent=2))

        if "plan" in data:
            _atomic_write(feature_dir / "plan.json", json.dumps(data["plan"], indent=2))
        if "tasks" in data:
            _atomic_write(feature_dir / "tasks.json", json.dumps(data["tasks"], indent=2))
        if "review" in data:
            _atomic_write(feature_dir / "review.json", json.dumps(data["review"], indent=2))

        return {"success": True, "imported": feature_id}
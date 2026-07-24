"""Tests for spec-coding-mcp storage module."""

import json
import os
import tempfile
import shutil
import pytest
from pathlib import Path

# Add parent to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from spec_coding.storage import SpecStorage


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    dirpath = tempfile.mkdtemp()
    yield dirpath
    shutil.rmtree(dirpath)


@pytest.fixture
def storage(temp_dir):
    """Create a storage instance with temporary directory."""
    return SpecStorage(base_path=os.path.join(temp_dir, "specs"))


class TestSpecStorage:
    """Tests for SpecStorage class."""

    def test_init_structure(self, storage):
        """Test initializing the directory structure."""
        result = storage.init_structure()

        assert result["status"] == "initialized"
        assert len(result["created"]) == 4  # base, active, completed, templates
        assert storage.base_path.exists()
        assert storage.active_path.exists()
        assert storage.completed_path.exists()
        assert storage.templates_path.exists()

    def test_create_feature(self, storage):
        """Test creating a feature specification."""
        storage.init_structure()

        result = storage.create_feature(
            feature_id="001-test-feature",
            title="Test Feature",
            description="A test feature for unit tests",
            tech_stack=["Python"],
            constraints=["Must be fast"]
        )

        assert result["status"] == "created"
        assert result["id"] == "001-test-feature"

        # Check files exist
        feature_dir = storage.active_path / "001-test-feature"
        assert feature_dir.exists()
        assert (feature_dir / "spec.json").exists()

    def test_get_feature(self, storage):
        """Test retrieving a feature."""
        storage.init_structure()
        storage.create_feature(
            feature_id="001-test",
            title="Test",
            description="Test feature"
        )

        feature = storage.get_feature("001-test")

        assert feature is not None
        assert feature["id"] == "001-test"
        assert feature["spec"]["title"] == "Test"
        assert "plan" in feature
        assert "tasks" in feature

    def test_list_features(self, storage):
        """Test listing features."""
        storage.init_structure()
        storage.create_feature("001-first", "First", "First feature")
        storage.create_feature("002-second", "Second", "Second feature")

        features = storage.list_features()

        assert len(features) == 2
        titles = [f["title"] for f in features]
        assert "First" in titles
        assert "Second" in titles

    def test_add_requirement(self, storage):
        """Test adding a requirement."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "Test feature")

        result = storage.add_requirement(
            feature_id="001-test",
            req_id="REQ-001",
            title="Login",
            description="User can log in",
            priority="high",
            acceptance_criteria=["Valid credentials accepted", "Invalid credentials rejected"]
        )

        assert result["success"]

        feature = storage.get_feature("001-test")
        assert len(feature["spec"]["requirements"]) == 1
        assert feature["spec"]["requirements"][0]["title"] == "Login"

    def test_create_plan(self, storage):
        """Test creating an implementation plan."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "Test feature")

        result = storage.create_plan(
            feature_id="001-test",
            overview="Test implementation",
            architecture="Simple architecture",
            components=[
                {"name": "Core", "purpose": "Main logic", "files": ["core.py"]}
            ],
            risks=[
                {"risk": "Complexity", "likelihood": "Low", "impact": "Medium", "mitigation": "Keep it simple"}
            ]
        )

        assert result["success"]

        plan = storage.get_plan("001-test")
        assert plan["overview"] == "Test implementation"
        assert len(plan["components"]) == 1

    def test_create_tasks(self, storage):
        """Test creating tasks."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "Test feature")

        result = storage.create_tasks(
            feature_id="001-test",
            tasks=[
                {"id": "TASK-001", "title": "Setup", "description": "Initial setup"},
                {"id": "TASK-002", "title": "Implement", "description": "Core implementation", "dependencies": ["TASK-001"]}
            ]
        )

        assert result["success"]
        assert result["task_count"] == 2

        tasks = storage.get_tasks("001-test")
        assert len(tasks["tasks"]) == 2
        assert tasks["summary"]["total"] == 2

    def test_update_task_status(self, storage):
        """Test updating task status."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "Test feature")
        storage.create_tasks(
            feature_id="001-test",
            tasks=[
                {"id": "TASK-001", "title": "Setup", "description": "Initial setup"}
            ]
        )

        result = storage.update_task_status(
            feature_id="001-test",
            task_id="TASK-001",
            status="in_progress"
        )

        assert result["success"]
        assert result["new_status"] == "in_progress"

        tasks = storage.get_tasks("001-test")
        assert tasks["tasks"][0]["status"] == "in_progress"

    def test_create_review(self, storage):
        """Test creating a review."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "Test feature")

        result = storage.create_review(
            feature_id="001-test",
            approved=True,
            feedback=["Good work"],
            issues=[],
            recommendations=["Add more tests"]
        )

        assert result["success"]
        assert result["approved"]

        review = storage.get_review("001-test")
        assert review["approved"] == True
        assert "Good work" in review["feedback"]

    def test_complete_feature(self, storage):
        """Test completing and archiving a feature."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "Test feature")
        storage.update_spec_status("001-test", "review")

        result = storage.complete_feature("001-test")

        assert result["success"]

        # Feature should be in completed
        feature = storage.get_feature("001-test")
        assert feature["type"] == "completed"
        assert feature["spec"]["status"] == "completed"

    def test_export_import(self, storage):
        """Test exporting and importing features."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "Test feature")
        storage.add_requirement(
            feature_id="001-test",
            req_id="REQ-001",
            title="Req",
            description="A requirement"
        )

        # Export
        exported = storage.export_feature("001-test")
        assert exported is not None
        data = json.loads(exported)

        # Delete and re-import
        storage.delete_feature("001-test")
        assert storage.get_feature("001-test") is None

        # Import
        result = storage.import_feature(exported)
        assert result["success"]

        # Verify
        feature = storage.get_feature("001-test")
        assert feature is not None
        assert feature["spec"]["title"] == "Test"


class TestValidation:
    """Tests for ID validation, enum validation, allowlists, and overwrite guards."""

    def test_invalid_feature_id_rejected_on_create(self, storage):
        """Path-traversal and unsafe IDs must be rejected."""
        storage.init_structure()
        for bad_id in ["../escape", "a/b", "a\\b", ".hidden", "", "has space", "a;b"]:
            result = storage.create_feature(feature_id=bad_id, title="x", description="y")
            assert result["success"] is False, f"expected rejection for {bad_id!r}"
            assert "error" in result

    def test_valid_feature_id_accepted(self, storage):
        storage.init_structure()
        result = storage.create_feature(feature_id="001-user-auth", title="x", description="y")
        assert result["success"] is True

    def test_delete_traversal_rejected(self, storage):
        """delete_feature must not rmtree outside specs."""
        storage.init_structure()
        result = storage.delete_feature("../etc")
        assert result["success"] is False
        assert "error" in result

    def test_delete_non_draft_rejected(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.update_spec_status("001-test", "ready")
        result = storage.delete_feature("001-test")
        assert result["success"] is False
        assert "draft" in result["error"]

    def test_create_feature_duplicate_rejected(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        result = storage.create_feature("001-test", "Test2", "desc2")
        assert result["success"] is False
        assert "already exists" in result["error"]

    def test_invalid_priority_rejected(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        result = storage.add_requirement(
            feature_id="001-test", req_id="REQ-001", title="r",
            description="d", priority="urgent"
        )
        assert result["success"] is False
        assert "priority" in result["error"]

    def test_invalid_category_rejected(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        result = storage.add_requirement(
            feature_id="001-test", req_id="REQ-001", title="r",
            description="d", category="perf"
        )
        assert result["success"] is False

    def test_invalid_task_status_rejected(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.create_tasks("001-test", [{"id": "TASK-001", "title": "t"}])
        result = storage.update_task_status("001-test", "TASK-001", "finished")
        assert result["success"] is False
        assert "status" in result["error"]

    def test_duplicate_requirement_rejected(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.add_requirement("001-test", "REQ-001", "r", "d")
        result = storage.add_requirement("001-test", "REQ-001", "r", "d")
        assert result["success"] is False

    def test_update_spec_allowlist(self, storage):
        """update_spec must ignore id/created_at/status and allow allowed fields."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        ok = storage.update_spec("001-test", {
            "title": "New Title",
            "description": "New desc",
            "tech_stack": ["Python"],
            "constraints": ["fast"],
            "id": "HACKED",
            "created_at": "1970",
            "status": "completed",
        })
        assert ok is True
        feature = storage.get_feature("001-test")
        spec = feature["spec"]
        assert spec["title"] == "New Title"
        assert spec["description"] == "New desc"
        assert spec["tech_stack"] == ["Python"]
        # protected fields untouched
        assert spec["id"] == "001-test"
        assert spec["status"] == "draft"  # NOT completed
        assert spec["created_at"] != "1970"

    def test_update_requirement(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.add_requirement("001-test", "REQ-001", "Login", "d", priority="medium")
        result = storage.update_requirement("001-test", "REQ-001", {"priority": "high", "title": "Sign in"})
        assert result["success"] is True
        feature = storage.get_feature("001-test")
        req = feature["spec"]["requirements"][0]
        assert req["priority"] == "high"
        assert req["title"] == "Sign in"

    def test_add_task(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.create_tasks("001-test", [{"id": "TASK-001", "title": "first"}])
        result = storage.add_task("001-test", title="extra", dependencies=["TASK-001"])
        assert result["success"] is True
        assert result["task"]["id"] == "TASK-002"
        tasks = storage.get_tasks("001-test")
        assert len(tasks["tasks"]) == 2
        assert tasks["summary"]["total"] == 2

    def test_create_tasks_overwrite_guard(self, storage):
        """Re-creating tasks with progress must be refused without overwrite."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.create_tasks("001-test", [{"id": "TASK-001", "title": "t"}])
        storage.update_task_status("001-test", "TASK-001", "in_progress")
        result = storage.create_tasks("001-test", [{"id": "TASK-001", "title": "t2"}])
        assert result["success"] is False
        assert "progress" in result["error"] or "overwrite" in result["error"]

    def test_create_tasks_overwrite_preserves_progress(self, storage):
        """With overwrite=True, matching task IDs keep their progress."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.create_tasks("001-test", [
            {"id": "TASK-001", "title": "t1"},
            {"id": "TASK-002", "title": "t2"},
        ])
        storage.update_task_status("001-test", "TASK-001", "completed")
        result = storage.create_tasks("001-test", [
            {"id": "TASK-001", "title": "t1-redone"},
            {"id": "TASK-003", "title": "t3"},
        ], overwrite=True)
        assert result["success"] is True
        tasks = storage.get_tasks("001-test")
        by_id = {t["id"]: t for t in tasks["tasks"]}
        assert by_id["TASK-001"]["status"] == "completed"  # preserved
        assert by_id["TASK-003"]["status"] == "pending"  # new
        assert "TASK-002" not in by_id  # replaced

    def test_import_overwrite_guard(self, storage):
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        exported = storage.export_feature("001-test")
        result = storage.import_feature(exported, overwrite=False)
        assert result["success"] is False
        assert "overwrite" in result["error"]
        result2 = storage.import_feature(exported, overwrite=True)
        assert result2["success"] is True

    def test_review_does_not_complete(self, storage):
        """An approved review must set status to 'review', not 'completed'."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        storage.update_spec_status("001-test", "review")
        result = storage.create_review("001-test", approved=True, feedback=["good"])
        assert result["success"] is True
        assert result["approved"] is True
        feature = storage.get_feature("001-test")
        assert feature["type"] == "active"  # still active, not archived
        assert feature["spec"]["status"] == "review"  # NOT completed

    def test_list_features_handles_missing_dirs(self, storage):
        """list_features must not crash when specs/ doesn't exist yet."""
        assert storage.list_features() == []

    def test_list_features_orders_by_updated_at(self, storage):
        storage.init_structure()
        storage.create_feature("001-old", "Old", "d")
        # create second, then bump the first's updated_at so it becomes most recent
        storage.create_feature("002-new", "New", "d")
        # touch 001-old by adding a requirement (updates updated_at)
        storage.add_requirement("001-old", "REQ-001", "r", "d")
        features = storage.list_features()
        assert features[0]["id"] == "001-old"
        # updated_at present now
        assert "updated_at" in features[0]

    def test_get_current_feature(self, storage):
        storage.init_structure()
        storage.create_feature("001-a", "A", "d")
        storage.create_feature("002-b", "B", "d")
        storage.add_requirement("001-a", "REQ-001", "r", "d")  # bump 001-a
        current = storage.get_current_feature()
        assert current is not None
        assert current["id"] == "001-a"

    def test_get_feature_rejects_traversal(self, storage):
        storage.init_structure()
        assert storage.get_feature("../etc") is None

    def test_atomic_write_does_not_corrupt(self, storage, temp_dir, monkeypatch):
        """If a write fails mid-way, the existing file must be untouched."""
        storage.init_structure()
        storage.create_feature("001-test", "Test", "desc")
        spec_file = storage.active_path / "001-test" / "spec.json"
        original = spec_file.read_text()

        # Force os.replace to fail and ensure original file is intact
        import spec_coding.storage as st_mod
        real_replace = st_mod.os.replace
        call_count = {"n": 0}
        def boom(*a, **k):
            call_count["n"] += 1
            raise OSError("simulated disk full")
        monkeypatch.setattr(st_mod.os, "replace", boom)
        result = storage.add_requirement("001-test", "REQ-001", "r", "d")
        assert result["success"] is False
        # original spec.json untouched
        assert spec_file.read_text() == original
        # no leftover .tmp files
        leftover = list((storage.active_path / "001-test").glob(".*.tmp"))
        assert leftover == []
        assert call_count["n"] == 1


class TestCompression:
    """Tests for TOON compression."""

    def test_compression_imports(self):
        """Test that compression module imports correctly."""
        from spec_coding.compression import encode, encode_compact, estimate_token_savings
        assert callable(encode)
        assert callable(encode_compact)
        assert callable(estimate_token_savings)

    def test_basic_compression(self):
        """Test basic TOON encoding."""
        from spec_coding.compression import encode, estimate_token_savings
        import json

        data = {
            "id": "001",
            "title": "Test",
            "items": [
                {"id": "1", "name": "First"},
                {"id": "2", "name": "Second"}
            ]
        }

        json_str = json.dumps(data, indent=2)
        toon_str = encode(data)

        # TOON should be shorter
        assert len(toon_str) < len(json_str)

        # Should have token savings
        savings = estimate_token_savings(json_str, toon_str)
        assert savings["percent_reduction"] > 20  # At least 20% reduction

    def test_compact_format(self):
        """Test compact TOON format."""
        from spec_coding.compression import encode_compact

        data = {"name": "Test", "count": 42}
        result = encode_compact(data)

        # Compact format uses tabs
        assert "name:" in result
        assert "Test" in result
        assert "count:" in result


class TestServerLayer:
    """Tests for the FastMCP tool wrappers (project targeting, format, validation)."""

    def test_set_project_and_init(self, temp_dir):
        import spec_coding.server as server
        target = os.path.join(temp_dir, "myrepo", "specs")
        out = server.spec_set_project(path=target, format="json")
        data = json.loads(out)
        assert data["success"] is True
        assert data["specs_dir"] == os.path.abspath(target)
        # subsequent calls operate on that dir
        init = json.loads(server.spec_init(format="json"))
        assert init["success"] is True
        assert os.path.isdir(target)

    def test_format_json_vs_toon(self, temp_dir):
        import spec_coding.server as server
        server.set_specs_dir(os.path.join(temp_dir, "specs"))
        server.spec_init(format="json")
        server.spec_create(feature_id="001-x", title="X", description="d", format="json")
        as_json = server.spec_get(feature_id="001-x", format="json")
        as_toon = server.spec_get(feature_id="001-x", format="toon")
        # JSON output must parse; TOON output must differ and be smaller
        parsed = json.loads(as_json)
        assert parsed["success"] is True
        assert len(as_toon) < len(as_json)

    def test_set_status_rejects_completed(self, temp_dir):
        import spec_coding.server as server
        server.set_specs_dir(os.path.join(temp_dir, "specs"))
        server.spec_init(format="json")
        server.spec_create(feature_id="001-x", title="X", description="d", format="json")
        out = json.loads(server.spec_set_status(feature_id="001-x", status="completed", format="json"))
        assert out["success"] is False
        assert "spec_complete" in out["error"]
        # a valid status works
        out2 = json.loads(server.spec_set_status(feature_id="001-x", status="in_progress", format="json"))
        assert out2["success"] is True

    def test_set_status_rejects_unknown(self, temp_dir):
        import spec_coding.server as server
        server.set_specs_dir(os.path.join(temp_dir, "specs"))
        server.spec_init(format="json")
        server.spec_create(feature_id="001-x", title="X", description="d", format="json")
        out = json.loads(server.spec_set_status(feature_id="001-x", status="banana", format="json"))
        assert out["success"] is False

    def test_create_surfaces_storage_error(self, temp_dir):
        """spec_create must report failure (not claim success) when the feature exists."""
        import spec_coding.server as server
        server.set_specs_dir(os.path.join(temp_dir, "specs"))
        server.spec_init(format="json")
        server.spec_create(feature_id="001-x", title="X", description="d", format="json")
        out = json.loads(server.spec_create(feature_id="001-x", title="X2", description="d2", format="json"))
        assert out["success"] is False
        assert "already exists" in out["error"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
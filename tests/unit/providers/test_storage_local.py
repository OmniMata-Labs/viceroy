"""Unit tests for scripts/providers/storage/local.py."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent / "scripts"))

from providers.storage.local import LocalStorageProvider


@pytest.fixture
def local_provider(tmp_storage_root: Path) -> LocalStorageProvider:
    """Create a LocalStorageProvider with a temp root directory."""
    return LocalStorageProvider({"root": str(tmp_storage_root), "compress": False})


@pytest.fixture
def compressed_provider(tmp_storage_root: Path) -> LocalStorageProvider:
    """Create a compressed LocalStorageProvider."""
    return LocalStorageProvider({"root": str(tmp_storage_root), "compress": True})


@pytest.fixture
def sample_workspace(tmp_path: Path) -> Path:
    """Create a sample workspace directory with test files."""
    ws_dir = tmp_path / "workspace_source"
    ws_dir.mkdir()
    (ws_dir / "output.txt").write_text("hello world")
    sub = ws_dir / "subdir"
    sub.mkdir()
    (sub / "nested.txt").write_text("nested content")
    return ws_dir


class TestStore:
    def test_store_creates_output_directory(
        self, local_provider: LocalStorageProvider, sample_workspace: Path
    ):
        local_provider.store("task-001", sample_workspace)
        stored = Path(local_provider.root) / "task-001"
        assert stored.exists()
        assert stored.is_dir()
        assert (stored / "output.txt").read_text() == "hello world"

    def test_store_with_compress_creates_archive(
        self, compressed_provider: LocalStorageProvider, sample_workspace: Path
    ):
        compressed_provider.store("task-002", sample_workspace)
        archive = Path(compressed_provider.root) / "task-002.tar.gz"
        assert archive.exists()
        assert archive.is_file()

    def test_store_returns_location_string(
        self, local_provider: LocalStorageProvider, sample_workspace: Path
    ):
        result = local_provider.store("task-003", sample_workspace)
        assert isinstance(result, str)
        assert "task-003" in result


class TestRetrieve:
    def test_retrieve_uncompressed(
        self, local_provider: LocalStorageProvider, sample_workspace: Path, tmp_path: Path
    ):
        local_provider.store("task-010", sample_workspace)
        dest = tmp_path / "retrieved"
        result = local_provider.retrieve("task-010", dest)
        assert result is True
        assert (dest / "output.txt").read_text() == "hello world"

    def test_retrieve_decompresses_archive(
        self, compressed_provider: LocalStorageProvider, sample_workspace: Path, tmp_path: Path
    ):
        compressed_provider.store("task-011", sample_workspace)
        dest = tmp_path / "retrieved"
        result = compressed_provider.retrieve("task-011", dest)
        assert result is True
        # Files should be extracted from the archive
        assert dest.exists()

    def test_retrieve_nonexistent_returns_false(
        self, local_provider: LocalStorageProvider, tmp_path: Path
    ):
        dest = tmp_path / "empty"
        result = local_provider.retrieve("nonexistent", dest)
        assert result is False


class TestDelete:
    def test_delete_removes_entire_workspace_directory(
        self, local_provider: LocalStorageProvider, sample_workspace: Path
    ):
        local_provider.store("task-020", sample_workspace)
        assert local_provider.exists("task-020") is True
        result = local_provider.delete("task-020")
        assert result is True
        assert local_provider.exists("task-020") is False

    def test_delete_nonexistent_returns_false(
        self, local_provider: LocalStorageProvider
    ):
        result = local_provider.delete("nonexistent")
        assert result is False


class TestExists:
    def test_exists_returns_true_for_stored(
        self, local_provider: LocalStorageProvider, sample_workspace: Path
    ):
        local_provider.store("task-030", sample_workspace)
        assert local_provider.exists("task-030") is True

    def test_exists_returns_false_for_unknown(
        self, local_provider: LocalStorageProvider
    ):
        assert local_provider.exists("unknown-task") is False


class TestGetSizeBytes:
    def test_get_size_bytes_recurses_subdirectories(
        self, local_provider: LocalStorageProvider, sample_workspace: Path
    ):
        local_provider.store("task-040", sample_workspace)
        size = local_provider.get_size_bytes("task-040")
        assert size > 0
        # output.txt (11 bytes) + nested.txt (14 bytes) = 25+ bytes
        assert size >= 25

    def test_get_size_bytes_returns_zero_for_missing(
        self, local_provider: LocalStorageProvider
    ):
        size = local_provider.get_size_bytes("nonexistent")
        assert size == 0


class TestListWorkspaces:
    def test_list_workspaces_returns_stored_ids(
        self, local_provider: LocalStorageProvider, sample_workspace: Path
    ):
        local_provider.store("task-a", sample_workspace)
        local_provider.store("task-b", sample_workspace)
        workspaces = local_provider.list_workspaces()
        assert "task-a" in workspaces
        assert "task-b" in workspaces

    def test_list_workspaces_empty(self, local_provider: LocalStorageProvider):
        workspaces = local_provider.list_workspaces()
        assert workspaces == []


class TestHealthCheck:
    def test_health_check_succeeds_with_writable_root(
        self, local_provider: LocalStorageProvider
    ):
        healthy, message = local_provider.health_check()
        assert healthy is True
        assert message == "ok"

    def test_health_check_fails_on_unwritable_root(self, tmp_path: Path):
        readonly_dir = tmp_path / "readonly"
        readonly_dir.mkdir()
        provider = LocalStorageProvider({"root": str(readonly_dir)})
        # Make the directory unwritable
        os.chmod(readonly_dir, 0o444)
        try:
            healthy, message = provider.health_check()
            assert healthy is False
            assert "not writable" in message.lower()
        finally:
            os.chmod(readonly_dir, 0o755)

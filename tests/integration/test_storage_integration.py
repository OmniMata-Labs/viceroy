"""Integration tests for S3 storage provider with real MinIO."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "scripts"))


@pytest.mark.integration
class TestS3RoundTrip:
    def test_s3_round_trip_preserves_file_tree(self, s3_provider, tmp_path: Path):
        """Store a directory tree in S3, retrieve it, and verify contents match."""
        # Create source directory with nested structure
        source = tmp_path / "source"
        source.mkdir()
        (source / "readme.txt").write_text("Hello from Viceroy")
        sub = source / "outputs"
        sub.mkdir()
        (sub / "result.json").write_text('{"status": "ok"}')
        (sub / "data.csv").write_text("a,b,c\n1,2,3")

        # Store
        task_id = "integration-test-001"
        s3_provider.store(task_id, source)

        # Verify exists
        assert s3_provider.exists(task_id) is True

        # Verify size
        size = s3_provider.get_size_bytes(task_id)
        assert size > 0

        # Retrieve
        dest = tmp_path / "retrieved"
        result = s3_provider.retrieve(task_id, dest)
        assert result is True

        # Verify file contents match
        assert (dest / "readme.txt").read_text() == "Hello from Viceroy"
        assert (dest / "outputs" / "result.json").read_text() == '{"status": "ok"}'
        assert (dest / "outputs" / "data.csv").read_text() == "a,b,c\n1,2,3"

        # Delete
        deleted = s3_provider.delete(task_id)
        assert deleted is True

        # Verify gone
        assert s3_provider.exists(task_id) is False

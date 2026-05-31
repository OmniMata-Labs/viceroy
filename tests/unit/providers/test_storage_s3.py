"""Unit tests for scripts/providers/storage/s3.py (mocked boto3)."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent / "scripts"))


@pytest.fixture
def mock_boto3():
    """Patch boto3 and return the mock client."""
    with patch.dict("sys.modules", {"boto3": MagicMock()}) as mocked:
        import boto3

        mock_client = MagicMock()
        boto3.client.return_value = mock_client
        yield mock_client


@pytest.fixture
def s3_provider(mock_boto3):
    """Create an S3StorageProvider with mocked boto3."""
    # Must import after patching boto3
    from providers.storage.s3 import S3StorageProvider

    provider = S3StorageProvider.__new__(S3StorageProvider)
    provider.bucket = "test-bucket"
    provider.prefix = "workspaces"
    provider.region = "us-east-1"
    provider._client = mock_boto3
    return provider


class TestStore:
    def test_store_uploads_all_files_with_correct_prefix(
        self, s3_provider, tmp_path: Path
    ):
        source = tmp_path / "workspace"
        source.mkdir()
        (source / "file1.txt").write_text("content1")
        sub = source / "sub"
        sub.mkdir()
        (sub / "file2.txt").write_text("content2")

        s3_provider.store("task-001", source)

        upload_calls = s3_provider._client.upload_file.call_args_list
        assert len(upload_calls) == 2

        uploaded_keys = [c[0][2] for c in upload_calls]
        assert any("task-001/file1.txt" in k for k in uploaded_keys)
        assert any("task-001/sub/file2.txt" in k for k in uploaded_keys)


class TestRetrieve:
    def test_retrieve_downloads_preserving_structure(
        self, s3_provider, tmp_path: Path
    ):
        # Mock paginator response
        mock_paginator = MagicMock()
        s3_provider._client.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [
            {
                "Contents": [
                    {"Key": "workspaces/task-002/file.txt"},
                    {"Key": "workspaces/task-002/sub/nested.txt"},
                ]
            }
        ]

        dest = tmp_path / "output"
        result = s3_provider.retrieve("task-002", dest)

        assert result is True
        assert s3_provider._client.download_file.call_count == 2


class TestDelete:
    def test_delete_uses_batch_delete(self, s3_provider):
        mock_paginator = MagicMock()
        s3_provider._client.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [
            {
                "Contents": [
                    {"Key": "workspaces/task-003/f1.txt"},
                    {"Key": "workspaces/task-003/f2.txt"},
                    {"Key": "workspaces/task-003/f3.txt"},
                ]
            }
        ]

        result = s3_provider.delete("task-003")

        assert result is True
        s3_provider._client.delete_objects.assert_called_once()
        delete_arg = s3_provider._client.delete_objects.call_args
        objects = delete_arg[1]["Delete"]["Objects"] if "Delete" in delete_arg[1] else delete_arg[0][0]["Delete"]["Objects"]
        assert len(objects) == 3

    def test_delete_no_objects_returns_false(self, s3_provider):
        mock_paginator = MagicMock()
        s3_provider._client.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [{"Contents": []}]

        result = s3_provider.delete("nonexistent")
        assert result is False


class TestExists:
    def test_exists_returns_false_for_unknown_workspace(self, s3_provider):
        s3_provider._client.list_objects_v2.return_value = {"KeyCount": 0}

        assert s3_provider.exists("unknown-task") is False

    def test_exists_returns_true_for_known_workspace(self, s3_provider):
        s3_provider._client.list_objects_v2.return_value = {"KeyCount": 1}

        assert s3_provider.exists("known-task") is True


class TestHealthCheck:
    def test_health_check_succeeds(self, s3_provider):
        healthy, msg = s3_provider.health_check()
        assert healthy is True
        assert msg == "ok"
        s3_provider._client.head_bucket.assert_called_once_with(Bucket="test-bucket")

    def test_health_check_fails_on_missing_bucket(self, s3_provider):
        s3_provider._client.head_bucket.side_effect = Exception("NoSuchBucket")

        healthy, msg = s3_provider.health_check()
        assert healthy is False
        assert "not accessible" in msg.lower()


class TestGetSizeBytes:
    def test_get_size_bytes_sums_objects(self, s3_provider):
        mock_paginator = MagicMock()
        s3_provider._client.get_paginator.return_value = mock_paginator
        mock_paginator.paginate.return_value = [
            {
                "Contents": [
                    {"Key": "workspaces/task-005/a.txt", "Size": 100},
                    {"Key": "workspaces/task-005/b.txt", "Size": 200},
                ]
            }
        ]

        size = s3_provider.get_size_bytes("task-005")
        assert size == 300

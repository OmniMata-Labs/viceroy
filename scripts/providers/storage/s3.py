"""S3-compatible object storage provider for Viceroy workspaces.

Supports AWS S3, MinIO, Backblaze B2, and any S3-compatible endpoint.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Optional

from providers.registry import storage_provider
from providers.storage.base import StorageProvider

logger = logging.getLogger(__name__)


@storage_provider("s3")
class S3StorageProvider(StorageProvider):
    """Storage provider backed by an S3-compatible object store.

    Configuration keys:
        bucket (str): S3 bucket name.
        prefix (str): Key prefix for all workspace objects. Defaults to ``""``.
        endpoint (str): S3 endpoint URL. Omit for AWS S3.
        credentials.access_key (str): AWS access key ID.
        credentials.secret_key (str): AWS secret access key.
        region (str): AWS region. Defaults to ``"us-east-1"``.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        try:
            import boto3
        except ImportError as exc:
            raise ImportError(
                "boto3 is required for the S3 storage provider. "
                "Install it with: pip install boto3"
            ) from exc

        self.bucket: str = config["bucket"]
        self.prefix: str = config.get("prefix", "")
        self.region: str = config.get("region", "us-east-1")

        client_kwargs: dict[str, Any] = {
            "region_name": self.region,
        }

        endpoint = config.get("endpoint")
        if endpoint:
            client_kwargs["endpoint_url"] = endpoint

        credentials = config.get("credentials", {})
        if credentials:
            client_kwargs["aws_access_key_id"] = credentials.get("access_key", "")
            client_kwargs["aws_secret_access_key"] = credentials.get("secret_key", "")

        self._client = boto3.client("s3", **client_kwargs)

    def _key_prefix(self, task_id: str) -> str:
        """Return the S3 key prefix for a workspace."""
        parts = [p for p in [self.prefix.rstrip("/"), task_id] if p]
        return "/".join(parts) + "/"

    def store(self, task_id: str, source_path: Path) -> str:
        """Upload all files from *source_path* to S3."""
        source_path = Path(source_path)
        prefix = self._key_prefix(task_id)

        for filepath in source_path.rglob("*"):
            if filepath.is_file():
                relative = filepath.relative_to(source_path)
                key = prefix + str(relative)
                self._client.upload_file(str(filepath), self.bucket, key)

        logger.info("Stored workspace %s to s3://%s/%s", task_id, self.bucket, prefix)
        return prefix

    def retrieve(
        self,
        task_id: str,
        destination: Path,
        location_key: Optional[str] = None,
    ) -> bool:
        """Download workspace files from S3 to *destination*."""
        destination = Path(destination)
        prefix = location_key if location_key else self._key_prefix(task_id)

        paginator = self._client.get_paginator("list_objects_v2")
        found = False

        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                found = True
                key = obj["Key"]
                relative = key[len(prefix):]
                if not relative:
                    continue
                local_path = destination / relative
                local_path.parent.mkdir(parents=True, exist_ok=True)
                self._client.download_file(self.bucket, key, str(local_path))

        if found:
            logger.info("Retrieved workspace %s to %s", task_id, destination)
        else:
            logger.warning("Workspace %s not found in S3", task_id)

        return found

    def delete(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> bool:
        """Delete all objects for a workspace from S3."""
        prefix = location_key if location_key else self._key_prefix(task_id)

        paginator = self._client.get_paginator("list_objects_v2")
        deleted_count = 0

        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            objects = page.get("Contents", [])
            if not objects:
                continue

            # Batch delete (max 1000 per request)
            for i in range(0, len(objects), 1000):
                batch = objects[i:i + 1000]
                delete_request = {
                    "Objects": [{"Key": obj["Key"]} for obj in batch],
                    "Quiet": True,
                }
                self._client.delete_objects(
                    Bucket=self.bucket, Delete=delete_request
                )
                deleted_count += len(batch)

        if deleted_count > 0:
            logger.info(
                "Deleted %d objects for workspace %s", deleted_count, task_id
            )
            return True

        logger.warning("No objects found to delete for workspace %s", task_id)
        return False

    def exists(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> bool:
        """Check if any objects exist for a workspace."""
        prefix = location_key if location_key else self._key_prefix(task_id)

        response = self._client.list_objects_v2(
            Bucket=self.bucket, Prefix=prefix, MaxKeys=1
        )
        return response.get("KeyCount", 0) > 0

    def get_size_bytes(
        self,
        task_id: str,
        location_key: Optional[str] = None,
    ) -> int:
        """Return total size of all objects for a workspace."""
        prefix = location_key if location_key else self._key_prefix(task_id)
        paginator = self._client.get_paginator("list_objects_v2")
        total = 0

        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                total += obj.get("Size", 0)

        return total

    def list_workspaces(self) -> list[str]:
        """List all workspace task IDs in this provider."""
        prefix = self.prefix.rstrip("/") + "/" if self.prefix else ""

        response = self._client.list_objects_v2(
            Bucket=self.bucket, Prefix=prefix, Delimiter="/"
        )

        workspaces: list[str] = []
        for common_prefix in response.get("CommonPrefixes", []):
            key = common_prefix["Prefix"]
            # Remove the base prefix and trailing slash
            name = key[len(prefix):].rstrip("/")
            if name:
                workspaces.append(name)

        return sorted(workspaces)

    def health_check(self) -> tuple[bool, str]:
        """Verify the S3 bucket is accessible."""
        try:
            self._client.head_bucket(Bucket=self.bucket)
            return True, "ok"
        except Exception as exc:
            return False, f"S3 bucket not accessible: {exc}"

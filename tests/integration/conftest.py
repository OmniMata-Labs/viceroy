"""Shared fixtures for integration tests.

These fixtures require real service containers (MinIO, PostgreSQL).
Start them with:
    docker compose -f tests/fixtures/docker-compose.yml up -d
"""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


@pytest.fixture(scope="session")
def minio_endpoint() -> str:
    """Return the MinIO endpoint URL from env or default."""
    return os.environ.get("MINIO_ENDPOINT", "http://localhost:9000")


@pytest.fixture(scope="session")
def pg_host() -> str:
    """Return the PostgreSQL host from env or default."""
    return os.environ.get("PG_HOST", "localhost")


@pytest.fixture
def s3_provider(minio_endpoint: str, tmp_path: Path):
    """Create an S3StorageProvider backed by real MinIO.

    Creates a unique test bucket that is cleaned up after the test.
    """
    import boto3

    bucket = f"test-{uuid.uuid4().hex[:8]}"
    client = boto3.client(
        "s3",
        endpoint_url=minio_endpoint,
        aws_access_key_id="minioadmin",
        aws_secret_access_key="minioadmin",
        region_name="us-east-1",
    )
    client.create_bucket(Bucket=bucket)

    from providers.storage.s3 import S3StorageProvider

    provider = S3StorageProvider({
        "endpoint": minio_endpoint,
        "bucket": bucket,
        "prefix": "test-workspaces",
        "credentials": {
            "access_key": "minioadmin",
            "secret_key": "minioadmin",
        },
    })

    yield provider

    # Cleanup: delete all objects and bucket
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket):
        objects = page.get("Contents", [])
        if objects:
            client.delete_objects(
                Bucket=bucket,
                Delete={"Objects": [{"Key": o["Key"]} for o in objects]},
            )
    client.delete_bucket(Bucket=bucket)


@pytest.fixture
def pg_repo(pg_host: str):
    """Create a PostgreSQLRepository backed by real PostgreSQL.

    Creates tables in test_viceroy database and cleans up after.
    """
    try:
        import psycopg2
    except ImportError:
        pytest.skip("psycopg2 not installed")

    from providers.database.postgresql import PostgreSQLRepository

    repo = PostgreSQLRepository({
        "host": pg_host,
        "port": 5432,
        "database": "test_viceroy",
        "credentials": {
            "username": "postgres",
            "password": "test",
        },
    })
    repo.initialize()
    yield repo

    # Cleanup
    conn = repo._get_connection()
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS workspace_access")
    cursor.execute("DROP TABLE IF EXISTS workspaces")
    conn.commit()

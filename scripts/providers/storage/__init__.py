"""Viceroy storage providers package.

Import concrete providers to trigger their registration with the registry.
"""

from providers.storage.local import LocalStorageProvider  # noqa: F401
from providers.storage.s3 import S3StorageProvider  # noqa: F401

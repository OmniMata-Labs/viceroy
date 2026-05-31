"""Viceroy database providers package.

Import concrete providers to trigger their registration with the registry.
"""

from providers.database.sqlite import SQLiteRepository  # noqa: F401
from providers.database.postgresql import PostgreSQLRepository  # noqa: F401

"""Viceroy provider registry.

Decorator-based registry for storage and database providers. Concrete
provider classes self-register by applying the decorator, and business
logic uses only the factory functions to obtain providers.

Usage::

    from providers.registry import storage_provider, get_storage_provider

    @storage_provider("local")
    class LocalStorageProvider(StorageProvider):
        ...

    # In orchestration code:
    ProviderClass = get_storage_provider("local")
    provider = ProviderClass(config)
"""

from __future__ import annotations

from typing import Any, Callable, Type

_STORAGE_PROVIDERS: dict[str, Type[Any]] = {}
_DATABASE_PROVIDERS: dict[str, Type[Any]] = {}


def storage_provider(name: str) -> Callable[[Type[Any]], Type[Any]]:
    """Decorator to register a storage provider class.

    Args:
        name: Short identifier for the provider (e.g. ``"local"``, ``"s3"``).

    Returns:
        The decorated class, unmodified.
    """

    def decorator(cls: Type[Any]) -> Type[Any]:
        _STORAGE_PROVIDERS[name] = cls
        return cls

    return decorator


def database_provider(name: str) -> Callable[[Type[Any]], Type[Any]]:
    """Decorator to register a database provider class.

    Args:
        name: Short identifier (e.g. ``"sqlite"``, ``"postgresql"``).

    Returns:
        The decorated class, unmodified.
    """

    def decorator(cls: Type[Any]) -> Type[Any]:
        _DATABASE_PROVIDERS[name] = cls
        return cls

    return decorator


def get_storage_provider(name: str) -> Type[Any]:
    """Look up a registered storage provider by name.

    Args:
        name: The provider identifier.

    Returns:
        The provider class.

    Raises:
        ValueError: If *name* is not registered. The error message lists
            all available providers.
    """
    if name not in _STORAGE_PROVIDERS:
        available = ", ".join(sorted(_STORAGE_PROVIDERS)) or "(none)"
        raise ValueError(
            f"Unknown storage provider: {name!r}. "
            f"Available providers: {available}"
        )
    return _STORAGE_PROVIDERS[name]


def get_database_provider(name: str) -> Type[Any]:
    """Look up a registered database provider by name.

    Args:
        name: The provider identifier.

    Returns:
        The provider class.

    Raises:
        ValueError: If *name* is not registered. The error message lists
            all available providers.
    """
    if name not in _DATABASE_PROVIDERS:
        available = ", ".join(sorted(_DATABASE_PROVIDERS)) or "(none)"
        raise ValueError(
            f"Unknown database provider: {name!r}. "
            f"Available providers: {available}"
        )
    return _DATABASE_PROVIDERS[name]

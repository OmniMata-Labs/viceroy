"""Viceroy runtime configuration loader.

Loads config.yml and versions.yml, resolves secrets, instantiates providers,
and returns a RuntimeConfig dataclass used by all orchestration code.

Usage::

    from config import load

    runtime = load(Path("config.yml"), Path("versions.yml"))
    # runtime.tiers["primary"] is a StorageProvider
    # runtime.repository is a WorkspaceRepository
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from config_loader import load_raw
from models import Policy

logger = logging.getLogger(__name__)


@dataclass
class RuntimeConfig:
    """Fully resolved runtime configuration.

    All providers are instantiated and ready to use. All secrets are
    resolved. All policies are parsed.
    """

    tiers: dict[str, Any]  # name -> StorageProvider instance
    tier_meta: dict[str, dict[str, Any]]
    tier_order: list[str]
    policies: list[Policy]
    repository: Any  # WorkspaceRepository instance
    pressure_rules: list[dict[str, Any]]
    versions: dict[str, Any]
    raw: dict[str, Any]


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge override into base."""
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _resolve_secrets(obj: Any) -> Any:
    """Replace ``{from_env: VAR}`` patterns with environment variable values.

    Recursively walks the config tree. Raises ``EnvironmentError`` if a
    referenced variable is not set.
    """
    if isinstance(obj, dict):
        if "from_env" in obj and len(obj) == 1:
            var_name = obj["from_env"]
            value = os.environ.get(var_name)
            if value is None:
                raise EnvironmentError(
                    f"Required environment variable not set: {var_name}. "
                    f"Set it in your secrets file or export it before running Viceroy."
                )
            return value
        return {k: _resolve_secrets(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_resolve_secrets(item) for item in obj]
    return obj


def _resolve_secrets_lenient(obj: Any) -> Any:
    """Like _resolve_secrets but returns empty string for missing env vars.

    Used during validation and generation where secrets may not be set.
    """
    if isinstance(obj, dict):
        if "from_env" in obj and len(obj) == 1:
            var_name = obj["from_env"]
            return os.environ.get(var_name, "")
        return {k: _resolve_secrets_lenient(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_resolve_secrets_lenient(item) for item in obj]
    return obj


def load(
    config_path: Path | str,
    versions_path: Path | str | None = None,
    lenient_secrets: bool = False,
) -> RuntimeConfig:
    """Load and fully resolve a Viceroy configuration.

    Args:
        config_path: Path to config.yml.
        versions_path: Path to versions.yml. Defaults to sibling of config.
        lenient_secrets: If True, missing env vars become empty strings
            instead of raising errors.

    Returns:
        A fully initialized RuntimeConfig.
    """
    config_path = Path(config_path)

    if versions_path is None:
        versions_path = config_path.parent / "versions.yml"
    versions_path = Path(versions_path)

    # Step 1: Load raw config with includes resolved
    raw_config = load_raw(config_path)

    # Step 2: Load and merge versions
    versions = load_raw(versions_path)
    version_overrides = raw_config.get("version_overrides", {})
    if version_overrides:
        versions = _deep_merge(versions, version_overrides)

    # Step 3: Resolve secrets
    resolve_fn = _resolve_secrets_lenient if lenient_secrets else _resolve_secrets
    resolved_config = resolve_fn(raw_config)

    # Step 4: Instantiate storage tier providers
    import providers.storage  # noqa: F401 — trigger registration
    from providers.registry import get_storage_provider

    agent_config = resolved_config.get("agent", {})
    storage_config = agent_config.get("storage", {})
    tier_defs = storage_config.get("tiers", [])

    tiers: dict[str, Any] = {}
    tier_meta: dict[str, dict[str, Any]] = {}
    tier_order: list[str] = []

    for tier_def in tier_defs:
        name = tier_def["name"]
        provider_name = tier_def["provider"]
        tier_config = tier_def.get("config", {})
        metadata = tier_def.get("metadata", {})

        ProviderClass = get_storage_provider(provider_name)
        tiers[name] = ProviderClass(tier_config)
        tier_meta[name] = metadata
        tier_order.append(name)

    # Step 5: Initialize database provider
    import providers.database  # noqa: F401 — trigger registration
    from providers.registry import get_database_provider

    ws_db_config = agent_config.get("workspace_database", {})
    db_provider_name = ws_db_config.get("provider", "sqlite")
    db_config = ws_db_config.get("config", {"path": "/var/lib/viceroy/workspaces.db"})

    DbClass = get_database_provider(db_provider_name)
    repository = DbClass(db_config)
    repository.initialize()

    # Step 6: Parse policies
    policy_defs = storage_config.get("policies", [])
    policies: list[Policy] = []
    for pdef in policy_defs:
        policies.append(
            Policy(
                name=pdef["name"],
                match=pdef.get("match", {}),
                action=pdef.get("action", "retain"),
                to_tier=pdef.get("to_tier"),
            )
        )

    # Step 7: Pressure rules
    pressure_rules = storage_config.get("pressure_response", [])

    return RuntimeConfig(
        tiers=tiers,
        tier_meta=tier_meta,
        tier_order=tier_order,
        policies=policies,
        repository=repository,
        pressure_rules=pressure_rules,
        versions=versions,
        raw=resolved_config,
    )

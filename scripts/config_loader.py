"""Include-aware YAML loader for Viceroy configuration files.

Supports custom YAML tags for composing configuration from multiple files:

- ``!include <path>``          — Include a single file (error if missing).
- ``!include_optional <path>`` — Include a single file (skip if missing).
- ``!include_dir <path>``      — Merge all .yml files in a directory.
- ``!include_glob <pattern>``  — Merge files matching a glob pattern.

Paths are resolved relative to the directory of the file containing the tag.
Circular includes are detected and raise a clear error.

Public API::

    from config_loader import load_raw, load_string

    config = load_raw(Path("config.yml"))
    config = load_string("viceroy:\\n  name: test")
"""

from __future__ import annotations

import glob as globmod
import logging
from pathlib import Path
from typing import Any, Optional

import yaml

logger = logging.getLogger(__name__)


class _IncludeLoader(yaml.SafeLoader):
    """Custom YAML loader with include tag support."""

    _include_stack: list[Path] = []


def _check_circular(filepath: Path) -> None:
    """Raise an error if the file is already in the include stack."""
    resolved = filepath.resolve()
    for entry in _IncludeLoader._include_stack:
        if entry == resolved:
            chain = " -> ".join(
                str(p) for p in _IncludeLoader._include_stack
            )
            raise yaml.YAMLError(
                f"Circular include detected: {chain} -> {resolved}"
            )


def _resolve_path(loader: _IncludeLoader, relative: str) -> Path:
    """Resolve a path relative to the current file being loaded."""
    if _IncludeLoader._include_stack:
        base_dir = _IncludeLoader._include_stack[-1].parent
    else:
        base_dir = Path.cwd()
    return (base_dir / relative).resolve()


def _load_file(filepath: Path) -> Any:
    """Load a YAML file with include support, tracking the include stack."""
    resolved = filepath.resolve()
    _check_circular(resolved)
    _IncludeLoader._include_stack.append(resolved)
    try:
        with open(resolved) as fh:
            return yaml.load(fh, Loader=_IncludeLoader)
    finally:
        _IncludeLoader._include_stack.pop()


def _include(loader: _IncludeLoader, node: yaml.Node) -> Any:
    """Handle ``!include <path>`` — error if missing."""
    relative = loader.construct_scalar(node)
    filepath = _resolve_path(loader, relative)
    if not filepath.exists():
        raise FileNotFoundError(
            f"!include target does not exist: {filepath} "
            f"(referenced from {_IncludeLoader._include_stack[-1]})"
        )
    return _load_file(filepath)


def _include_optional(loader: _IncludeLoader, node: yaml.Node) -> Any:
    """Handle ``!include_optional <path>`` — skip if missing."""
    relative = loader.construct_scalar(node)
    filepath = _resolve_path(loader, relative)
    if not filepath.exists():
        logger.debug("!include_optional skipping missing file: %s", filepath)
        return None
    return _load_file(filepath)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge *override* into *base*, returning a new dict."""
    result = dict(base)
    for key, value in override.items():
        if (
            key in result
            and isinstance(result[key], dict)
            and isinstance(value, dict)
        ):
            result[key] = _deep_merge(result[key], value)
        elif (
            key in result
            and isinstance(result[key], list)
            and isinstance(value, list)
        ):
            result[key] = result[key] + value
        else:
            result[key] = value
    return result


def _include_dir(loader: _IncludeLoader, node: yaml.Node) -> Any:
    """Handle ``!include_dir <path>`` — merge all .yml files in directory."""
    relative = loader.construct_scalar(node)
    dirpath = _resolve_path(loader, relative)
    if not dirpath.is_dir():
        raise NotADirectoryError(
            f"!include_dir target is not a directory: {dirpath} "
            f"(referenced from {_IncludeLoader._include_stack[-1]})"
        )
    result: dict[str, Any] = {}
    for yml_file in sorted(dirpath.glob("*.yml")):
        data = _load_file(yml_file)
        if isinstance(data, dict):
            result = _deep_merge(result, data)
        elif isinstance(data, list) and isinstance(result, list):
            result = result + data  # type: ignore[assignment]
        elif data is not None:
            result = data  # type: ignore[assignment]
    return result


def _include_glob(loader: _IncludeLoader, node: yaml.Node) -> Any:
    """Handle ``!include_glob <pattern>`` — merge files matching glob."""
    pattern = loader.construct_scalar(node)
    if _IncludeLoader._include_stack:
        base_dir = _IncludeLoader._include_stack[-1].parent
    else:
        base_dir = Path.cwd()
    full_pattern = str(base_dir / pattern)
    result: dict[str, Any] = {}
    for match in sorted(globmod.glob(full_pattern)):
        filepath = Path(match).resolve()
        data = _load_file(filepath)
        if isinstance(data, dict):
            result = _deep_merge(result, data)
        elif isinstance(data, list):
            if isinstance(result, dict) and not result:
                result = data  # type: ignore[assignment]
            elif isinstance(result, list):
                result = result + data  # type: ignore[assignment]
        elif data is not None:
            result = data  # type: ignore[assignment]
    return result


# Register constructors
_IncludeLoader.add_constructor("!include", _include)
_IncludeLoader.add_constructor("!include_optional", _include_optional)
_IncludeLoader.add_constructor("!include_dir", _include_dir)
_IncludeLoader.add_constructor("!include_glob", _include_glob)


def load_raw(config_path: Path | str) -> dict[str, Any]:
    """Load a YAML configuration file with include resolution.

    Args:
        config_path: Path to the root configuration file.

    Returns:
        The fully-resolved configuration dictionary.
    """
    config_path = Path(config_path).resolve()
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    _IncludeLoader._include_stack = []
    _IncludeLoader._include_stack.append(config_path)
    try:
        with open(config_path) as fh:
            result = yaml.load(fh, Loader=_IncludeLoader)
    finally:
        _IncludeLoader._include_stack = []

    return result if result is not None else {}


def load_string(
    content: str,
    root: Optional[Path | str] = None,
) -> dict[str, Any]:
    """Load YAML configuration from a string.

    Args:
        content: YAML content to parse.
        root: Directory used to resolve relative include paths.
            Defaults to the current working directory.

    Returns:
        The parsed configuration dictionary.
    """
    if root is not None:
        root_path = Path(root).resolve()
    else:
        root_path = Path.cwd()

    # Set up a fake file path for include resolution
    fake_path = root_path / "__inline__.yml"
    _IncludeLoader._include_stack = [fake_path]
    try:
        result = yaml.load(content, Loader=_IncludeLoader)
    finally:
        _IncludeLoader._include_stack = []

    return result if result is not None else {}

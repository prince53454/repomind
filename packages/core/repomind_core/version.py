"""Package version lookup used by health and diagnostic responses."""

from __future__ import annotations

from importlib import metadata


def get_package_version(distribution: str) -> str:
    """Return the installed version, or a clear unknown marker in source-only runs."""

    try:
        return metadata.version(distribution)
    except metadata.PackageNotFoundError:
        return "0.0.0+unknown"

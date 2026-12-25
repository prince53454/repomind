"""RepoMind FastAPI control-plane foundation."""

from repomind_core.version import get_package_version

__version__ = get_package_version("repomind-api")

__all__ = ["__version__"]

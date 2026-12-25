"""Module docstring."""

import os
from pathlib import Path

_ROOT = Path(os.getcwd())


class Animal:
    """An animal."""

    species: str = "unknown"

    def speak(self, volume: int = 1) -> str:
        """Speak."""
        return "noise"

    @staticmethod
    def kind() -> str:
        return "animal"


def greet(name: str) -> str:
    """Greet someone."""
    return f"hi {name}"


def helper(x, y):
    result = x + y
    greet("x")
    return result


VALUE = 42

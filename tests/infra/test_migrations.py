"""Static Alembic configuration checks that do not need a live database."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_alembic_has_one_head_and_the_baseline_revision() -> None:
    config = Config(str(REPO_ROOT / "apps" / "api" / "alembic.ini"))
    script = ScriptDirectory.from_config(config)

    assert script.get_heads() == ["0009_bound_fts_index"]
    revisions = list(script.walk_revisions())
    assert len(revisions) == 9
    assert revisions[0].revision == "0009_bound_fts_index"

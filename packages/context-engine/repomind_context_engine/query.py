"""Query understanding for context engineering."""

from __future__ import annotations

import re

from .types import QueryIntent

_TEST_KEYWORDS = {"test", "tests", "spec", "specs"}
_HISTORY_KEYWORDS = {"history", "commit", "changed", "recent", "blame", "when"}
_ERROR_KEYWORDS = {"error", "exception", "traceback", "failure", "bug", "crash"}
_DEP_KEYWORDS = {"dependency", "dependencies", "import", "imports", "caller", "callees", "impact"}


def understand_query(query: str) -> QueryIntent:
    intent = QueryIntent(raw=query)
    # identifiers: camelCase / snake_case / dotted
    for match in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", query):
        if (
            len(match) > 2
            and match not in intent.keywords
            and ("_" in match or (match[0].isupper() and len(match) > 3) or match.isidentifier())
            and match not in intent.identifiers
        ):
            intent.identifiers.append(match)
    tokens = re.findall(r"[A-Za-z0-9_]+", query.lower())
    intent.keywords = [t for t in tokens if len(t) > 2]
    low = query.lower()
    intent.wants_tests = any(k in low for k in _TEST_KEYWORDS)
    intent.wants_history = any(k in low for k in _HISTORY_KEYWORDS)
    intent.wants_errors = any(k in low for k in _ERROR_KEYWORDS)
    intent.wants_dependencies = any(k in low for k in _DEP_KEYWORDS)
    return intent

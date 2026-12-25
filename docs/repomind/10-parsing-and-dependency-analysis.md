# 10. Code Parsing and Dependency Analysis

| Field | Value |
| --- | --- |
| Status | Planned design. No parser, query or resolver exists. |
| Version | 0.1 |
| Core tool | Tree-sitter with per-language grammars and queries |
| Related | [07 Data Model](07-data-model.md), [09 Ingestion](09-repository-ingestion.md), [11 Retrieval](11-hybrid-retrieval.md), [19 Risks](19-risks-limitations-tradeoffs.md) |

## 1. What this layer does and does not do

Tree-sitter produces syntax trees quickly and tolerates syntax errors. It does
not type-check code, resolve dynamic dispatch or prove whole-program behavior.
RepoMind combines syntax facts with import resolution and conservative name
resolution. Every dependency edge carries a source and a confidence value.

The layer produces:

- Files, languages and parse status.
- Symbols with qualified names, kinds, signatures and line ranges.
- Parse facts: imports, call sites, inheritance, references and exports.
- Edges between files, symbols and external packages.
- Test-to-code and configuration links.
- Code-aware chunks for retrieval.

It does not produce:

- Type information or inferred generic types.
- Runtime call graphs for reflection, monkeypatching, dependency injection,
  dynamic imports or code generated at runtime.
- Cross-repository or cross-service dependencies.
- Data-flow, taint or control-flow analysis.
- Proof that a call edge is the only possible target.

Those limits are stated in graph responses through source, confidence and
"not captured" categories. The UI must not present heuristic edges as exact.

## 2. Language support

| Tier | Languages | v1 capability | Limits |
| --- | --- | --- | --- |
| Tier 1: full analysis | Python | Symbols, imports, calls, inheritance, references, tests, pytest config links, execution adapter. | Dynamic features unresolved; call edges heuristic when target is ambiguous. |
| Tier 1: analysis only | TypeScript, JavaScript | Symbols, imports and exports, calls, inheritance, references, test links for common frameworks, package and TypeScript config links. | No execution adapter in v1. No full type checker. JSX and TSX supported syntactically. |
| Tier 2: syntax only (optional grammars) | Go, Java, Rust, Ruby, C#, C/C++ and others with maintained Tree-sitter grammars | Files, definitions, imports and basic containment with low-complexity heuristics. No call or test mapping unless a grammar package adds it. | Disabled by default except for grammars shipped and tested with the release. |
| Fallback | Other text files and docs | Redacted text chunks, no symbols. | No dependency edges. |

The language registry declares each language's grammar, parser version, query
pack, module resolver, test detector and chunker rules. A pipeline version
includes the registry entries that were active.

## 3. Parsing pipeline

```text
included file bytes
   -> language detection
   -> Tree-sitter parse (child process with limits)
   -> query pack: definitions, imports, calls, inheritance, references, tests
   -> symbols and parse facts
   -> store parse facts artifact + symbols + chunks
   -> snapshot link stage: load all facts -> module map -> resolve edges
   -> dependency_edges rows with source and confidence
```

### 3.1 Language detection

- Extension map is the primary signal, with special filenames such as
  `Dockerfile`, `Makefile` and config names handled separately.
- Shebang lines and content patterns resolve ambiguous extensions and
  extensionless scripts.
- A file with a known extension but unparsable content stays in that language
  and is marked `parse_failed`, with a fallback chunk.
- Minified files, very long single lines and generated banners are flagged as
  generated before parsing.

### 3.2 Tree-sitter parsing

- Parsing runs per file in a child process with a memory cap, CPU cap and wall
  timeout. A crash or timeout marks the file `parse_failed` and never fails the
  whole worker.
- Each language has a pinned query pack with named captures. Queries extract
  syntax nodes; they do not contain business logic.
- The parser records syntax error nodes and their ranges. A file with errors
  still yields valid symbols and facts from the parts that parsed. Its
  `parse_status` is `partial`.
- Raw syntax trees are not persisted. They are large, version-specific and
  not useful for later queries once facts are extracted.

### 3.3 Parse facts artifact

For each file, the parser writes a compact JSON record containing:

- Schema version, language, parser and query-pack versions, and file path.
- Imports: module or path text, imported names, aliases, relative level,
  import kind (static, dynamic, require, re-export) and line.
- Exports and visibility markers.
- Call sites: callee expression chain, argument count where syntactically
  known, enclosing symbol, line and column.
- Inheritance and mixin base expressions with enclosing class.
- References: identifier names used outside definitions, with enclosing symbol.
- Test markers: framework decorators, test functions, fixture declarations and
  parameterization hints.
- Config hints: package roots, test paths, framework markers.

The artifact is stored in object storage under the organization prefix. The
file row stores its content hash. Facts are content-addressed, so unchanged
files can reuse the same artifact across snapshots within one organization.
They are never shared across organizations.

### 3.4 Symbols

Symbol extraction rules:

- A module symbol covers each included file in a parsed language. Its
  qualified name is derived from the repository-relative module path.
- Classes, functions, methods, interfaces, type aliases, constants and
  top-level variables become symbols when the query pack can identify them
  reliably. Nested functions become child symbols.
- Test functions and fixtures get `is_test = true` and kind `test` or
  `fixture`.
- Line ranges cover the whole definition including decorators where the
  grammar attaches them to the definition node.
- Signatures are reconstructed from the declaration header, not from free
  text generation. Docstrings are extracted when the grammar exposes them.
- Visibility comes from syntax, such as leading underscores in Python,
  `export` in TypeScript or module-private declarations. It is a hint, not a
  full language semantic rule.

Qualified name conventions:

| Language | Convention | Example |
| --- | --- | --- |
| Python | Dotted module path from detected source root, then class and function names. | `payments.refunds.RefundService.calculate` |
| TypeScript / JavaScript | Repository-relative module path without extension, then class or function path. Index files collapse to the directory name. | `src/billing/invoice.computeTotal` |
| Tier 2 | Language-native containment joined with `.` where reliable, otherwise file path plus local name. | `pkg/service.Type.Method` |

Symbols are snapshot-scoped. There is no cross-snapshot symbol identity in v1.
Copy-on-write during refresh creates new IDs; tests and edges always reference
symbols from the same snapshot.

## 4. Import and module resolution

Module resolution turns raw import strings into local files or external
packages. It runs in the link stage across the full snapshot.

### 4.1 Python

- Determine source roots from `pyproject.toml`, `setup.cfg`, `tox.ini`,
  `src/` layout, top-level packages and test roots. Multiple roots are allowed.
- Map `a/b/c.py` to `a.b.c`; `a/b/__init__.py` maps to `a.b` and also exposes
  its members. Namespace packages without `__init__.py` are supported by
  directory mapping.
- Resolve absolute imports against source roots and the standard library or
  installed package names known from manifests. Resolve relative imports with
  the level and package context.
- Resolve `from x import y` to a module `x` and, when possible, symbol `y` in
  that module or a re-exported name from `x/__init__.py`.
- Resolve `import x.y as z` to module `x.y`. Attribute calls such as `z.func()`
  try to resolve `func` in the module's exported symbols and its re-exports.
- Unresolved local-looking imports, such as a missing module under a source
  root, are recorded as unresolved edges with a note. They are not silently
  treated as external packages.
- Distribution names in `requirements.txt`, `pyproject.toml`, lock files and
  setup files map to known external packages. Import name to distribution name
  is not always one-to-one; unknown names stay external text.

### 4.2 TypeScript and JavaScript

- Resolve relative imports with extension probing: exact file, `.ts`, `.tsx`,
  `.js`, `.jsx`, `.mjs`, `.cjs`, then directory `index` variants.
- Resolve non-relative imports through workspace package declarations in
  `package.json` where present, then path aliases from `tsconfig.json` or
  `jsconfig.json` when the file is statically readable. Compiler plugin and
  runtime resolver behavior is not emulated.
- Map barrel re-exports (`export ... from`) to target files and symbols with
  reduced confidence when chains are longer than one hop.
- Resolve `require()` with a string literal. Dynamic `require` and computed
  `import()` expressions stay unresolved.
- External packages map to `node_modules` manifests when lock files are
  readable; package contents are skipped, so only the package name is recorded
  as external.

### 4.3 Other languages

Tier 2 languages resolve only obvious same-directory and package-marker
imports. The default is to store import text as an external candidate rather
than guess a local target. Confidence is low.

## 5. Symbol and call resolution

After module resolution, the link stage resolves symbol targets:

1. **Definition lookup:** build an index by file, qualified name, simple name
   and export status.
2. **Import-aware lookup:** for a name used in a file, follow that file's
   imports and aliases first. If the import resolves to a local module and the
   module exports the name, link to that symbol.
3. **Lexical containment:** resolve `self.method()` in Python or `this.method()`
   in TypeScript to the enclosing class's method when the class is known. If a
   subclass can override the method, add candidate edges to known overrides
   when unique, or keep the base edge with reduced confidence.
4. **Qualified chains:** resolve `obj.method()` by the static type or assigned
   constructor only when the syntax makes it clear in the same file. Otherwise
   use a unique-name heuristic: if exactly one callable symbol with that name
   exists in an imported module or in the snapshot, add an edge with heuristic
   source and moderate confidence. If several candidates exist, either add
   separate candidate edges with low confidence or leave the call unresolved
   and record the name as an unresolved reference. Never pick one arbitrarily.
5. **Name-only fallback:** if a called name appears in exactly one included
   file and there are no conflicting imports, add a weak edge. This helps small
   repositories and test helpers. It is clearly marked heuristic.
6. **Inheritance:** link base class expressions to local class symbols when
   resolved imports or unique names identify them. Multiple inheritance adds
   multiple edges. Dynamic base expressions stay unresolved.
7. **References:** link identifier uses that match imported or same-file symbols
   with the same confidence rules as calls. References support retrieval and
   impact analysis, not proof of runtime access.

### 5.1 Confidence model

| Confidence | Source | Meaning | Example |
| --- | --- | --- | --- |
| 1.0 | `parser` | A syntax fact such as containment, import statement or test declaration. | `import payments.refunds` in a file that resolves to `payments/refunds.py`. |
| 0.90 to 0.99 | `resolver` | Resolved through module map and symbol table with explicit import or same-class scope. | `from .refunds import calculate` then `calculate()`. |
| 0.75 to 0.89 | `resolver` | Strong local inference, such as a unique method in an unimported same-file class or a one-hop re-export. | `this.applyDiscount()` inside one class. |
| 0.50 to 0.74 | `heuristic` | Unique-name match, possibly across files, with compatible import context. | A single `parse_invoice` helper in the snapshot called through an unresolved object. |
| 0.30 to 0.49 | `heuristic` | Weak unique-name match, common in tests or dynamic code. Not used as a certain dependency. | Fixture helper with a generic name. |
| Not stored | none | Ambiguous targets with multiple plausible symbols unless stored as separate low-confidence candidates. | `handler()` where five handlers share the name. |

Calibration rules:

- Confidence values are initial estimates from the resolver rules. M1 measures
  empirical precision per bucket on an annotated set and adjusts rule thresholds
  or labels. The calibration record is versioned with the parser pipeline.
- Any edge below 0.5 is hidden by default in the dependency graph view. Users
  can enable it with the confidence filter clearly showing low confidence.
- Agent tools may request low-confidence edges for investigation, but the
  context labels them as uncertain and they cannot be the sole support for a
  root-cause claim.

### 5.2 Dynamic patterns not captured

These patterns remain unresolved or weak in v1:

- Reflection, `getattr`, `setattr`, `eval`, `exec`, metaclasses and dynamic
  class creation.
- Monkeypatching, runtime plugin loading and dependency injection containers.
- Framework routing decorators and convention-based dispatch unless an explicit
  resolver pack links them. Test and config hints are best-effort.
- Computed imports, environment-dependent module selection and generated code.
- Re-exports through complex barrel chains, wildcard exports and conditional
  exports in package manifests.
- Methods resolved only through type inference across files.

The graph can therefore miss real dependencies. Retrieval and investigation
compensate with text search, tests and repository maps, not by inventing edges.

## 6. Test mapping and configuration links

### 6.1 Test detection

- Python: files matching `test_*.py` or `*_test.py`, functions `test_*`,
  classes `Test*`, pytest fixtures, `pytest.mark.parametrize`, and `conftest.py`
  fixtures. unittest classes and methods are also recognized.
- TypeScript and JavaScript: files matching common `*.test.*`, `*.spec.*`
  patterns and `__tests__` directories; `describe`, `it`, `test` calls and
  framework imports for Jest, Vitest, Mocha or Node's test runner. Execution
  support for these comes later and is not claimed in v1.
- Test configuration discovery: `pytest.ini`, `pyproject.toml` pytest sections,
  `setup.cfg`, `tox.ini`, `conftest.py`, `package.json` test scripts and
  `tsconfig.json`. These are read as data, never executed during ingestion.

### 6.2 `tests` and `mocks` edges

Test mapping uses these signals in order:

1. **Direct calls and imports:** test functions that import or call a source
   symbol create `tests` edges from the test symbol to the target with the
   call's confidence.
2. **Fixture graph:** fixtures that call or yield source objects connect the
   tests using those fixtures to the same targets, one hop through the fixture.
3. **Naming convention:** a test name that contains a target symbol name in a
   file importing that target's module gets a moderate-confidence edge.
4. **Module proximity:** tests under a directory that mirrors a package point
   to the package's public symbols at low confidence, for regression selection
   only.
5. **Mocks and patches:** `unittest.mock.patch`, `monkeypatch` and Jest-style
   module mocks create `mocks` edges from the test to the mocked target when
   the target string resolves. These help identify tests affected by a symbol.

File-level `tests` edges also exist from test file to source file. They are
used for regression selection when symbol-level links are incomplete.

### 6.3 `configures` and package links

- A test configuration file gets `configures` edges to test files and test
  directories it governs when those targets can be resolved to files. Examples:
  `conftest.py` to test files under its directory; `pytest.ini` to detected
  test files; `package.json` scripts to detected JS/TS test files.
- Manifest and lock files link to external package names they declare. They do
  not create call edges to package internals, because package source is not
  indexed.
- These edges are hints for regression scope and retrieval. The trusted test
  harness does not read repository test configuration as authority for sandbox
  policy.

## 7. Graph storage and traversal

Edges are stored in `dependency_edges` as described in
[07 Data Model](07-data-model.md). Traversal rules:

- Starting node is a file or symbol from the requested snapshot.
- Depth is limited to 1 or 2 for API and agent queries. Two-hop expansion can
  return up to 200 nodes by default; truncation is explicit.
- Traversal is iterative by level: one SQL query per frontier with indexed
  lookups on `from_*` and `to_*`. This avoids large recursive queries that can
  explode on hub nodes.
- Traversal direction follows the question: callers means reverse `calls`
  edges, callees means forward, impact means reverse `calls`, `inherits` and
  `references`, tests means reverse `tests` edges.
- Every edge records direction, type, source and confidence. Hub nodes are
  capped per level, with highest confidence and nearest type priority first.
- Graph results cannot cross snapshot or organization boundaries. Every query
  includes both scope columns.

## 8. Incremental parsing and reuse

- The parse unit key is `(content_sha256, language, path, parser_version,
  query_pack_version)`. Path is included because Python and TypeScript module
  names and relative imports depend on it.
- If all key parts match a file in a previous organization-owned snapshot, the
  new snapshot copies its symbols and chunks and reuses its parse facts
  artifact by hash. No parser call occurs.
- The link stage loads parse facts for every included file in the new snapshot
  and rebuilds all edges. This keeps cross-file edges correct when a changed
  file alters exports, moves modules or adds imports.
- Edge building is deterministic given facts, resolver version and snapshot.
- If a parser, query pack or resolver version changes, the pipeline version
  changes and all affected files are parsed again. There is no mixing of
  parser versions inside one snapshot.

## 9. Performance and resource controls

| Concern | Control |
| --- | --- |
| Large files | Skip files over the per-file limit; cap syntax node count and query time per file. |
| Parser crashes | Run in child processes with memory and wall-time limits; isolate failures per file. |
| Hub symbols | Cap fan-out per frontier during traversal and expand only the highest-value neighbors. |
| Fact storage | Compress parse-facts JSON; content-address by hash; prune with snapshot data. |
| Indexing throughput | Parse files in parallel across files within a snapshot up to a CPU budget; link stage runs once per snapshot. |
| Edge table size | Store one edge per relationship site, not one per call chain. Deduplicate identical endpoints from the same source line. |
| Memory | Stream facts per file; do not load all syntax trees or whole repositories into one process. |

## 10. Quality evaluation

M1 builds a small annotated corpus for Python and TypeScript/JavaScript from
permissively licensed repositories.

| Metric | What it measures | Method |
| --- | --- | --- |
| Extraction coverage | Included files parsed without failure | Count files, symbols and chunks against a sample. |
| Symbol precision | Extracted symbols are real definitions with correct ranges | Human or script-reviewed sample. |
| Import resolution precision | Resolved import edges point to the intended file or package | Annotated import sample. |
| Call edge precision by confidence bucket | Each confidence range has empirical precision close to its label | Stratified sample per bucket; calibrate thresholds. |
| Call edge recall on curated tasks | Real dependencies needed for benchmark tasks appear within two hops | Gold graph per task; measured in M2 and M5 evaluations. |
| Test mapping recall | Tests that actually cover changed symbols are found | Gold test map for benchmark tasks; impacts regression selection. |
| Crash containment | Malformed files do not crash workers | Fuzz and malformed syntax fixtures. |

Initial targets to measure in M1: symbol precision at least 0.95, Python import
resolution precision at least 0.95 on annotated imports, and call edge precision
at least 0.90 for edges with confidence 0.75 or higher. Recall targets are set
after the baseline measurement because dynamic code limits recall.

## 11. Acceptance checks

1. Python and TypeScript/JavaScript sample repositories produce files, symbols,
   imports, calls, inheritance, test links and config links with source and
   confidence on every edge.
2. A file with deliberate syntax errors is marked `partial` or `failed`, keeps
   a fallback chunk, and does not fail a sibling file.
3. A symlink or submodule never becomes a parsed or executed target.
4. An ambiguous call with several same-named functions does not create a single
   certain edge. It is unresolved or has multiple low-confidence candidates.
5. An incremental refresh after changing one exported Python function updates
   edges from unchanged callers to that function without re-parsing the callers.
6. Rebuilding edges for the same snapshot and resolver version produces the same
   edge set and confidence values.
7. Graph traversal from a hub node respects node and depth limits and reports
   truncation.
8. A test file that patches a symbol has a `mocks` edge and a `tests` edge that
   help regression selection.
9. Confidence calibration results are recorded with the pipeline version.

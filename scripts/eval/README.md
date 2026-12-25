# Evaluation harnesses

These scripts run RepoMind against public benchmark data. They are component checks, not claims of full benchmark scores.

| Script                   | Benchmark                                                | What it measures                                                                                                | Status                                                                                                                 |
| ------------------------ | -------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `bench_swe_verified.py`  | [SWE-bench Verified](https://www.swebench.com/)          | File-level Recall@5/10 and MRR@10 for issue text against the gold patch files of an already ingested repository | Runs against the API search endpoint. It does not apply patches or run tests, so it does not measure issue resolution. |
| `bench_codesearchnet.py` | [CodeSearchNet](https://github.com/github/CodeSearchNet) | Docstring-to-function Recall@1/5/10 and MRR@10 on a sampled Python slice                                        | Uses the offline hash embedding provider, not a trained neural model.                                                  |

Run with the project virtual environment, for example:

```bash
.venv/Scripts/python scripts/eval/bench_swe_verified.py --repo django/django --repo-id <uuid> --limit 20
.venv/Scripts/python scripts/eval/bench_codesearchnet.py --corpus-size 300 --queries 30
```

`bench_swe_verified.py` needs `REPOMIND_EMAIL` and `REPOMIND_PASSWORD` in the environment. Use a dedicated test account.

## Not yet runnable

- [HumanEval](https://github.com/openai/human-eval) and [MBPP](https://github.com/google-research/google-research/tree/master/mbpp): RepoMind does not have a verified code-generation model loop or sandboxed execution.
- [Devign](https://github.com/epicosy/devign): RepoMind has a deterministic pattern scanner, not a trained vulnerability classifier.
- Full SWE-bench issue resolution: requires a sandboxed runner that applies patches and executes repository tests. Test lab currently runs static Python syntax checks only.

# Research

## Experiment: Dependency-Aware Context Retrieval

### Research question
Does dependency-aware expansion improve retrieval recall for bug-fix tasks compared to keyword and naive baselines?

### Hypothesis
Expanding seed files by one or two import hops increases recall@3.

### Baselines
- Keyword overlap.
- Naive filename overlap.

### Dataset
Synthetic repository of 8 files with known imports and 3 queries with gold relevant files.

### Metrics
Recall@3 and MRR.

### Results
See docs/research-results.json.
- keyword: recall@3 0.5, mrr 0.667
- naive_filename: recall@3 0.5, mrr 0.667
- dep_aware_1hop: recall@3 0.5, mrr 0.667
- dep_aware_2hop: recall@3 0.5, mrr 0.667
- ablation_no_expansion: recall@3 0.389, mrr 0.667

### Ablation
Removing expansion reduces recall@3 from 0.5 to 0.389.

### Limitations
Synthetic data; small scale; no real LLM. Not a scientific breakthrough.

### Reproducibility
Seed 42; deterministic code; run `python -m repomind_research.context_retrieval`.
PY

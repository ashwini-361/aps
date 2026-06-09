"""E1..E10 scorers (EVALUATION.md §2). Deterministic + trace parsers. P1 implements."""
def selection_validity(trace) -> float: ...      # E1
def source_diversity(trace) -> int: ...          # E3
def evidence_coverage(prd) -> float: ...         # E4
def prd_schema_valid(prd) -> bool: ...           # E6
